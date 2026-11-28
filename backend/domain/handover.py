from core.errors import DomainError

from .assessments import get_assessment, readiness
from .sweeps import lock_sweep


def read_handover(conn, handover_id):
    handover = conn.execute(
        """
        SELECT h.*, p.stage_code, p.revision AS fitted_revision, p.serial AS pair_serial,
               p.phase, s.ticket
        FROM bedding_handover AS h JOIN gear_pair AS p ON p.id=h.pair_id
        JOIN gear_assessment AS a ON a.id=h.assessment_id JOIN gear_sweep AS s ON s.id=a.sweep_id
        WHERE h.id=%s
        """,
        (handover_id,),
    ).fetchone()
    if handover is None:
        raise DomainError(404, "unknown bedding handover")
    return handover


def sign_handover(conn, stage_code, signoff, reviewer):
    assessment = get_assessment(conn, signoff.assessment_id)
    sweep, stage = lock_sweep(conn, assessment["sweep_id"])
    if sweep["stage_code"] != stage_code:
        raise DomainError(409, "the assessment belongs to a different drive stage")
    readiness(sweep, assessment["edit_revision"])
    if sweep["gear_phase"] != "bedding":
        raise DomainError(409, "only a bedding gear pair may be handed over")
    if sweep["operator_name"] == reviewer:
        raise DomainError(403, "the sweep operator cannot sign their own handover")
    if assessment["label"] != "ready":
        raise DomainError(409, "the assessment requires adjustment or monitoring")
    if assessment["features"]["rated_backlash"] > stage["limit_backlash_mdeg"]:
        raise DomainError(409, "measured rated backlash exceeds the stage work card")
    handover = conn.execute(
        """
        INSERT INTO bedding_handover (pair_id, assessment_id, reviewer, reference_note)
        VALUES (%s,%s,%s,%s) RETURNING id
        """,
        (sweep["pair_id"], assessment["id"], reviewer, signoff.reference_note),
    ).fetchone()
    conn.execute("UPDATE gear_pair SET phase='active' WHERE id=%s", (sweep["pair_id"],))
    return read_handover(conn, handover["id"])
