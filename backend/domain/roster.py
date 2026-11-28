from core.errors import DomainError


def load_stage(conn, code, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    stage = conn.execute("SELECT * FROM drive_stage WHERE code=%s" + suffix, (code,)).fetchone()
    if stage is None:
        raise DomainError(404, "unknown drive stage")
    return stage


def fitted_pair(conn, code):
    pair = conn.execute(
        "SELECT * FROM gear_pair WHERE stage_code=%s AND phase IN ('bedding','active')",
        (code,),
    ).fetchone()
    if pair is None:
        raise DomainError(409, "no gear pair is fitted")
    return pair


def replace_pair(conn, stage_code, change, operator_name):
    load_stage(conn, stage_code, lock=True)
    prior = fitted_pair(conn, stage_code)
    if prior["revision"] != change.previous_revision:
        raise DomainError(409, "fitted pair revision has changed")

    # A fit check happens in the same transaction as retirement of the old pair.
    pair = conn.execute(
        "UPDATE gear_pair SET phase='retired' WHERE id=%s RETURNING revision", (prior["id"],)
    ).fetchone()
    new_pair = conn.execute(
        """
        INSERT INTO gear_pair (stage_code, revision, serial, work_note, phase, installed_by)
        VALUES (%s,%s,%s,%s,'bedding',%s)
        ON CONFLICT (serial) DO NOTHING RETURNING *
        """,
        (stage_code, pair["revision"] + 1, change.serial, change.work_note, operator_name),
    ).fetchone()
    if new_pair is None:
        raise DomainError(409, "gear serial has already been used")
    return new_pair
