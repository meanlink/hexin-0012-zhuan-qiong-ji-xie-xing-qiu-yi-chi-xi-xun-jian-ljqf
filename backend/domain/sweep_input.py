from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Direction(StrEnum):
    FORWARD = "forward"
    REVERSE = "reverse"


class LoadMode(StrEnum):
    BENCH = "bench"
    RATED = "rated"


class BeginSweep(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    fitted_revision: int = Field(ge=1)
    ticket: str = Field(min_length=4, max_length=40, pattern=r"^[A-Z][A-Z0-9-]+$")
    fixture: str = Field(min_length=3, max_length=80)
    #: A suspended fixture admits only retest tickets until it is restored.
    purpose: str = Field(default="normal", pattern=r"^(normal|retest)$")


class Reading(BaseModel):
    direction: Direction
    load_mode: LoadMode
    repeat_no: int = Field(ge=1, le=2)
    stop_angle_mdeg: int = Field(ge=-5000, le=5000)
    applied_load_mnm: int = Field(ge=0, le=10_000)
