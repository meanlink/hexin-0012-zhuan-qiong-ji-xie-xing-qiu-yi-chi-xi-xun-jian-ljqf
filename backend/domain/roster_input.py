from pydantic import BaseModel, ConfigDict, Field


class ReplacePair(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    previous_revision: int = Field(ge=1)
    serial: str = Field(min_length=4, max_length=36, pattern=r"^[A-Z][A-Z0-9-]+$")
    work_note: str = Field(min_length=8, max_length=500)
