"""Korean study-day boundary and public request contract (Pydantic)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from server.core.learning_day import LEARNING_TIMEZONE, learning_day_bounds
from server.schemas.learning import RatingIn, StudySettingsIn, UsernameIn


def test_korean_day_boundaries_even_when_utc_date_differs() -> None:
    # 2026-10-13 00:05 in Korea equals 2026-10-12 15:05 UTC.
    now = datetime(2026, 10, 12, 15, 5, tzinfo=timezone.utc)
    begin, end = learning_day_bounds(now)
    assert begin == datetime(2026, 10, 12, 15, 0, tzinfo=timezone.utc)
    assert end == datetime(2026, 10, 13, 15, 0, tzinfo=timezone.utc)
    assert begin.astimezone(LEARNING_TIMEZONE).hour == 0


def test_valid_study_settings() -> None:
    settings = StudySettingsIn(learning_scope=2, daily_new_limit=937)
    assert settings.model_dump() == {"learning_scope": 2, "daily_new_limit": 937}


@pytest.mark.parametrize("scope,limit", [(0, 20), (4, 20), (1, 0), (2, -1)])
def test_invalid_study_settings_fail_validation(scope: int, limit: int) -> None:
    with pytest.raises(ValidationError):
        StudySettingsIn(learning_scope=scope, daily_new_limit=limit)


def test_username_maximum_length_is_enforced() -> None:
    with pytest.raises(ValidationError):
        UsernameIn(username="x" * 101)


def test_request_integer_fields_do_not_accept_numeric_strings() -> None:
    with pytest.raises(ValidationError):
        StudySettingsIn(learning_scope="2", daily_new_limit=20)
    with pytest.raises(ValidationError):
        StudySettingsIn(learning_scope=2, daily_new_limit="20")
    with pytest.raises(ValidationError):
        RatingIn(rating="3")


def test_username_requires_a_real_string() -> None:
    with pytest.raises(ValidationError):
        UsernameIn(username=123)


def test_request_models_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        UsernameIn.model_validate({"username": "student", "unexpected": True})
    with pytest.raises(ValidationError):
        StudySettingsIn.model_validate({
            "learning_scope": 2,
            "daily_new_limit": 20,
            "unexpected": True,
        })
    with pytest.raises(ValidationError):
        RatingIn.model_validate({"rating": 3, "unexpected": True})
