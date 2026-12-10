from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from server.models import UserTermProgress


class ProgressSnapshot(BaseModel):
    learning_stage: int
    fsrs_state: str | None
    fsrs_step: int | None
    fsrs_stability: float | None
    fsrs_difficulty: float | None
    due_at: datetime | None
    last_reviewed_at: datetime | None
    updated_at: datetime

    @classmethod
    def capture(cls, progress: UserTermProgress) -> "ProgressSnapshot":
        return cls.model_validate(progress, from_attributes=True)

    def restore(self, progress: UserTermProgress) -> None:
        for field, value in self.model_dump().items():
            setattr(progress, field, value)


class RatingSnapshot(BaseModel):
    progress: ProgressSnapshot
    phase: Literal["new", "review"]
    new_position: int
    new_total: int
    due_override: datetime | None
    promoted: list[tuple[int, datetime]] = Field(default_factory=list)
    unlock_keys: list[str] = Field(default_factory=list)
