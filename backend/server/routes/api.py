from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from server.db.database import get_db
from server.models import Category, Glossary, GlossaryLink, RelationType, Tag
from server.schemas.learning import (
    CategoryOut,
    GlossaryDetailOut,
    GlossarySummaryOut,
    RelationOut,
    TagOut,
)

router = APIRouter(prefix="/api")


def _glossary_query():
    return select(Glossary).options(joinedload(Glossary.category), selectinload(Glossary.tags))


def _summary(item: Glossary) -> GlossarySummaryOut:
    return GlossarySummaryOut(
        term_id=item.term_id,
        term=item.term,
        category=CategoryOut.model_validate(item.category),
        tags=[TagOut.model_validate(tag) for tag in item.tags],
    )


def _detail(item: Glossary) -> GlossaryDetailOut:
    return GlossaryDetailOut(
        **_summary(item).model_dump(),
        pronunciation_audio=item.pronunciation_audio,
        full_name=item.full_name,
        full_name_pronunciation_audio=item.full_name_pronunciation_audio,
        dictionary_meaning=item.dictionary_meaning,
        it_definition=item.it_definition,
        core_content=item.core_content,
        common_usage=item.common_usage or [],
        usage_example=item.usage_example or [],
        visual_material=item.visual_material or [],
    )


@router.get("/glossary", response_model=list[GlossarySummaryOut])
def list_glossary(db: Session = Depends(get_db)):
    items = db.scalars(_glossary_query().order_by(Glossary.term_id)).all()
    return [_summary(item) for item in items]


@router.get("/glossary/{term_id}", response_model=GlossaryDetailOut)
def get_glossary(term_id: int, db: Session = Depends(get_db)):
    item = db.scalar(_glossary_query().where(Glossary.term_id == term_id))
    if not item:
        raise HTTPException(status_code=404, detail="용어를 찾을 수 없습니다.")
    return _detail(item)


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.category_id)).all()


@router.get("/tags", response_model=list[TagOut])
def list_tags(db: Session = Depends(get_db)):
    return db.scalars(select(Tag).order_by(Tag.tag_id)).all()


@router.get("/relation-types")
def list_relation_types(db: Session = Depends(get_db)):
    items = db.scalars(select(RelationType).order_by(RelationType.relation_type_id)).all()
    return [
        {
            "relation_type_id": item.relation_type_id,
            "name": item.name,
            "is_bidirectional": item.is_bidirectional,
            "description": item.description,
        }
        for item in items
    ]


@router.get("/glossary/{term_id}/links", response_model=list[RelationOut])
def get_glossary_links(term_id: int, db: Session = Depends(get_db)):
    exists = db.scalar(select(Glossary.term_id).where(Glossary.term_id == term_id))
    if not exists:
        raise HTTPException(status_code=404, detail="용어를 찾을 수 없습니다.")

    links = db.scalars(
        select(GlossaryLink)
        .where(
            or_(
                GlossaryLink.source_term_id == term_id,
                GlossaryLink.target_term_id == term_id,
            )
        )
        .options(
            joinedload(GlossaryLink.relation_type),
            joinedload(GlossaryLink.source_term).joinedload(Glossary.category),
            joinedload(GlossaryLink.target_term).joinedload(Glossary.category),
            joinedload(GlossaryLink.source_term).selectinload(Glossary.tags),
            joinedload(GlossaryLink.target_term).selectinload(Glossary.tags),
        )
        .order_by(GlossaryLink.link_id)
    ).unique().all()

    result: list[RelationOut] = []
    strength_order = {"강함": 0, "보통": 1, "약함": 2}

    for link in links:
        current_is_source = link.source_term_id == term_id
        related = link.target_term if current_is_source else link.source_term
        if link.relation_type.is_bidirectional:
            direction = "bidirectional"
        else:
            direction = "outgoing" if current_is_source else "incoming"

        result.append(
            RelationOut(
                link_id=link.link_id,
                relation_type_id=link.relation_type_id,
                relation_type=link.relation_type.name,
                is_bidirectional=link.relation_type.is_bidirectional,
                direction=direction,
                strength=link.strength,
                description=link.description,
                related_term=_summary(related),
            )
        )

    result.sort(key=lambda item: (strength_order.get(item.strength, 9), item.link_id))
    return result
