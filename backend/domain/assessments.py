from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue

from .calibration import classify
from .references import calibration_pack
from .sweeps import lock_sweep, read_angles
from .traces import backlash_features


def readiness(sweep, expected_revision):
    if sweep["gear_phase"] == "retired":
        raise DomainError(409, "the fitted gear revision is retired")
    if sweep["edit_revision"] != expected_revision:
        raise DomainError(409, "the recorded angles changed; request a new assessment")


def request_assessment(conn, sweep_id, expected_revision):
    sweep, _ = lock_sweep(conn, sweep_id)
    readiness(sweep, expected_revision)
    backlash_features(read_angles(conn, sweep_id))
    return enqueue(conn, "classify_backlash", {"sweep_id": sweep_id, "edit_revision": expected_revision})


def get_assessment(conn, assessment_id):
    row = conn.execute("SELECT * FROM gear_assessment WHERE id=%s", (assessment_id,)).fetchone()
    if row is None:
        raise DomainError(404, "unknown gear assessment")
    return row


def assess_sweep(conn, sweep_id, expected_revision):
    sweep, stage = lock_sweep(conn, sweep_id)
    readiness(sweep, expected_revision)
    assessment = conn.execute(
        "SELECT id, label FROM gear_assessment WHERE sweep_id=%s AND edit_revision=%s",
        (sweep_id, expected_revision),
    ).fetchone()
    if assessment is not None:
        return {"assessment_id": assessment["id"], "label": assessment["label"]}
    features = backlash_features(read_angles(conn, sweep_id))
    label, diagnostics = classify(features, *calibration_pack(conn, stage["gear_grade"]))
    stored = conn.execute(
        """
        INSERT INTO gear_assessment (sweep_id, edit_revision, label, features, diagnostics)
        VALUES (%s,%s,%s,%s,%s) RETURNING id
        """,
        (sweep_id, expected_revision, label, Jsonb(features), Jsonb(diagnostics)),
    ).fetchone()
    return {"assessment_id": stored["id"], "label": label}
