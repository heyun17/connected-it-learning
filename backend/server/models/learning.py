from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Column, ForeignKey, Integer, JSON, String, Table, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.db.database import Base


term_tags = Table(
    "term_tags",
    Base.metadata,
    Column("term_id", ForeignKey("glossary.term_id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.tag_id", ondelete="CASCADE"), primary_key=True),
)


class Category(Base):
    __tablename__ = "categories"

    category_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    glossary_items: Mapped[list[Glossary]] = relationship(back_populates="category")


class Tag(Base):
    __tablename__ = "tags"

    tag_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    tag_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="detail")
    criteria_group: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    glossary_items: Mapped[list[Glossary]] = relationship(
        secondary=term_tags,
        back_populates="tags",
    )


class Glossary(Base):
    __tablename__ = "glossary"

    term_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    term: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.category_id"), nullable=False)
    pronunciation_audio: Mapped[str | None] = mapped_column(String(500), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(250), nullable=True)
    full_name_pronunciation_audio: Mapped[str | None] = mapped_column(String(500), nullable=True)
    dictionary_meaning: Mapped[str | None] = mapped_column(Text, nullable=True)
    it_definition: Mapped[str | None] = mapped_column(Text, nullable=True)
    core_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    common_usage: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    usage_example: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    visual_material: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    category: Mapped[Category] = relationship(back_populates="glossary_items")
    tags: Mapped[list[Tag]] = relationship(
        secondary=term_tags,
        back_populates="glossary_items",
    )


class RelationType(Base):
    __tablename__ = "relation_types"

    relation_type_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    is_bidirectional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class GlossaryLink(Base):
    __tablename__ = "glossary_links"
    __table_args__ = (
        UniqueConstraint(
            "source_term_id",
            "target_term_id",
            "relation_type_id",
            name="uq_glossary_link",
        ),
        CheckConstraint("source_term_id <> target_term_id", name="ck_glossary_link_not_self"),
        CheckConstraint("strength IN ('강함', '보통', '약함')", name="ck_glossary_link_strength"),
    )

    link_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_term_id: Mapped[int] = mapped_column(ForeignKey("glossary.term_id", ondelete="CASCADE"), nullable=False)
    target_term_id: Mapped[int] = mapped_column(ForeignKey("glossary.term_id", ondelete="CASCADE"), nullable=False)
    relation_type_id: Mapped[int] = mapped_column(ForeignKey("relation_types.relation_type_id"), nullable=False)
    strength: Mapped[str] = mapped_column(String(10), nullable=False, default="보통")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_term: Mapped[Glossary] = relationship(foreign_keys=[source_term_id])
    target_term: Mapped[Glossary] = relationship(foreign_keys=[target_term_id])
    relation_type: Mapped[RelationType] = relationship()
