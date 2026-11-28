from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction

from .fixture_input import FixtureComparison, RegisterFixture
from .fixtures import (
    fixture_detail,
    fixture_policy,
    list_fixtures,
    record_comparison,
    register_fixture,
)

router = APIRouter(prefix="/fixtures", tags=["Backlash fixtures"])


@router.get("")
def catalog(actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return list_fixtures(conn)


@router.post("")
def register(spec: RegisterFixture, actor=Depends(allow("admin"))):
    with transaction() as conn:
        row = register_fixture(conn, spec.code, spec.kind.value)
        return {**row, **fixture_policy(conn, spec.code)}


@router.get("/{fixture_code}/policy")
def policy(fixture_code: str, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return fixture_policy(conn, fixture_code)


@router.get("/{fixture_code}/comparisons")
def comparisons(fixture_code: str, actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return fixture_detail(conn, fixture_code)


@router.post("/{fixture_code}/comparisons")
def compare(
    fixture_code: str,
    payload: FixtureComparison,
    actor=Depends(allow("admin", "operator")),
):
    with transaction() as conn:
        return record_comparison(conn, fixture_code, payload, actor["username"])
