from random import Random


def seed_reference_cases(conn):
    generator = Random(1528)
    cases = []
    for group in range(1, 13):
        for grade, grade_offset in (("BR-4", 0), ("BR-7", 28)):
            for label, (bench, loaded, spread) in {
                "ready": (135, 169, 9),
                "monitor": (179, 244, 23),
                "adjust": (274, 390, 36),
            }.items():
                for trial in range(3):
                    code = f"{grade}-G{group:02}-{label}-{trial}"
                    cases.append((
                        code, grade, bench + grade_offset + generator.randint(-18, 18),
                        loaded + grade_offset + generator.randint(-24, 24),
                        spread + generator.randint(-4, 4), label, group,
                    ))
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO gear_reference_case (
                reference_code, grade, bench_backlash, rated_backlash,
                repeat_spread, reference_label, specimen_group
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
            """,
            cases,
        )
