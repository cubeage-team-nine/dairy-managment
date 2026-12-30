from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Calculation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    animal_id: UUID | None = None
    record_date: date
    complete: bool = False
    liveWeight: float = Field(gt=0, le=1500)
    milkYield: float = Field(ge=0, le=100)
    milkFat: float = Field(ge=0, le=10)
    lactationStage: Literal["early", "mid", "late", "dry"]
    roughagePercent: float = Field(ge=0, le=100)
