from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FixtureKind(StrEnum):
    REFERENCE = "reference"
    SUSPECT = "suspect"


class RegisterFixture(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    code: str = Field(min_length=3, max_length=40, pattern=r"^[A-Z][A-Z0-9-]+$")
    kind: FixtureKind


class OpenSweep(BaseModel):
    """A ticket requested in the same submission as the comparison evidence."""

    model_config = ConfigDict(str_strip_whitespace=True)

    stage_code: str = Field(min_length=2, max_length=40)
    fitted_revision: int = Field(ge=1)
    ticket: str = Field(min_length=4, max_length=40, pattern=r"^[A-Z][A-Z0-9-]+$")
    purpose: str = Field(default="normal", pattern=r"^(normal|retest)$")


class FixtureComparison(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reference_fixture: str = Field(min_length=3, max_length=40, pattern=r"^[A-Z][A-Z0-9-]+$")
    reference_sweep_id: int = Field(ge=1)
    suspect_sweep_id: int = Field(ge=1)
    #: When the two-fixture set finished measuring.  A late record must carry its
    #: original measurement time so that it cannot displace a newer set.
    measured_at: datetime | None = None
    #: Optional ticket opened atomically with this evidence submission.
    open_sweep: OpenSweep | None = None

    @field_validator("measured_at")
    @classmethod
    def aware(cls, value):
        if value is not None and value.utcoffset() is None:
            raise ValueError("measured_at must include a timezone offset")
        return value
