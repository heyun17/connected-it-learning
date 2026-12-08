from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.models import Category, Glossary, GlossaryLink, RelationType, Tag, User

DEFAULT_SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "demo_seed.json"
VALID_STRENGTHS = {"강함", "보통", "약함"}


class SeedTag(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    tag_kind: str = Field(pattern=r"^(domain|detail)$")
    criteria_group: str | None = None
    description: str | None = None


class SeedTerm(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1)
    pronunciation_audio: str | None = None
    full_name: str | None = None
    full_name_pronunciation_audio: str | None = None
    dictionary_meaning: str | None = None
    it_definition: str | None = None
    core_content: str | None = None
    common_usage: list[str] = Field(default_factory=list)
    usage_example: list[str] = Field(default_factory=list)
    visual_material: list[str] = Field(default_factory=list)
    priority_level: int = Field(ge=1, le=2)
    learning_order: int = Field(ge=1)
    tags: list[str] = Field(default_factory=list)


class SeedRelationType(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    is_bidirectional: bool = False
    description: str | None = None


class SeedRelation(BaseModel):
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    relation_type: str = Field(min_length=1)
    strength: str
    description: str | None = None


class SeedPayload(BaseModel):
    categories: list[str]
    tags: list[SeedTag]
    glossary: list[SeedTerm]
    relation_types: list[SeedRelationType]
    relations: list[SeedRelation]

    @model_validator(mode="after")
    def validate_references(self) -> "SeedPayload":
        if len(set(self.categories)) != len(self.categories):
            raise ValueError("Duplicate category names are not allowed.")

        tag_names = [item.name for item in self.tags]
        if len(set(tag_names)) != len(tag_names):
            raise ValueError("Duplicate tag names are not allowed.")

        relation_type_names = [item.name for item in self.relation_types]
        if len(set(relation_type_names)) != len(relation_type_names):
            raise ValueError("Duplicate relation type names are not allowed.")

        term_names = [item.term for item in self.glossary]
        if len(set(term_names)) != len(term_names):
            raise ValueError("Duplicate term names are not allowed.")

        learning_orders = [item.learning_order for item in self.glossary]
        if len(set(learning_orders)) != len(learning_orders):
            raise ValueError("learning_order values must be unique.")

        category_set = set(self.categories)
        tag_set = set(tag_names)
        term_set = set(term_names)
        relation_type_set = set(relation_type_names)

        for term in self.glossary:
            if term.category not in category_set:
                raise ValueError(f"Unknown category for term {term.term}: {term.category}")
            unknown_tags = set(term.tags) - tag_set
            if unknown_tags:
                raise ValueError(f"Unknown tags for term {term.term}: {sorted(unknown_tags)}")

        for relation in self.relations:
            if relation.source == relation.target:
                raise ValueError(f"Self relation is not allowed: {relation.source}")
            if relation.source not in term_set or relation.target not in term_set:
                raise ValueError(
                    f"Unknown term in relation: {relation.source} -> {relation.target}"
                )
            if relation.relation_type not in relation_type_set:
                raise ValueError(f"Unknown relation type: {relation.relation_type}")
            if relation.strength not in VALID_STRENGTHS:
                raise ValueError(f"Unknown relation strength: {relation.strength}")

        return self


def read_seed_file(path: str | Path | None = None) -> SeedPayload:
    seed_path = Path(path) if path is not None else DEFAULT_SEED_PATH
    with seed_path.open("r", encoding="utf-8") as file:
        raw = json.load(file)
    return SeedPayload.model_validate(raw)


def normalize_legacy_scope_values(db: Session) -> tuple[int, int]:
    """Map removed third-tier development values to the final full scope."""
    legacy_terms = list(
        db.scalars(select(Glossary).where(Glossary.priority_level == 3)).all()
    )
    legacy_users = list(
        db.scalars(select(User).where(User.learning_scope == 3)).all()
    )

    for item in legacy_terms:
        item.priority_level = 2
    for user in legacy_users:
        user.learning_scope = 2

    if legacy_terms or legacy_users:
        db.commit()

    return len(legacy_terms), len(legacy_users)


def load_seed_data(db: Session, path: str | Path | None = None) -> int:
    """Load validated external seed data only when the glossary is empty."""
    count = int(db.scalar(select(func.count()).select_from(Glossary)) or 0)
    if count > 0:
        return 0

    payload = read_seed_file(path)

    try:
        categories = {name: Category(name=name) for name in payload.categories}
        db.add_all(categories.values())

        tags = {
            item.name: Tag(
                name=item.name,
                tag_kind=item.tag_kind,
                criteria_group=item.criteria_group,
                description=item.description,
            )
            for item in payload.tags
        }
        db.add_all(tags.values())

        relation_types = {
            item.name: RelationType(
                name=item.name,
                is_bidirectional=item.is_bidirectional,
                description=item.description,
            )
            for item in payload.relation_types
        }
        db.add_all(relation_types.values())
        db.flush()

        glossary_by_name: dict[str, Glossary] = {}
        for item in sorted(payload.glossary, key=lambda value: value.learning_order):
            row = Glossary(
                term=item.term,
                category=categories[item.category],
                pronunciation_audio=item.pronunciation_audio,
                full_name=item.full_name,
                full_name_pronunciation_audio=item.full_name_pronunciation_audio,
                dictionary_meaning=item.dictionary_meaning,
                it_definition=item.it_definition,
                core_content=item.core_content,
                common_usage=item.common_usage,
                usage_example=item.usage_example,
                visual_material=item.visual_material,
                priority_level=item.priority_level,
                learning_order=item.learning_order,
                tags=[tags[name] for name in item.tags],
            )
            glossary_by_name[item.term] = row
            db.add(row)
        db.flush()

        seen_links: set[tuple[int, int, int]] = set()
        for item in payload.relations:
            source = glossary_by_name[item.source]
            target = glossary_by_name[item.target]
            relation_type = relation_types[item.relation_type]

            source_id = source.term_id
            target_id = target.term_id
            if relation_type.is_bidirectional and source_id > target_id:
                source_id, target_id = target_id, source_id

            key = (source_id, target_id, relation_type.relation_type_id)
            if key in seen_links:
                raise ValueError(
                    f"Duplicate relation after normalization: {item.source} / {item.target} / {item.relation_type}"
                )
            seen_links.add(key)

            db.add(
                GlossaryLink(
                    source_term_id=source_id,
                    target_term_id=target_id,
                    relation_type_id=relation_type.relation_type_id,
                    strength=item.strength,
                    description=item.description,
                )
            )

        db.commit()
        return len(glossary_by_name)
    except Exception:
        db.rollback()
        raise
