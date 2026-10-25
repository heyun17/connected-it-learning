"""API regression tests against the real routers and an isolated test database.

This module requires fsrs, installed by Dockerfile.test. It is skipped when
running in a bare Python environment that does not have that dependency.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

pytest.importorskip("fsrs")

from server.db.database import get_db  # noqa: E402
from server.db.loader import load_seed_data  # noqa: E402
from server.models import (  # noqa: E402
    Category,
    Glossary,
    ReviewLog,
    UserDisplaySettings,
    UserTermProgress,
)
from server.routes import api as api_routes, pages as pages_routes  # noqa: E402


@pytest.fixture
def api_client(
    db_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    # No application lifespan here: creating the production schema / demo data
    # during startup would touch a different engine. Everything lives in db_factory.
    with db_factory() as db:
        assert load_seed_data(db) == 5

    app = FastAPI()
    app.add_middleware(SessionMiddleware, secret_key="isolated-tests-only")
    app.include_router(api_routes.router)
    app.include_router(pages_routes.router)

    def override_db() -> Iterator[Session]:
        with db_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    # Page endpoints use a session factory directly; redirect them to the
    # SAME isolated DB as the API dependency override.
    monkeypatch.setattr(pages_routes, "SessionLocal", db_factory)

    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def login_and_configure(client: TestClient, scope: int = 2, limit: int = 20) -> int:
    reply = client.post("/api/session/login", json={"username": "qa-student"})
    assert reply.status_code == 200
    user_id = reply.json()["user_id"]
    result = client.put(
        "/api/settings", json={"learning_scope": scope, "daily_new_limit": limit}
    )
    assert result.status_code == 200
    return user_id


def test_unauthenticated_requests_and_invalid_input(api_client: TestClient) -> None:
    client = api_client
    assert client.get("/api/session").status_code == 401
    assert client.get("/api/learning/current").status_code == 401
    assert client.get("/api/display-settings").status_code == 401
    assert client.put("/api/settings", json={"learning_scope": 1, "daily_new_limit": 3}).status_code == 401
    assert client.post("/api/session/login", json={"username": "   "}).status_code == 400
    assert client.post("/api/session/login", json={"username": "x" * 101}).status_code == 422

    login_and_configure(client)
    assert client.put("/api/settings", json={"learning_scope": 0, "daily_new_limit": 3}).status_code == 422
    assert client.put("/api/settings", json={"learning_scope": 4, "daily_new_limit": 3}).status_code == 422
    assert client.put("/api/settings", json={"learning_scope": 2, "daily_new_limit": 0}).status_code == 422
    assert client.put("/api/settings", json={"learning_scope": "2", "daily_new_limit": 3}).status_code == 422
    assert client.put("/api/settings", json={"learning_scope": 2, "daily_new_limit": "3"}).status_code == 422
    assert client.post("/api/learning/rate", json={"rating": "3"}).status_code == 422
    assert client.post("/api/session/login", json={"username": "extra-field", "unexpected": True}).status_code == 422
    assert client.post("/api/learning/rate", json={"rating": 2}).status_code == 400
    assert client.put(
        "/api/display-settings",
        json={
            "field_visibility": {"unknown_field": True},
            "font_scale_percent": 100,
        },
    ).status_code == 422


def test_login_reuses_user_case_insensitively_and_logout(api_client: TestClient) -> None:
    client = api_client
    first = client.post("/api/session/login", json={"username": "Qa-student"})
    second = client.post("/api/session/login", json={"username": "qa-STUDENT"})
    assert first.json()["user_id"] == second.json()["user_id"]
    assert client.get("/api/session").status_code == 200
    assert client.post("/api/session/logout").json() == {"ok": True}
    assert client.get("/api/session").status_code == 401


def test_settings_do_not_mark_learning_as_started(api_client: TestClient) -> None:
    client = api_client
    client.post("/api/session/login", json={"username": "qa-student"})
    assert client.get("/home", follow_redirects=False).headers["location"] == "/scope"
    client.put("/api/settings", json={"learning_scope": 2, "daily_new_limit": 3})
    home = client.get("/home")
    assert home.status_code == 200
    assert "학습 시작" in home.text
    assert "이어하기" not in home.text

    assert client.get("/learn").status_code == 200
    home_after_entry = client.get("/home")
    assert "이어하기" in home_after_entry.text


def test_scope_and_limit_recalculate_after_two_new_ratings(api_client: TestClient) -> None:
    client = api_client
    login_and_configure(client, scope=1, limit=20)

    for _ in range(2):
        current = client.get("/api/learning/current").json()
        assert current["phase"] == "new"
        result = client.post("/api/learning/rate", json={"rating": 3})
        assert result.status_code == 200

    # 4 cards total in '권장'; two first-time cards already studied today.
    result = client.put("/api/settings", json={"learning_scope": 2, "daily_new_limit": 3})
    assert result.status_code == 200
    current = client.get("/api/learning/current").json()
    assert current["phase"] == "new"
    assert current["new_total"] == 3
    assert current["new_position"] == 3

    # Raising the quota to 5 still only yields the two unseen in-scope cards.
    client.put("/api/settings", json={"learning_scope": 2, "daily_new_limit": 5})
    current = client.get("/api/learning/current").json()
    assert current["phase"] == "new"
    assert current["new_total"] == 4
    assert current["new_position"] == 3

    # Going to '전체' adds the fifth card without resetting earlier ratings.
    client.put("/api/settings", json={"learning_scope": 3, "daily_new_limit": 5})
    current = client.get("/api/learning/current").json()
    assert current["phase"] == "new"
    assert current["new_total"] == 5
    assert current["new_position"] == 3


def test_five_again_ratings_count_one_unique_card_and_exclude_today(
    api_client: TestClient, db_factory: sessionmaker[Session]
) -> None:
    client = api_client
    user_id = login_and_configure(client, scope=1, limit=1)
    first = client.get("/api/learning/current").json()
    assert first["phase"] == "new"
    assert first["learning_stage"] == 1

    response = None
    for _ in range(5):
        response = client.post("/api/learning/rate", json={"rating": 1})
        assert response.status_code == 200
    assert response is not None
    result = response.json()
    assert result["complete"] is True
    assert result["completed_count"] == 1
    assert result["again_count"] == 5

    with db_factory() as db:
        stored = db.scalars(select(UserTermProgress).where(UserTermProgress.user_id == user_id)).all()
        assert len(stored) == 1
        assert stored[0].learning_stage == 1  # Again never unlocks next stage
        ratings = db.scalars(select(ReviewLog.rating).where(ReviewLog.progress_id == stored[0].progress_id)).all()
        assert ratings == [1] * 5

    # No additional rating on this card after the daily 5-exposure limit.
    after = client.get("/api/learning/current").json()
    assert after["complete"] is True


def test_one_hundred_distinct_good_ratings_unlock_stage_two(
    api_client: TestClient, db_factory: sessionmaker[Session]
) -> None:
    # Add 95 more cards to the five demo items, without any live PostgreSQL access.
    with db_factory() as db:
        category = db.scalar(select(Category).order_by(Category.category_id))
        assert category is not None
        for index in range(6, 101):
            db.add(Glossary(
                term=f"TEST_CARD_{index:02d}", category_id=category.category_id,
                learning_order=index, priority_level=3,
            ))
        db.commit()

    client = api_client
    user_id = login_and_configure(client, scope=3, limit=100)

    locked = client.get("/api/display-settings")
    assert locked.status_code == 200
    assert locked.json()["unlocked"] is False
    assert client.put(
        "/api/display-settings",
        json={
            "field_visibility": {"core_content": True},
            "font_scale_percent": 100,
        },
    ).status_code == 403

    for _ in range(99):
        card = client.get("/api/learning/current").json()
        assert card["phase"] == "new"
        response = client.post("/api/learning/rate", json={"rating": 3})
        assert response.status_code == 200

    with db_factory() as db:
        progress = db.scalars(
            select(UserTermProgress).where(UserTermProgress.user_id == user_id)
        ).all()
        assert len(progress) == 99
        assert all(item.learning_stage == 1 for item in progress)

    assert client.get("/api/display-settings").json()["unlocked"] is False

    card = client.get("/api/learning/current").json()
    assert card["phase"] == "new"
    response = client.post("/api/learning/rate", json={"rating": 3})
    assert response.status_code == 200
    assert response.json()["display_settings_unlocked"] is True

    with db_factory() as db:
        progress = db.scalars(
            select(UserTermProgress).where(UserTermProgress.user_id == user_id)
        ).all()
        assert len(progress) == 100
        assert all(item.learning_stage == 2 for item in progress)
        assert db.scalar(select(func.count()).select_from(ReviewLog)) == 100

    unlocked = client.get("/api/display-settings")
    assert unlocked.status_code == 200
    assert unlocked.json()["unlocked"] is True
    assert unlocked.json()["customized"] is False
    assert unlocked.json()["field_visibility"]["core_content"] is False
    assert unlocked.json()["font_scale_percent"] == 100

    saved = client.put(
        "/api/display-settings",
        json={
            "field_visibility": {"core_content": True},
            "font_scale_percent": 120,
        },
    )
    assert saved.status_code == 200
    assert saved.json()["customized"] is True
    assert saved.json()["field_visibility"]["core_content"] is True
    assert saved.json()["font_scale_percent"] == 120

    with db_factory() as db:
        settings = db.get(UserDisplaySettings, user_id)
        assert settings is not None
        assert settings.field_visibility["core_content"] is True
        assert settings.field_visibility["full_name"] is True
        assert settings.font_scale_percent == 120


def test_due_now_precedes_learn_ahead_and_future_review_is_excluded(
    db_factory: sessionmaker[Session]
) -> None:
    """26 cards: 22 due now, 3 intraday future, 1 main-review future."""
    from server.routes.api import _eligible_review_progresses
    from server.models import User

    now = datetime(2026, 10, 13, 3, 0, tzinfo=timezone.utc)
    with db_factory() as db:
        category = Category(name="대용량 테스트")
        db.add(category)
        user = User(username="review-queue", learning_scope=3, daily_new_limit=1)
        db.add(user)
        db.flush()
        for index in range(26):
            card = Glossary(
                term=f"QUEUE_{index:02d}", category_id=category.category_id,
                learning_order=index + 1, priority_level=3,
            )
            db.add(card)
            db.flush()
            if index < 22:
                due = now - timedelta(minutes=index + 1)
                step = None
                state = "Review"
            elif index < 25:
                due = now + timedelta(minutes=index - 20)
                step = 0
                state = "Relearning" if index == 24 else "Learning"
            else:
                due = now + timedelta(minutes=3)
                step = None
                state = "Review"
            db.add(UserTermProgress(
                user_id=user.user_id, term_id=card.term_id,
                fsrs_state=state, fsrs_step=step, due_at=due,
            ))
        db.commit()
        session = SimpleNamespace(session={})

        selected = _eligible_review_progresses(session, db, user.user_id, now)
        assert len(selected) == 22
        assert all(item.fsrs_state == "Review" for item in selected)
        assert selected[0].due_at < selected[-1].due_at

        # Once no card is due, only intraday Learning/Relearning is eligible.
        for item in selected:
            item.due_at = now + timedelta(minutes=4)
        db.flush()
        selected = _eligible_review_progresses(session, db, user.user_id, now)
        assert len(selected) == 3
        assert {item.fsrs_state for item in selected} == {"Learning", "Relearning"}


def test_new_card_first_even_when_older_review_is_already_due(
    api_client: TestClient, db_factory: sessionmaker[Session]
) -> None:
    client = api_client
    user_id = login_and_configure(client, scope=1, limit=1)
    with db_factory() as db:
        old_card = db.scalar(
            select(Glossary).where(Glossary.priority_level == 1).order_by(Glossary.learning_order)
        )
        assert old_card is not None
        now = datetime.now(timezone.utc)
        progress = UserTermProgress(
            user_id=user_id, term_id=old_card.term_id,
            fsrs_state="Review", fsrs_step=None,
            due_at=now - timedelta(hours=1),
        )
        db.add(progress)
        db.flush()
        db.add(ReviewLog(
            progress_id=progress.progress_id, learning_stage=1, rating=3,
            reviewed_at=now - timedelta(days=2),
        ))
        db.commit()
        old_card_id = old_card.term_id

    # Updating settings reconstructs the new queue from the current DB state.
    client.put("/api/settings", json={"learning_scope": 1, "daily_new_limit": 1})
    first = client.get("/api/learning/current").json()
    assert first["phase"] == "new"
    assert first["term"]["term_id"] != old_card_id

    after_rating = client.post("/api/learning/rate", json={"rating": 3}).json()
    assert after_rating["phase"] == "review"
    assert after_rating["term"]["term_id"] == old_card_id


def test_glossary_and_relation_api_returns_both_link_directions(api_client: TestClient) -> None:
    client = api_client
    records = client.get("/api/glossary")
    assert records.status_code == 200
    assert len(records.json()) == 5
    by_name = {entry["term"]: entry["term_id"] for entry in records.json()}
    a_to_b = client.get(f"/api/glossary/{by_name['Terminal']}/links").json()
    b_to_a = client.get(f"/api/glossary/{by_name['Shell']}/links").json()
    assert any(link["related_term"]["term"] == "Shell" and link["direction"] == "outgoing" for link in a_to_b)
    assert any(link["related_term"]["term"] == "Terminal" and link["direction"] == "incoming" for link in b_to_a)
    assert client.get("/api/glossary/999999").status_code == 404
