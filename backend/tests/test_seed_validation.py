"""Pydantic seed validation and the initial loader's documented behavior."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.db.loader import (
    SeedPayload,
    load_seed_data,
    normalize_legacy_scope_values,
    read_seed_file,
)
from server.models import Category, Glossary, GlossaryLink, RelationType, Tag, User


def base_seed() -> dict:
    return deepcopy(read_seed_file().model_dump())


def test_original_sample_is_valid_and_has_five_cards() -> None:
    payload = read_seed_file()
    assert len(payload.glossary) == 5
    assert len(payload.relations) == 5


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda doc: doc["categories"].append(doc["categories"][0]), "Duplicate category"),
        (lambda doc: doc["tags"].append(doc["tags"][0]), "Duplicate tag"),
        (lambda doc: doc["glossary"].append(doc["glossary"][0]), "Duplicate term"),
        (lambda doc: doc["glossary"][1].update(learning_order=doc["glossary"][0]["learning_order"]), "learning_order"),
        (lambda doc: doc["glossary"][0].update(category="MISSING_CATEGORY"), "Unknown category"),
        (lambda doc: doc["glossary"][0].update(tags=["MISSING_TAG"]), "Unknown tags"),
        (lambda doc: doc["relations"][0].update(target=doc["relations"][0]["source"]), "Self relation"),
        (lambda doc: doc["relations"][0].update(source="MISSING_CARD"), "Unknown term"),
        (lambda doc: doc["relations"][0].update(relation_type="MISSING_RELATION"), "Unknown relation type"),
        (lambda doc: doc["relations"][0].update(strength="최강"), "Unknown relation strength"),
        (lambda doc: doc["glossary"][0].update(priority_level=0), "priority_level"),
        (lambda doc: doc["glossary"][0].update(priority_level=3), "priority_level"),
        (lambda doc: doc["glossary"][0].update(learning_order=0), "learning_order"),
    ],
)
def test_seed_rejects_invalid_content(change, message: str) -> None:
    document = base_seed()
    change(document)
    with pytest.raises(ValidationError, match=message):
        SeedPayload.model_validate(document)


def test_first_load_writes_five_glossary_items_and_relations(db: Session) -> None:
    assert load_seed_data(db) == 5
    assert db.scalar(select(func.count()).select_from(Glossary)) == 5
    assert db.scalar(select(func.count()).select_from(GlossaryLink)) == 5
    assert db.scalar(select(func.count()).select_from(Category)) == 4
    assert db.scalar(select(func.count()).select_from(Tag)) == 4
    assert db.scalar(select(func.count()).select_from(RelationType)) == 8


def test_loader_does_not_reinsert_when_glossary_is_nonempty(db: Session) -> None:
    assert load_seed_data(db) == 5
    assert load_seed_data(db) == 0
    assert db.scalar(select(func.count()).select_from(Glossary)) == 5


def test_duplicate_bidirectional_link_rolls_back_entire_load(
    db: Session, tmp_path: Path
) -> None:
    import json

    document = base_seed()
    document["relations"].append(
        {
            "source": "Pipe",
            "target": "Shell",
            "relation_type": "함께 사용",
            "strength": "보통",
            "description": "Reverse of the same bidirectional edge",
        }
    )
    duplicate_path = tmp_path / "duplicate_bidirectional.json"
    duplicate_path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate relation after normalization"):
        load_seed_data(db, duplicate_path)

    assert db.scalar(select(func.count()).select_from(Glossary)) == 0
    assert db.scalar(select(func.count()).select_from(Category)) == 0
    assert db.scalar(select(func.count()).select_from(GlossaryLink)) == 0


def test_legacy_scope_three_values_are_normalized(db: Session) -> None:
    load_seed_data(db)
    legacy_term = db.scalar(select(Glossary).order_by(Glossary.learning_order.desc()))
    assert legacy_term is not None
    legacy_term.priority_level = 3
    legacy_user = User(username="legacy-scope", learning_scope=3, daily_new_limit=20)
    db.add(legacy_user)
    db.commit()

    term_count, user_count = normalize_legacy_scope_values(db)

    assert (term_count, user_count) == (1, 1)
    assert legacy_term.priority_level == 2
    assert legacy_user.learning_scope == 2
