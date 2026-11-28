from core.errors import DomainError

from .assessments import assess_sweep


def run(conn, kind, payload):
    if kind == "classify_backlash":
        return assess_sweep(conn, payload["sweep_id"], payload["edit_revision"])
    raise DomainError(422, "unsupported gearbox background task")
