from .fixtures import fixture_policy
from .sweeps import get_sweep, read_angles


def ticket_snapshot(conn, sweep_id):
    sweep = get_sweep(conn, sweep_id)
    readings = read_angles(conn, sweep_id)
    assessment = conn.execute(
        """
        SELECT id, edit_revision, label, created_at FROM gear_assessment
        WHERE sweep_id=%s ORDER BY edit_revision DESC LIMIT 1
        """,
        (sweep_id,),
    ).fetchone()
    return {
        **sweep,
        "readings": readings,
        "expected_readings": 8,
        "fixture_policy": fixture_policy(conn, sweep["fixture"]),
        "latest_assessment": assessment,
        "assessment_current": bool(assessment and assessment["edit_revision"] == sweep["edit_revision"]),
    }


def stage_sweeps(conn, stage_code):
    return conn.execute(
        """
        SELECT s.id, s.ticket, s.fixture, s.purpose, s.edit_revision, s.started_at,
               s.completed_at, p.revision AS fitted_revision, p.phase AS gear_phase,
               count(r.sweep_id) AS recorded_angles
        FROM gear_sweep AS s JOIN gear_pair AS p ON p.id=s.pair_id
        LEFT JOIN turn_reading AS r ON r.sweep_id=s.id
        WHERE p.stage_code=%s GROUP BY s.id, p.id ORDER BY s.started_at DESC, s.id DESC
        """,
        (stage_code,),
    ).fetchall()
