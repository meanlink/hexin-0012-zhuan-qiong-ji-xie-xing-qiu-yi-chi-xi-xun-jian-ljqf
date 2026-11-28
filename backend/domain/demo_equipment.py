def seed_driveline(conn):
    for stage, exhibit, grade, load, limit, serial in (
        ("CELEST-02", "子午环机械星球仪", "BR-4", 240, 220, "CELEST-LEGACY"),
        ("ECLIPSE-03", "月蚀演示 3 号机", "BR-7", 310, 260, "ECLIPSE-LEGACY"),
    ):
        conn.execute(
            """
            INSERT INTO drive_stage(code, exhibit, gear_grade, rated_load_mnm, limit_backlash_mdeg)
            VALUES (%s,%s,%s,%s,%s) ON CONFLICT (code) DO NOTHING
            """,
            (stage, exhibit, grade, load, limit),
        )
        conn.execute(
            """
            INSERT INTO gear_pair(stage_code, revision, serial, work_note, phase, installed_by)
            SELECT %s, 1, %s, '纸档迁入的老齿对', 'active', 'archive'
            WHERE NOT EXISTS (SELECT 1 FROM gear_pair WHERE stage_code=%s)
            ON CONFLICT DO NOTHING
            """,
            (stage, serial, stage),
        )
