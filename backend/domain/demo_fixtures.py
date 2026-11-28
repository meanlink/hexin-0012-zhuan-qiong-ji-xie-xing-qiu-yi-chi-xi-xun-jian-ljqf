from .fixtures import ensure_fixture


def seed_fixtures(conn):
    """The demonstration bench keeps one reference fixture and one suspect."""
    ensure_fixture(conn, "GAUGE-A7", "reference")
    ensure_fixture(conn, "GAUGE-B3", "suspect")
