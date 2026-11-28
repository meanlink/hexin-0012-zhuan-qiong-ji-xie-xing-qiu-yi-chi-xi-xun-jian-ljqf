"""额定空程夹具复核。

每副齿对在调隙前用正常夹具和被怀疑的夹具各测一次，两组的额定空程之差
计入该齿对。每副齿对只认最近测完的一组，迟到的旧记录不会被写进当期窗口。

被检夹具按代次（cycle）复核：

* 至少三副齿对的当期数据，轮流去掉一副后，剩余各组的平均偏差同向且
  幅度都超过 30 毫度，则停用该夹具；
* 停用状态按夹具代码记录，因此对所有工位同时生效；
* 停用后代次加一；新代次里新测的齿对满三副且偏差都在 30 毫度以内，
  恢复普通开票，代次再加一，之后从新代次从头计数。

读数录入、证据判定、状态切换和同次提交的开票都在同一事务内完成；锁顺序
统一为先工位、后夹具，避免与普通开票并发时互相等待。
"""

from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from core.errors import DomainError

from .fixture_input import FixtureKind

SUSPENSION_LIMIT_MDEG = 30.0
RESTORE_LIMIT_MDEG = 30.0
MIN_COMPARISON_PAIRS = 3

SUSPECT = FixtureKind.SUSPECT.value
REFERENCE = FixtureKind.REFERENCE.value


def _now():
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Fixture registry and ticket policy
# ---------------------------------------------------------------------------

def get_fixture(conn, code, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    row = conn.execute(
        "SELECT * FROM backlash_fixture WHERE code=%s" + suffix, (code,)
    ).fetchone()
    if row is None:
        raise DomainError(404, "unknown backlash fixture")
    return row


def ensure_fixture(conn, code, kind):
    """Register the fixture on first sight and keep its role consistent."""
    row = conn.execute("SELECT * FROM backlash_fixture WHERE code=%s", (code,)).fetchone()
    if row is None:
        row = conn.execute(
            "INSERT INTO backlash_fixture (code, kind) VALUES (%s,%s) RETURNING *",
            (code, kind),
        ).fetchone()
    if row["kind"] != kind:
        raise DomainError(
            409,
            f"fixture {code} is registered as a {row['kind']} fixture, not a {kind} fixture",
        )
    return row


def register_fixture(conn, code, kind):
    return ensure_fixture(conn, code, kind)


def policy_for(row):
    if row is None:
        return {
            "registered": False,
            "suspended": False,
            "normal_tickets_allowed": True,
            "retest_only": False,
        }
    suspended = row["kind"] == SUSPECT and row["state"] == "suspended"
    return {
        "registered": True,
        "suspended": suspended,
        "normal_tickets_allowed": not suspended,
        "retest_only": suspended,
    }


def list_fixtures(conn):
    return [
        {**row, **policy_for(row)}
        for row in conn.execute("SELECT * FROM backlash_fixture ORDER BY code").fetchall()
    ]


def _find_fixture(conn, code, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    return conn.execute(
        "SELECT * FROM backlash_fixture WHERE code=%s" + suffix, (code,)
    ).fetchone()


def fixture_policy(conn, code):
    """Ticket policy for a fixture code, including never-registered fixtures."""
    row = _find_fixture(conn, code)
    return {"code": code, "state": row["state"] if row else "active", **policy_for(row)}


def require_ticket_purpose(conn, fixture_code, purpose):
    """A suspended fixture may only be re-tested, never opened for ordinary work."""
    if purpose not in ("normal", "retest"):
        raise DomainError(409, "ticket purpose must be normal or retest")
    # Locking the fixture row serialises this check with a concurrent
    # suspension, so no ordinary ticket can slip in behind the decision.
    row = _find_fixture(conn, fixture_code, lock=True)
    if row is not None and row["kind"] == SUSPECT and row["state"] == "suspended":
        if purpose != "retest":
            raise DomainError(
                409,
                f"fixture {fixture_code} is suspended; only retest tickets may be opened",
            )


# ---------------------------------------------------------------------------
# Comparison windows and decisions
# ---------------------------------------------------------------------------

def _window_floor(fixture):
    """Rows measured before the current window opened do not count."""
    if fixture["state"] == "suspended":
        return fixture["suspended_at"]
    # The first cycle has no floor: pairs may already have been measured before
    # the fixture was registered.  After a restoration the new cycle counts
    # only gear pairs measured from the restoration onward.
    return fixture["restored_at"]


def current_window(conn, fixture):
    rows = conn.execute(
        """
        SELECT * FROM fixture_comparison
        WHERE fixture_code=%s AND cycle=%s AND latest
        ORDER BY pair_id, id
        """,
        (fixture["code"], fixture["cycle"]),
    ).fetchall()
    floor = _window_floor(fixture)
    if floor is not None:
        rows = [row for row in rows if row["measured_at"] >= floor]
    return rows


def _deviations(rows):
    return [
        {"pair_id": row["pair_id"], "deviation_mdeg": round(float(row["deviation_mdeg"]), 4)}
        for row in rows
    ]


def suspension_decision(rows):
    """Leave one pair out; the remaining averages decide whether to suspend."""
    base = {
        "pair_count": len(rows),
        "required_pairs": MIN_COMPARISON_PAIRS,
        "deviations": _deviations(rows),
        "leave_one_out": [],
        "same_direction": False,
        "magnitude_exceeded": False,
        "suspend": False,
        "threshold_mdeg": SUSPENSION_LIMIT_MDEG,
    }
    if len(rows) < MIN_COMPARISON_PAIRS:
        return {
            **base,
            "eligible": False,
            "reason": f"at least {MIN_COMPARISON_PAIRS} measured gear pairs are required",
        }
    leave_one_out = []
    for index, row in enumerate(rows):
        remaining = [other for position, other in enumerate(rows) if position != index]
        average = sum(float(other["deviation_mdeg"]) for other in remaining) / len(remaining)
        leave_one_out.append({
            "omitted_pair_id": row["pair_id"],
            "remaining_pair_ids": [other["pair_id"] for other in remaining],
            "average_deviation_mdeg": round(average, 4),
            "magnitude_exceeded": abs(average) > SUSPENSION_LIMIT_MDEG,
        })
    averages = [entry["average_deviation_mdeg"] for entry in leave_one_out]
    same_direction = all(value > 0 for value in averages) or all(value < 0 for value in averages)
    magnitude_exceeded = all(entry["magnitude_exceeded"] for entry in leave_one_out)
    suspend = same_direction and magnitude_exceeded
    if suspend:
        reason = "all leave-one-out averages share a direction beyond the limit"
    elif not same_direction:
        reason = "leave-one-out averages do not share a direction"
    else:
        reason = "a leave-one-out average stayed within the limit"
    return {
        **base,
        "eligible": True,
        "reason": reason,
        "leave_one_out": leave_one_out,
        "same_direction": same_direction,
        "magnitude_exceeded": magnitude_exceeded,
        "suspend": suspend,
    }


def restoration_decision(rows):
    """All freshly measured pairs in the suspended cycle must sit within the limit."""
    base = {
        "pair_count": len(rows),
        "required_pairs": MIN_COMPARISON_PAIRS,
        "deviations": _deviations(rows),
        "within_limit": False,
        "restore": False,
        "threshold_mdeg": RESTORE_LIMIT_MDEG,
    }
    if len(rows) < MIN_COMPARISON_PAIRS:
        return {
            **base,
            "eligible": False,
            "reason": f"at least {MIN_COMPARISON_PAIRS} freshly measured gear pairs are required",
        }
    within_limit = all(abs(float(row["deviation_mdeg"])) <= RESTORE_LIMIT_MDEG for row in rows)
    return {
        **base,
        "eligible": True,
        "reason": "all deviations are within the limit" if within_limit else "a deviation exceeds the limit",
        "within_limit": within_limit,
        "restore": within_limit,
    }


def evaluate_current(conn, fixture):
    rows = current_window(conn, fixture)
    if fixture["kind"] != SUSPECT:
        return rows, {
            "eligible": False,
            "reason": "reference fixtures are the comparison baseline and never change state",
            "pair_count": len(rows),
            "suspend": False,
            "restore": False,
        }
    if fixture["state"] == "suspended":
        return rows, restoration_decision(rows)
    return rows, suspension_decision(rows)


# ---------------------------------------------------------------------------
# Reading views
# ---------------------------------------------------------------------------

def list_comparisons(conn, fixture_code):
    return conn.execute(
        "SELECT * FROM fixture_comparison WHERE fixture_code=%s ORDER BY id DESC",
        (fixture_code,),
    ).fetchall()


def latest_comparisons(conn, fixture_code):
    return conn.execute(
        "SELECT * FROM fixture_comparison WHERE fixture_code=%s AND latest ORDER BY pair_id",
        (fixture_code,),
    ).fetchall()


def fixture_detail(conn, fixture_code):
    fixture = get_fixture(conn, fixture_code)
    rows, decision = evaluate_current(conn, fixture)
    return {
        **fixture,
        **policy_for(fixture),
        "current_window": rows,
        "decision": decision,
        "comparisons": list_comparisons(conn, fixture_code),
        "events": conn.execute(
            "SELECT * FROM fixture_event WHERE fixture_code=%s ORDER BY id DESC",
            (fixture_code,),
        ).fetchall(),
    }


# ---------------------------------------------------------------------------
# Recording a comparison
# ---------------------------------------------------------------------------

def _measured_at(suspect_sweep, reference_sweep, claimed):
    """When the two-fixture set finished measuring.

    A supplied ``measured_at`` is the crew's declaration of the real finish and
    is authoritative — that is how a late-recorded old set stays old.  Without
    one we use the moment both tickets held all eight readings.
    """
    if claimed is not None:
        return claimed
    completed = [
        sweep["completed_at"]
        for sweep in (suspect_sweep, reference_sweep)
        if sweep["completed_at"] is not None
    ]
    return max(completed) if completed else _now()


def _require_before_adjustment(conn, pair_id, measured_at):
    """A comparison belongs to the interval before the pair was adjusted."""
    pair = conn.execute(
        "SELECT phase FROM gear_pair WHERE id=%s", (pair_id,)
    ).fetchone()
    if pair is None or pair["phase"] == "retired":
        raise DomainError(409, "the gear pair for this comparison is retired")
    handover = conn.execute(
        "SELECT signed_at FROM bedding_handover WHERE pair_id=%s", (pair_id,)
    ).fetchone()
    if handover is None:
        if pair["phase"] != "bedding":
            raise DomainError(409, "comparisons must be measured while the pair is in bedding")
    elif measured_at > handover["signed_at"]:
        raise DomainError(409, "comparison was measured after the pair was adjusted and handed over")


def record_comparison(conn, suspect_code, payload, actor_name):
    from .sweeps import get_sweep  # local import breaks the cycle
    from .roster import load_stage

    ensure_fixture(conn, payload.reference_fixture, REFERENCE)
    ensure_fixture(conn, suspect_code, SUSPECT)
    suspect_sweep = get_sweep(conn, payload.suspect_sweep_id)
    reference_sweep = get_sweep(conn, payload.reference_sweep_id)
    if suspect_sweep["stage_code"] != reference_sweep["stage_code"]:
        raise DomainError(409, "comparison sweeps must belong to the same drive stage")
    # Take the stage locks in sorted order, including the stage of a ticket
    # opened in the same submission: concurrent combined submissions cannot
    # deadlock each other.  Fixture locks always follow stage locks.
    stage_codes = sorted({suspect_sweep["stage_code"]} | (
        {payload.open_sweep.stage_code} if payload.open_sweep else set()
    ))
    for stage_code in stage_codes:
        load_stage(conn, stage_code, lock=True)
    suspect_sweep = get_sweep(conn, payload.suspect_sweep_id)
    reference_sweep = get_sweep(conn, payload.reference_sweep_id)
    fixture = get_fixture(conn, suspect_code, lock=True)
    if fixture["kind"] != SUSPECT:
        raise DomainError(409, "only a suspect fixture can be compared against the reference")
    if payload.reference_fixture == suspect_code:
        raise DomainError(409, "a fixture cannot be compared with itself")

    return _apply(
        conn, suspect_code, payload.reference_fixture,
        suspect_sweep, reference_sweep, payload.measured_at, payload.open_sweep, actor_name,
        fixture=fixture,
    )


def _apply(conn, suspect_code, reference_fixture, suspect_sweep, reference_sweep,
           claimed_at, open_sweep, actor_name, *, fixture):
    from .sweeps import read_angles, start_sweep
    from .traces import backlash_features

    if suspect_sweep["fixture"] != suspect_code:
        raise DomainError(409, "the suspect sweep was not measured with this fixture")
    if reference_sweep["fixture"] != reference_fixture:
        raise DomainError(409, "the reference sweep was not measured with the reference fixture")
    if suspect_sweep["pair_id"] != reference_sweep["pair_id"]:
        raise DomainError(409, "comparison sweeps must describe the same gear pair")

    suspect_features = backlash_features(read_angles(conn, suspect_sweep["id"]))
    reference_features = backlash_features(read_angles(conn, reference_sweep["id"]))
    deviation = float(suspect_features["rated_backlash"]) - float(reference_features["rated_backlash"])
    measured_at = _measured_at(suspect_sweep, reference_sweep, claimed_at)
    _require_before_adjustment(conn, suspect_sweep["pair_id"], measured_at)

    existing = conn.execute(
        "SELECT * FROM fixture_comparison WHERE suspect_sweep_id=%s",
        (suspect_sweep["id"],),
    ).fetchone()
    if existing is not None:
        decision = evaluate_current(conn, fixture)[1]
        return _response(
            conn, suspect_code, existing, decision, transition=None,
            opened_sweep=None, superseded=not existing["latest"], duplicate=True,
        )

    previous = conn.execute(
        "SELECT * FROM fixture_comparison WHERE fixture_code=%s AND pair_id=%s AND latest",
        (suspect_code, suspect_sweep["pair_id"]),
    ).fetchone()
    late = previous is not None and previous["measured_at"] >= measured_at

    if previous is not None and not late:
        # Clear the old "latest" flag before inserting the replacement so the
        # partial unique index never sees two current rows for the same pair.
        conn.execute(
            "UPDATE fixture_comparison SET latest=false WHERE id=%s", (previous["id"],)
        )

    row = conn.execute(
        """
        INSERT INTO fixture_comparison (
            fixture_code, reference_fixture, pair_id, suspect_sweep_id, reference_sweep_id,
            measured_at, cycle, suspect_backlash_mdeg, reference_backlash_mdeg,
            deviation_mdeg, latest, outcome
        )
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING *
        """,
        (
            suspect_code, reference_fixture, suspect_sweep["pair_id"],
            suspect_sweep["id"], reference_sweep["id"], measured_at,
            fixture["cycle"], float(suspect_features["rated_backlash"]),
            float(reference_features["rated_backlash"]), deviation, not late,
            "superseded" if late else "recorded",
        ),
    ).fetchone()

    if late:
        # A delayed submission of an older set is archived but never joins the
        # current window: it cannot displace the newest set for this pair.
        conn.execute(
            "UPDATE fixture_comparison SET superseded_by_id=%s WHERE id=%s",
            (previous["id"], row["id"]),
        )
        decision = evaluate_current(conn, fixture)[1]
        return _response(
            conn, suspect_code, row, decision, transition=None,
            opened_sweep=None, superseded=True,
        )

    if previous is not None:
        conn.execute(
            """
            UPDATE fixture_comparison
            SET latest=false, superseded_by_id=%s,
                outcome=CASE WHEN outcome IN ('suspends_fixture','restores_fixture')
                             THEN outcome ELSE 'superseded' END
            WHERE id=%s
            """,
            (row["id"], previous["id"]),
        )

    transition = None
    decision = None
    event_id = None
    window = current_window(conn, fixture)
    if fixture["state"] == "active":
        decision = suspension_decision(window)
        if decision["suspend"]:
            conn.execute(
                "UPDATE backlash_fixture SET state='suspended', suspended_at=now(), cycle=cycle+1 "
                "WHERE code=%s",
                (suspect_code,),
            )
            conn.execute(
                "UPDATE fixture_comparison SET outcome='suspends_fixture' WHERE id=%s",
                (row["id"],),
            )
            event_id = conn.execute(
                "INSERT INTO fixture_event (fixture_code, event, cycle, evidence, comparison_id) "
                "VALUES (%s,'suspended',%s,%s,%s) RETURNING id",
                (suspect_code, fixture["cycle"], Jsonb(decision), row["id"]),
            ).fetchone()["id"]
            transition = "suspended"
    else:
        decision = restoration_decision(window)
        if decision["restore"]:
            conn.execute(
                "UPDATE backlash_fixture "
                "SET state='active', restored_at=now(), suspended_at=NULL, cycle=cycle+1 "
                "WHERE code=%s",
                (suspect_code,),
            )
            conn.execute(
                "UPDATE fixture_comparison SET outcome='restores_fixture' WHERE id=%s",
                (row["id"],),
            )
            event_id = conn.execute(
                "INSERT INTO fixture_event (fixture_code, event, cycle, evidence, comparison_id) "
                "VALUES (%s,'restored',%s,%s,%s) RETURNING id",
                (suspect_code, fixture["cycle"], Jsonb(decision), row["id"]),
            ).fetchone()["id"]
            transition = "restored"

    opened_sweep = None
    if open_sweep is not None:
        # Same transaction: the ticket sees the post-comparison fixture state, so
        # a suspension triggered by this submission admits only a retest ticket.
        # If the request insisted on an ordinary ticket the whole submission
        # rolls back — the suspension never commits without its retest ticket.
        opened_sweep = start_sweep(
            conn, open_sweep.stage_code, open_sweep, actor_name,
            fixture=suspect_code, purpose=open_sweep.purpose,
        )
        if event_id is not None:
            # Link the state change to the retest ticket that carries it.
            conn.execute(
                "UPDATE fixture_event SET ticket_id=%s WHERE id=%s",
                (opened_sweep["id"], event_id),
            )

    return _response(
        conn, suspect_code, row, decision, transition=transition,
        opened_sweep=opened_sweep, superseded=False,
    )


def _response(conn, suspect_code, row, decision, *, transition, opened_sweep,
              superseded, duplicate=False):
    fixture = get_fixture(conn, suspect_code)
    stored = conn.execute(
        "SELECT * FROM fixture_comparison WHERE id=%s", (row["id"],)
    ).fetchone()
    return {
        "fixture": {**fixture, **policy_for(fixture)},
        "comparison": stored,
        "recorded": not duplicate,
        "duplicate": duplicate,
        "superseded": superseded,
        "transition": transition,
        "decision": decision,
        "opened_sweep": opened_sweep,
    }
