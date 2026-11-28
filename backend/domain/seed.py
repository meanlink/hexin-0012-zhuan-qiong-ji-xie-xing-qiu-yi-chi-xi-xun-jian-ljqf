from .demo_equipment import seed_driveline
from .demo_fixtures import seed_fixtures
from .demo_reference import seed_reference_cases


def seed(conn):
    seed_driveline(conn)
    seed_fixtures(conn)
    seed_reference_cases(conn)
