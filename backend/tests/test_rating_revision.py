from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from server.core.fsrs_scheduler import as_utc, review_progress, scheduler
from server.db.database import get_db
from server.main import api
from server.models import Glossary, ReviewLog, UserTermProgress, UserUnlock
from server.routes import api as api_routes, design_v4, pages


@pytest.fixture
def learning_client(db_factory, populated_db, monkeypatch):
    def isolated_db():
        with db_factory() as db:
            yield db

    monkeypatch.setattr(pages, "SessionLocal", db_factory)
    monkeypatch.setattr(scheduler, "enable_fuzzing", False)
    api.dependency_overrides[get_db] = isolated_db
    try:
        yield TestClient(api)
    finally:
        api.dependency_overrides.pop(get_db, None)


def start(client, name, limit):
    response = client.post("/api/session/login", json={"username": name})
    assert response.status_code == 200
    assert client.put("/api/settings", json={
        "learning_scope": 2, "daily_new_limit": limit,
    }).status_code == 200
    return response.json()["user_id"]


def submit(client, card, rating):
    return client.post("/api/learning/rate", json={
        "rating": rating,
        "term_id": card["term"]["term_id"],
        "expected_review_id": card["latest_review_id"],
        "expected_rating_revision": card["rating_revision"],
    })


def replace(client, review_id, rating, revision=0):
    return client.put(f"/api/learning/rating/{review_id}", json={
        "rating": rating, "revision": revision,
    })


def test_replaces_rating_and_stats_without_changing_new_queue(learning_client, db_factory):
    client = learning_client
    start(client, "new-queue", 2)
    empty_stats = client.get("/api/design-v4/dashboard").json()
    assert empty_stats["learned"] == 0
    assert empty_stats["activity"] == {}
    first = client.get("/api/learning/current").json()
    next_card = submit(client, first, 4).json()
    review_id = next_card["previous_review_id"]
    assert submit(client, first, 4).status_code == 409

    previous = client.get(f"/api/learning/rating/{review_id}").json()
    assert previous["term"] == first["term"]
    assert previous["previous_rating"] == 4
    assert previous["new_position"] == 1

    with db_factory() as db:
        log = db.get(ReviewLog, review_id)
        original_ts = as_utc(log.reviewed_at)
        original_due = as_utc(log.next_due_at)
        expected = UserTermProgress(progress_id=log.progress_id, learning_stage=1)
        expected_due = review_progress(expected, 3, original_ts)
        assert log.rating == 4

    response = replace(client, review_id, 3)
    assert response.status_code == 200, response.text
    assert response.json()["term"] == next_card["term"]
    assert response.json()["new_position"] == next_card["new_position"] == 2
    assert response.json()["completed_count"] == 1
    assert replace(client, review_id, 1).status_code == 409
    assert replace(client, review_id, 3, revision=1).json()["rating_revision"] == 1

    with db_factory() as db:
        [log] = db.scalars(select(ReviewLog)).all()
        assert log.review_id == review_id
        assert log.rating == 3
        assert as_utc(log.reviewed_at) == original_ts
        assert as_utc(log.next_due_at) == as_utc(log.progress.due_at) == expected_due
        assert as_utc(log.next_due_at) != original_due
        assert log.progress.fsrs_state == expected.fsrs_state

    stats = client.get("/api/design-v4/dashboard").json()
    assert stats["learned"] == 1
    assert stats["activity"][stats["date"]] == {
        "total": 1, "fresh": 1, "review": 0, "ratings": [0, 1, 0],
    }
    assert submit(client, response.json(), 4).status_code == 200
    assert replace(client, review_id, 1, revision=1).status_code == 409


def test_replace_on_completion_reconciles_again_count_and_reward(learning_client, db_factory):
    client = learning_client
    start(client, "completion", 1)
    first = client.get("/api/learning/current").json()
    complete = submit(client, first, 4).json()
    assert complete["complete"] is True
    review_id = complete["previous_review_id"]
    assert "pretendard" in client.get("/api/display-settings").json()["available_fonts"]

    reopened = replace(client, review_id, 1).json()
    assert reopened["complete"] is False
    assert reopened["phase"] == "review"
    assert reopened["term"] == first["term"]
    assert reopened["again_count"] == 1
    assert "pretendard" not in client.get("/api/display-settings").json()["available_fonts"]
    with db_factory() as db:
        assert not db.scalars(select(UserUnlock)).all()

    completed_again = replace(client, review_id, 4, revision=1).json()
    assert completed_again["complete"] is True
    assert completed_again["again_count"] == 0
    assert "pretendard" in client.get("/api/display-settings").json()["available_fonts"]
    with db_factory() as db:
        assert len(db.scalars(select(ReviewLog)).all()) == 1

    client.post("/api/session/logout")
    client.post("/api/session/login", json={"username": "completion"})
    assert client.get(f"/api/learning/rating/{review_id}").status_code == 409


def test_replacing_threshold_rating_restores_all_promoted_cards(
    learning_client, db_factory, monkeypatch
):
    client = learning_client
    monkeypatch.setattr(api_routes, "STAGE2_UNLOCK_COUNT", 2)
    user_id = start(client, "threshold", 1)
    now = datetime.now(timezone.utc)
    with db_factory() as db:
        term = db.scalar(select(Glossary).order_by(Glossary.term_id))
        progress = UserTermProgress(user_id=user_id, term_id=term.term_id, learning_stage=1)
        db.add(ReviewLog(
            progress=progress, rating=3, learning_stage=1, reviewed_at=now - timedelta(days=1)
        ))
        db.commit()

    assert client.put("/api/settings", json={
        "learning_scope": 2, "daily_new_limit": 1,
    }).status_code == 200
    current = client.get("/api/learning/current").json()
    result = submit(client, current, 4).json()
    assert result["display_settings_unlocked"] is True
    with db_factory() as db:
        assert db.scalars(select(UserTermProgress.learning_stage)).all() == [2, 2]

    updated = replace(client, result["previous_review_id"], 1).json()
    assert updated["display_settings_unlocked"] is False
    with db_factory() as db:
        assert db.scalars(select(UserTermProgress.learning_stage)).all() == [1, 1]
        assert db.get(ReviewLog, result["previous_review_id"]).learning_stage == 1
        assert len(db.scalars(select(ReviewLog)).all()) == 2


def test_replacing_review_restores_previous_fsrs_and_stage(learning_client, db_factory):
    client = learning_client
    user_id = start(client, "review", 1)
    now = datetime.now(timezone.utc)
    with db_factory() as db:
        for i, term_id in enumerate(db.scalars(select(Glossary.term_id)).all()):
            db.add(UserTermProgress(
                user_id=user_id, term_id=term_id, learning_stage=2, fsrs_state="Review",
                fsrs_stability=3., fsrs_difficulty=5.,
                last_reviewed_at=now - timedelta(days=4),
                due_at=now + timedelta(days=2) if i else now - timedelta(days=1),
            ))
        db.commit()

    assert client.put("/api/settings", json={
        "learning_scope": 2, "daily_new_limit": 1,
    }).status_code == 200
    card = client.get("/api/learning/current").json()
    assert card["phase"] == "review" and card["learning_stage"] == 2
    result = submit(client, card, 4).json()
    review_id = result["previous_review_id"]
    with db_factory() as db:
        log = db.get(ReviewLog, review_id)
        assert log.progress.learning_stage == 3
        baseline = UserTermProgress(
            progress_id=log.progress_id, learning_stage=2, fsrs_state="Review",
            fsrs_stability=3., fsrs_difficulty=5.,
            last_reviewed_at=now - timedelta(days=4), due_at=now - timedelta(days=1),
        )
        expected_due = review_progress(baseline, 1, as_utc(log.reviewed_at))

    assert replace(client, review_id, 1).status_code == 200
    with db_factory() as db:
        [log] = db.scalars(select(ReviewLog)).all()
        assert log.rating == 1 and log.learning_stage == log.progress.learning_stage == 2
        assert log.progress.fsrs_state == baseline.fsrs_state
        assert log.progress.fsrs_stability == baseline.fsrs_stability
        assert as_utc(log.next_due_at) == as_utc(log.progress.due_at) == expected_due


def test_failed_replacement_rolls_back_history_and_progress(
    learning_client, db_factory, monkeypatch
):
    client = learning_client
    start(client, "atomic", 1)
    card = client.get("/api/learning/current").json()
    review_id = submit(client, card, 4).json()["previous_review_id"]

    with db_factory() as db:
        due = db.get(ReviewLog, review_id).next_due_at

    def fail(*args, **kwargs):
        raise RuntimeError("Simulated response computation failure")

    monkeypatch.setattr(api_routes, "_current_response", fail)
    with pytest.raises(RuntimeError, match="response computation failure"):
        replace(client, review_id, 1)

    with db_factory() as db:
        [log] = db.scalars(select(ReviewLog)).all()
        assert log.rating == 4
        assert log.next_due_at == log.progress.due_at == due
        assert "font_tier_1" in db.scalars(select(UserUnlock.unlock_key)).all()


def test_event_ornament_requires_an_earned_slot_and_stays_with_user(
    learning_client, db_factory, monkeypatch
):
    class EventDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 11, 12, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(design_v4, "datetime", EventDateTime)
    client = learning_client
    user_id = start(client, "event-learner", 1)
    ornament = {"slot": 0, "design": 2}
    assert 'href="/event" data-nav="event"' in client.get("/home").text
    event = client.get("/event")
    assert 'id="event" aria-labelledby="event-title">' in event.text
    assert event.text.count('<svg class="tree-art"') == 4
    assert client.post("/api/design-v4/ornaments", json=ornament).status_code == 409
    with db_factory() as db:
        db.add(UserUnlock(user_id=user_id, unlock_key="daily_complete:2026-12-11"))
        db.commit()

    assert client.post("/api/design-v4/ornaments", json=ornament).json() == [ornament]
    assert client.post("/api/design-v4/ornaments", json=ornament).json() == [ornament]
    dashboard = client.get("/api/design-v4/dashboard").json()
    assert dashboard["eventLedger"]["2026-12-11"]["goal"] is True
    assert dashboard["decorations"] == [ornament]

    start(client, "other-learner", 1)
    assert client.get("/api/design-v4/dashboard").json()["decorations"] == []
    assert client.post("/api/design-v4/ornaments", json=ornament).status_code == 409
