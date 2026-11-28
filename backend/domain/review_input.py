from pydantic import BaseModel, ConfigDict, Field


class AssessmentRequest(BaseModel):
    edit_revision: int = Field(ge=0)


class Signoff(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    assessment_id: int = Field(ge=1)
    reference_note: str = Field(min_length=12, max_length=500)
