"""Deterministic new-card selection, scope, strong relations, and day limits."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from server.core.new_learning import (
    build_new_queue,
    eligible_unseen_count,
    first_seen_today_term_ids,
    relation_learning_order,
    scope_counts,
)
from server.models import Category, Glossary, GlossaryLink, RelationType, ReviewLog, User, UserTermProgress

NOW = datetime(2026, 10, 13, 3, 0, tzinfo=timezone.utc)  # 12:00 KST


def make_user(db: Session, scope: int | None = 2, limit: int = 20) -> User:
    user = User(username="student", learning_scope=scope, daily_new_limit=limit)
    db.add(user)
    db.flush()
    return user


def mark_seen(db: Session, user: User, glossary: Glossary, *, at: datetime = NOW) -> None:
    progress = UserTermProgress(user_id=user.user_id, term_id=glossary.term_id)
    db.add(progress)
    db.flush()
    db.add(ReviewLog(progress_id=progress.progress_id, rating=3, learning_stage=1, reviewed_at=at))
    db.flush()


def test_cumulative_scope_counts_and_order(populated_db: Session) -> None:
    counts = scope_counts(populated_db)
    assert counts == {1: 2, 2: 4, 3: 5}
    assert len(relation_learning_order(populated_db, 1)) == 2
    assert len(relation_learning_order(populated_db, 2)) == 4
    assert len(relation_learning_order(populated_db, 3)) == 5


def test_scope_and_daily_limit_recalculate_after_two_cards(populated_db: Session) -> None:
    db = populated_db
    user = make_user(db, scope=1, limit=20)
    cards = db.query(Glossary).order_by(Glossary.learning_order).all()
    mark_seen(db, user, cards[0])
    mark_seen(db, user, cards[1])

    assert first_seen_today_term_ids(db, user.user_id, NOW) == {
        cards[0].term_id, cards[1].term_id
    }
    assert build_new_queue(db, user, NOW)[0] == []  # 필수 2개 소진

    user.learning_scope = 2  # 권장 총 4개
    user.daily_new_limit = 3
    queue, seen_today, today_target = build_new_queue(db, user, NOW)
    assert (len(queue), seen_today, today_target) == (1, 2, 3)

    user.daily_new_limit = 5
    queue, seen_today, today_target = build_new_queue(db, user, NOW)
    assert (len(queue), seen_today, today_target) == (2, 2, 4)
    assert eligible_unseen_count(db, user) == 2

    user.learning_scope = 3  # 전체 5개, 같은 날 바로 확장
    queue, seen_today, today_target = build_new_queue(db, user, NOW)
    assert (len(queue), seen_today, today_target) == (3, 2, 5)


def test_decreasing_limit_does_not_reset_seen_count(populated_db: Session) -> None:
    db = populated_db
    user = make_user(db, scope=3, limit=3)
    cards = db.query(Glossary).order_by(Glossary.learning_order).all()
    for glossary in cards[:3]:
        mark_seen(db, user, glossary)
    user.daily_new_limit = 1
    queue, already_seen, target = build_new_queue(db, user, NOW)
    assert queue == []
    assert (already_seen, target) == (3, 3)


def test_missing_scope_has_no_new_queue(populated_db: Session) -> None:
    user = make_user(populated_db, scope=None)
    assert build_new_queue(populated_db, user, NOW) == ([], 0, 0)
    assert eligible_unseen_count(populated_db, user) == 0


def test_previous_day_does_not_consume_todays_limit(populated_db: Session) -> None:
    db = populated_db
    user = make_user(db, scope=2, limit=2)
    cards = db.query(Glossary).order_by(Glossary.learning_order).all()
    mark_seen(db, user, cards[0], at=NOW - timedelta(days=1))
    queue, today_seen, today_target = build_new_queue(db, user, NOW)
    assert (len(queue), today_seen, today_target) == (2, 0, 2)
    assert cards[0].term_id not in queue  # 이미 배운 카드는 새 카드 아님


def test_strong_chain_and_cycle_have_no_duplicates(db: Session) -> None:
    category = Category(name="테스트")
    db.add(category)
    db.flush()
    entries = []
    for index, name in enumerate("ABCDEF", 1):
        entry = Glossary(term=name, category_id=category.category_id, learning_order=index, priority_level=1)
        db.add(entry)
        entries.append(entry)
    db.flush()
    together = RelationType(name="함께 사용", is_bidirectional=True)
    db.add(together)
    db.flush()

    by_name = {entry.term: entry.term_id for entry in entries}
    # A -> F -> E plus a cycle F -> A. D has only a weak relationship.
    for source, target, strength in [
        ("A", "F", "강함"), ("F", "E", "강함"), ("F", "A", "강함"), ("A", "D", "약함")
    ]:
        db.add(GlossaryLink(
            source_term_id=by_name[source], target_term_id=by_name[target],
            relation_type_id=together.relation_type_id, strength=strength,
        ))
    db.flush()

    ids = relation_learning_order(db, 1)
    names = [next(entry.term for entry in entries if entry.term_id == identifier) for identifier in ids]
    assert names == ["A", "F", "E", "B", "C", "D"]
    assert len(ids) == len(set(ids)) == 6


def test_prerequisite_before_target_even_if_base_order_is_later(db: Session) -> None:
    category = Category(name="테스트")
    relation = RelationType(name="선행 → 후행", is_bidirectional=False)
    db.add_all([category, relation])
    db.flush()
    entries = [
        Glossary(term=name, category_id=category.category_id, learning_order=index, priority_level=1)
        for index, name in enumerate("ABCD", 1)
    ]
    db.add_all(entries)
    db.flush()
    db.add(GlossaryLink(
        source_term_id=entries[3].term_id,
        target_term_id=entries[1].term_id,
        relation_type_id=relation.relation_type_id,
        strength="강함",
    ))
    db.flush()
    by_id = {entry.term_id: entry.term for entry in entries}
    assert [by_id[key] for key in relation_learning_order(db, 1)] == ["A", "D", "B", "C"]
