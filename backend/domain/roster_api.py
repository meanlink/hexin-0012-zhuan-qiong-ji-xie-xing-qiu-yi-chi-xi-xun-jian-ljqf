from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction

from .roster import replace_pair
from .roster_input import ReplacePair
from .roster_views import catalog, duty_packet, stage_history

router = APIRouter(prefix="/driveline", tags=["Drive stages"])


@router.get("/stages")
def list_stages(actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return catalog(conn)


@router.get("/stages/{stage_code}")
def read_stage(stage_code: str, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return stage_history(conn, stage_code)


@router.post("/stages/{stage_code}/replace")
def replace(stage_code: str, change: ReplacePair, actor=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return replace_pair(conn, stage_code, change, actor["username"])


@router.get("/stages/{stage_code}/duty-packet")
def packet(stage_code: str, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return duty_packet(conn, stage_code)
