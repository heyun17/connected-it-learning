from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from server.core.learning_day import learning_day_bounds
from server.models import Glossary, GlossaryLink, RelationType, ReviewLog, User, UserTermProgress

STRONG = "강함"
PREREQUISITE_RELATION = "선행 → 후행"


def scope_counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(Glossary.priority_level, func.count(Glossary.term_id))
        .group_by(Glossary.priority_level)
    ).all()
    exact = {int(level): int(count) for level, count in rows}
    return {
        1: exact.get(1, 0),
        2: exact.get(1, 0) + exact.get(2, 0),
    }


def first_seen_today_term_ids(
    db: Session,
    user_id: int,
    now: datetime | None = None,
) -> set[int]:
    day_start, day_end = learning_day_bounds(now)
    first_reviews = (
        select(
            ReviewLog.progress_id.label("progress_id"),
            func.min(ReviewLog.reviewed_at).label("first_reviewed_at"),
        )
        .group_by(ReviewLog.progress_id)
        .subquery()
    )

    rows = db.execute(
        select(UserTermProgress.term_id)
        .join(
            first_reviews,
            first_reviews.c.progress_id == UserTermProgress.progress_id,
        )
        .where(
            UserTermProgress.user_id == user_id,
            first_reviews.c.first_reviewed_at >= day_start,
            first_reviews.c.first_reviewed_at < day_end,
        )
    ).all()
    return {int(term_id) for (term_id,) in rows}


def relation_learning_order(db: Session, learning_scope: int) -> list[int]:
    """Build a deterministic full new-card order for one selected scope.

    Strong relations may pull cards ahead of their base learning_order. All
    relation types except the explicit prerequisite relation are traversed in
    either direction for learning-path purposes. The prerequisite relation keeps
    its semantic direction and guarantees source before target.
    """
    if learning_scope not in (1, 2):
        return []

    glossary_items = list(
        db.scalars(
            select(Glossary)
            .where(Glossary.priority_level <= learning_scope)
            .order_by(Glossary.learning_order, Glossary.term_id)
        ).all()
    )
    if not glossary_items:
        return []

    term_ids = {item.term_id for item in glossary_items}
    order_key = {
        item.term_id: (item.learning_order, item.term_id)
        for item in glossary_items
    }

    regular_neighbors: dict[int, set[int]] = defaultdict(set)
    forward_neighbors: dict[int, set[int]] = defaultdict(set)
    prerequisites: dict[int, set[int]] = defaultdict(set)

    links = db.execute(
        select(GlossaryLink, RelationType)
        .join(
            RelationType,
            GlossaryLink.relation_type_id == RelationType.relation_type_id,
        )
        .where(
            GlossaryLink.strength == STRONG,
            GlossaryLink.source_term_id.in_(term_ids),
            GlossaryLink.target_term_id.in_(term_ids),
        )
    ).all()

    for link, relation_type in links:
        source_id = int(link.source_term_id)
        target_id = int(link.target_term_id)

        if relation_type.name == PREREQUISITE_RELATION:
            forward_neighbors[source_id].add(target_id)
            prerequisites[target_id].add(source_id)
        else:
            regular_neighbors[source_id].add(target_id)
            regular_neighbors[target_id].add(source_id)

    result: list[int] = []
    visited: set[int] = set()
    visiting: set[int] = set()

    def sorted_ids(values: set[int]) -> list[int]:
        return sorted(values, key=lambda term_id: order_key[term_id])

    def visit(term_id: int) -> None:
        if term_id in visited or term_id in visiting:
            return

        visiting.add(term_id)

        for prerequisite_id in sorted_ids(prerequisites.get(term_id, set())):
            visit(prerequisite_id)

        if term_id not in visited:
            visited.add(term_id)
            result.append(term_id)

        next_ids = regular_neighbors.get(term_id, set()) | forward_neighbors.get(term_id, set())
        for neighbor_id in sorted_ids(next_ids):
            visit(neighbor_id)

        visiting.discard(term_id)

    for item in glossary_items:
        visit(item.term_id)

    return result


def build_new_queue(
    db: Session,
    user: User,
    now: datetime | None = None,
) -> tuple[list[int], int, int]:
    """Return (queue, today_first_seen_count, today_target_count)."""
    if user.learning_scope not in (1, 2):
        return [], 0, 0

    current = now or datetime.now(timezone.utc)
    first_seen_today = first_seen_today_term_ids(db, user.user_id, current)
    first_seen_count = len(first_seen_today)
    remaining_slots = max(0, user.daily_new_limit - first_seen_count)

    seen_term_ids = set(
        db.scalars(
            select(UserTermProgress.term_id).where(UserTermProgress.user_id == user.user_id)
        ).all()
    )

    ordered_term_ids = relation_learning_order(db, user.learning_scope)
    unseen = [term_id for term_id in ordered_term_ids if term_id not in seen_term_ids]
    queue = unseen[:remaining_slots]
    today_target_count = first_seen_count + len(queue)
    return queue, first_seen_count, today_target_count


def eligible_unseen_count(db: Session, user: User) -> int:
    if user.learning_scope not in (1, 2):
        return 0

    seen = select(UserTermProgress.term_id).where(UserTermProgress.user_id == user.user_id)
    return int(
        db.scalar(
            select(func.count(Glossary.term_id)).where(
                Glossary.priority_level <= user.learning_scope,
                Glossary.term_id.not_in(seen),
            )
        )
        or 0
    )
