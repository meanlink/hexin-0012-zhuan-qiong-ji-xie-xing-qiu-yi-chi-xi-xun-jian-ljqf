import hashlib
import json

from core.errors import DomainError

FEATURES = ("bench_backlash", "rated_backlash", "repeat_spread")
LABELS = ("ready", "monitor", "adjust")


def calibration_pack(conn, grade):
    cases = conn.execute(
        """
        SELECT reference_code, bench_backlash, rated_backlash, repeat_spread,
               reference_label, specimen_group
        FROM gear_reference_case WHERE grade=%s ORDER BY reference_code
        """,
        (grade,),
    ).fetchall()
    counts = {label: sum(row["reference_label"] == label for row in cases) for label in LABELS}
    groups = {row["specimen_group"] for row in cases}
    if min(counts.values()) < 8 or len(groups) < 4:
        raise DomainError(409, "the installed gear grade lacks a calibration pack")
    digest = hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest()
    return cases, counts, digest
