from .demo_equipment import seed_driveline
from .demo_reference import seed_reference_cases


def seed(conn):
    seed_driveline(conn)
    seed_reference_cases(conn)
