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
    username: str = Field(min_length=1, max_length=100)


class SessionUserOut(BaseModel):
    user_id: int
    username: str


class RatingIn(BaseModel):
    rating: int


class LearningCardOut(BaseModel):
    complete: bool
    term: GlossaryDetailOut | None = None
    learning_stage: int | None = None
    lap_number: int = 1
    lap_position: int = 0
    lap_size: int = 0
    completed_count: int = 0
    again_count: int = 0
    deferred_count: int = 0
    session_target_count: int = 0
    message: str | None = None
