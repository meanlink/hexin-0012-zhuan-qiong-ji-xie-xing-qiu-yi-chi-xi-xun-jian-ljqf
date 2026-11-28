from core.errors import DomainError

from .roster import fitted_pair, load_stage


def catalog(conn):
    return conn.execute(
        """
        SELECT s.*, p.revision AS fitted_revision, p.serial AS fitted_serial,
               p.phase AS fitted_phase
        FROM drive_stage AS s
        LEFT JOIN gear_pair AS p ON p.stage_code=s.code AND p.phase IN ('bedding','active')
        ORDER BY s.code
        """
    ).fetchall()


def stage_history(conn, stage_code):
    stage = load_stage(conn, stage_code)
    history = conn.execute(
        """
        SELECT p.*, h.signed_at, h.reviewer
        FROM gear_pair AS p
        LEFT JOIN bedding_handover AS h ON h.pair_id=p.id
        WHERE p.stage_code=%s ORDER BY p.revision DESC
        """,
        (stage_code,),
    ).fetchall()
    return {"stage": stage, "history": history}


def duty_packet(conn, stage_code):
    stage = load_stage(conn, stage_code)
    pair = fitted_pair(conn, stage_code)
    handover = conn.execute(
        """
        SELECT h.*, a.label, a.features, s.ticket, s.fixture
        FROM bedding_handover AS h
        JOIN gear_assessment AS a ON a.id=h.assessment_id
        JOIN gear_sweep AS s ON s.id=a.sweep_id
        WHERE h.pair_id=%s
        """,
        (pair["id"],),
    ).fetchone()
    if pair["phase"] != "active":
        raise DomainError(409, "the fitted gear pair is still in bedding")
    return {
        "stage": stage["code"],
        "exhibit": stage["exhibit"],
        "pair_serial": pair["serial"],
        "pair_revision": pair["revision"],
        "handover": handover,
        "origin": "reviewed" if handover else "legacy",
    }
