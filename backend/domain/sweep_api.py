from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction

from .roster import load_stage
from .sweep_input import BeginSweep, Reading
from .sweep_views import stage_sweeps, ticket_snapshot
from .sweeps import start_sweep, submit_reading

router = APIRouter(prefix="/measurements", tags=["Bidirectional sweeps"])


@router.get("/stages/{stage_code}/sweeps")
def list_sweeps(stage_code: str, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        load_stage(conn, stage_code)
        return stage_sweeps(conn, stage_code)


@router.post("/stages/{stage_code}/sweeps")
def begin(stage_code: str, spec: BeginSweep, actor=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return start_sweep(conn, stage_code, spec, actor["username"])


@router.get("/sweeps/{sweep_id}")
def snapshot(sweep_id: int, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return ticket_snapshot(conn, sweep_id)


@router.post("/sweeps/{sweep_id}/readings")
def record(sweep_id: int, reading: Reading, actor=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return submit_reading(conn, sweep_id, reading, actor["username"])
