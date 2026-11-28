from fastapi import APIRouter

from .fixture_api import router as fixture_api
from .review_api import router as review_api
from .roster_api import router as roster_api
from .sweep_api import router as sweep_api

router = APIRouter()
router.include_router(roster_api)
router.include_router(sweep_api)
router.include_router(review_api)
router.include_router(fixture_api)
