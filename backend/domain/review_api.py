from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction

from .assessments import get_assessment, request_assessment
from .handover import read_handover, sign_handover
from .review_input import AssessmentRequest, Signoff

router = APIRouter(prefix="/bedding", tags=["Bedding reviews"])


@router.post("/sweeps/{sweep_id}/assess")
def enqueue_assessment(sweep_id: int, request: AssessmentRequest, actor=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return request_assessment(conn, sweep_id, request.edit_revision)


@router.get("/assessments/{assessment_id}")
def assessment(assessment_id: int, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return get_assessment(conn, assessment_id)


@router.post("/stages/{stage_code}/handover")
def sign(stage_code: str, signoff: Signoff, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return sign_handover(conn, stage_code, signoff, actor["username"])


@router.get("/handovers/{handover_id}")
def handover(handover_id: int, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return read_handover(conn, handover_id)
