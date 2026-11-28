from core.errors import DomainError

from .roster import fitted_pair, load_stage
from .traces import check_applied_load


def start_sweep(conn, stage_code, spec, actor_name, *, fixture=None, purpose=None):
    from .fixtures import require_ticket_purpose

    load_stage(conn, stage_code, lock=True)
    pair = fitted_pair(conn, stage_code)
    if pair["revision"] != spec.fitted_revision:
        raise DomainError(409, "sweep refers to an old fitted pair revision")
    fixture_code = fixture if fixture is not None else spec.fixture
    ticket_purpose = purpose if purpose is not None else getattr(spec, "purpose", "normal")
    require_ticket_purpose(conn, fixture_code, ticket_purpose)
    existing = conn.execute(
        """
        INSERT INTO gear_sweep (pair_id, ticket, fixture, operator_name, purpose)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT (ticket) DO NOTHING RETURNING *
        """,
        (pair["id"], spec.ticket, fixture_code, actor_name, ticket_purpose),
    ).fetchone()
    if existing is None:
        raise DomainError(409, "sweep ticket already exists")
    return existing


def get_sweep(conn, sweep_id):
    row = conn.execute(
        """
        SELECT s.*, p.stage_code, p.revision AS fitted_revision, p.phase AS gear_phase,
               p.serial AS pair_serial
        FROM gear_sweep s JOIN gear_pair p ON p.id=s.pair_id WHERE s.id=%s
        """,
        (sweep_id,),
    ).fetchone()
    if row is None:
        raise DomainError(404, "unknown sweep")
    return row


def lock_sweep(conn, sweep_id):
    identity = get_sweep(conn, sweep_id)
    stage = load_stage(conn, identity["stage_code"], lock=True)
    return get_sweep(conn, sweep_id), stage


def read_angles(conn, sweep_id):
    return conn.execute(
        """
        SELECT load_mode, direction, repeat_no, stop_angle_mdeg, applied_load_mnm
        FROM turn_reading WHERE sweep_id=%s ORDER BY load_mode, direction, repeat_no
        """,
        (sweep_id,),
    ).fetchall()


def submit_reading(conn, sweep_id, reading, actor_name):
    sweep, stage = lock_sweep(conn, sweep_id)
    if sweep["gear_phase"] == "retired":
        raise DomainError(409, "the fitted gear revision is retired")
    if sweep["operator_name"] != actor_name:
        raise DomainError(403, "only the sweep operator may record its readings")
    if conn.execute(
        """
        SELECT 1 FROM gear_assessment AS a JOIN bedding_handover AS h ON h.assessment_id=a.id
        WHERE a.sweep_id=%s
        """,
        (sweep_id,),
    ).fetchone():
        raise DomainError(409, "readings for a signed handover are immutable")

    check_applied_load(reading, stage["rated_load_mnm"])
    conn.execute(
        """
        INSERT INTO turn_reading (sweep_id, load_mode, direction, repeat_no, stop_angle_mdeg, applied_load_mnm)
        VALUES (%s,%s,%s,%s,%s,%s)
        ON CONFLICT (sweep_id, load_mode, direction, repeat_no)
        DO UPDATE SET stop_angle_mdeg=EXCLUDED.stop_angle_mdeg, applied_load_mnm=EXCLUDED.applied_load_mnm
        """,
        (sweep_id, reading.load_mode.value, reading.direction.value, reading.repeat_no,
         reading.stop_angle_mdeg, reading.applied_load_mnm),
    )
    recorded = conn.execute(
        "SELECT count(*) AS angles FROM turn_reading WHERE sweep_id=%s", (sweep_id,)
    ).fetchone()["angles"]
    # Stamped once the ticket is complete; later edits keep the completion time
    # so a comparison set's age is not rewritten by a correction.
    return conn.execute(
        """
        UPDATE gear_sweep
        SET edit_revision=edit_revision+1,
            completed_at=CASE WHEN completed_at IS NULL AND %s >= 8 THEN now()
                              ELSE completed_at END
        WHERE id=%s RETURNING *
        """,
        (recorded, sweep_id),
    ).fetchone()
