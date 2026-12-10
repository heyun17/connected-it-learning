from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category_id: int
    name: str


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tag_id: int
    name: str
    tag_kind: str
    criteria_group: str | None = None
    description: str | None = None


class GlossarySummaryOut(BaseModel):
    term_id: int
    term: str
    category: CategoryOut
    tags: list[TagOut]
    priority_level: int
    learning_order: int


class GlossaryDetailOut(GlossarySummaryOut):
    pronunciation_audio: str | None = None
    full_name: str | None = None
    full_name_pronunciation_audio: str | None = None
    dictionary_meaning: str | None = None
    it_definition: str | None = None
    core_content: str | None = None
    common_usage: list[str]
    usage_example: list[str]
    visual_material: list[str]


class RelationOut(BaseModel):
    link_id: int
    relation_type_id: int
    relation_type: str
    is_bidirectional: bool
    direction: str
    strength: str
    description: str | None
    related_term: GlossarySummaryOut


class UsernameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=100, strict=True)


class SessionUserOut(BaseModel):
    user_id: int
    username: str


class StudySettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    learning_scope: int = Field(ge=1, le=2, strict=True)
    daily_new_limit: int = Field(ge=1, strict=True)


class StudySettingsOut(BaseModel):
    learning_scope: int
    daily_new_limit: int


DisplayFieldKey = Literal[
    "full_name",
    "dictionary_meaning",
    "it_definition",
    "core_content",
    "common_usage",
    "usage_example",
]


class DisplaySettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_visibility: dict[DisplayFieldKey, bool]
    font_key: str = Field(min_length=1, max_length=100, strict=True)
    font_scale_percent: int = Field(ge=50, le=200, strict=True)


class DisplaySettingsOut(BaseModel):
    unlocked: bool
    customized: bool
    field_visibility: dict[DisplayFieldKey, bool]
    font_key: str
    available_fonts: list[str]
    font_scale_percent: int


class RatingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(strict=True)
    term_id: int | None = Field(default=None, gt=0, strict=True)
    expected_review_id: int | None = Field(default=None, gt=0, strict=True)
    expected_rating_revision: int | None = Field(default=None, ge=0, strict=True)


class RatingReplacementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(strict=True)
    revision: int = Field(ge=0, strict=True)


class LearningCardOut(BaseModel):
    complete: bool
    phase: str | None = None
    term: GlossaryDetailOut | None = None
    learning_stage: int | None = None
    new_position: int = 0
    new_total: int = 0
    completed_count: int = 0
    again_count: int = 0
    display_settings_unlocked: bool = False
    message: str | None = None
    latest_review_id: int | None = None
    rating_revision: int | None = None
    previous_review_id: int | None = None
    previous_rating: int | None = None
