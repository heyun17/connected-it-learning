from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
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
    __table_args__ = (
        CheckConstraint("priority_level IN (1, 2, 3)", name="ck_glossary_priority_level"),
        CheckConstraint("learning_order > 0", name="ck_glossary_learning_order"),
    )

    # Stable canonical ID assigned in the master Excel data and preserved across imports.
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
    priority_level: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    learning_order: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)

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
    source_term_id: Mapped[int] = mapped_column(
        ForeignKey("glossary.term_id", ondelete="CASCADE"),
        nullable=False,
    )
    target_term_id: Mapped[int] = mapped_column(
        ForeignKey("glossary.term_id", ondelete="CASCADE"),
        nullable=False,
    )
    relation_type_id: Mapped[int] = mapped_column(
        ForeignKey("relation_types.relation_type_id"),
        nullable=False,
    )
    strength: Mapped[str] = mapped_column(String(10), nullable=False, default="보통")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_term: Mapped[Glossary] = relationship(foreign_keys=[source_term_id])
    target_term: Mapped[Glossary] = relationship(foreign_keys=[target_term_id])
    relation_type: Mapped[RelationType] = relationship()


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "learning_scope IS NULL OR learning_scope IN (1, 2, 3)",
            name="ck_user_learning_scope",
        ),
        CheckConstraint("daily_new_limit >= 1", name="ck_user_daily_new_limit"),
    )

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(100), nullable=False)
    learning_scope: Mapped[int | None] = mapped_column(Integer, nullable=True)
    daily_new_limit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=20,
        server_default="20",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    term_progress: Mapped[list[UserTermProgress]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    display_settings: Mapped[UserDisplaySettings | None] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )
    unlocks: Mapped[list[UserUnlock]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


Index("uq_users_username_lower", func.lower(User.username), unique=True)


class UserDisplaySettings(Base):
    __tablename__ = "user_display_settings"
    __table_args__ = (
        CheckConstraint(
            "font_scale_percent > 0",
            name="ck_user_display_settings_font_scale_positive",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    field_visibility: Mapped[dict[str, bool]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
    font_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="default",
        server_default="default",
    )
    font_scale_percent: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=100,
        server_default="100",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="display_settings")


class UserUnlock(Base):
    __tablename__ = "user_unlocks"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"),
        primary_key=True,
    )
    unlock_key: Mapped[str] = mapped_column(
        String(120),
        primary_key=True,
    )
    unlocked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="unlocks")


class UserTermProgress(Base):
    __tablename__ = "user_term_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "term_id", name="uq_user_term_progress"),
        CheckConstraint("learning_stage IN (1, 2, 3)", name="ck_learning_stage"),
    )

    progress_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    term_id: Mapped[int] = mapped_column(
        ForeignKey("glossary.term_id", ondelete="CASCADE"),
        nullable=False,
    )
    learning_stage: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # FSRS values are prepared now, but scheduling is connected in the next step.
    fsrs_state: Mapped[str | None] = mapped_column(String(50), nullable=True)
    fsrs_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fsrs_stability: Mapped[float | None] = mapped_column(Float, nullable=True)
    fsrs_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="term_progress")
    term: Mapped[Glossary] = relationship()
    review_logs: Mapped[list[ReviewLog]] = relationship(
        back_populates="progress",
        cascade="all, delete-orphan",
    )


class ReviewLog(Base):
    __tablename__ = "review_logs"
    __table_args__ = (
        CheckConstraint("rating IN (1, 3, 4)", name="ck_review_rating"),
        CheckConstraint("learning_stage IN (1, 2, 3)", name="ck_review_learning_stage"),
    )

    review_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    progress_id: Mapped[int] = mapped_column(
        ForeignKey("user_term_progress.progress_id", ondelete="CASCADE"),
        nullable=False,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    learning_stage: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    next_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    progress: Mapped[UserTermProgress] = relationship(back_populates="review_logs")


class LastRating(Base):
    """State needed to replace a user's most recent review in place."""

    __tablename__ = "last_ratings"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )
    review_id: Mapped[int] = mapped_column(
        ForeignKey("review_logs.review_id", ondelete="CASCADE"), nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
