"""Real py-fsrs state persistence; requires the Docker test image."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("fsrs")

from server.core.fsrs_scheduler import as_utc, build_card, review_progress  # noqa: E402
from server.models import UserTermProgress  # noqa: E402


def test_naive_time_is_normalized_to_utc() -> None:
    value = datetime(2026, 10, 13, 4, 0)
    assert as_utc(value) == value.replace(tzinfo=timezone.utc)
    assert as_utc(None) is None


def test_fsrs_again_updates_all_state_fields() -> None:
    now = datetime(2026, 10, 13, 3, 0, tzinfo=timezone.utc)
    progress = UserTermProgress(progress_id=123, term_id=1, user_id=1, learning_stage=1)
    due = review_progress(progress, rating_value=1, now=now)
    assert progress.fsrs_state in {"Learning", "Relearning", "Review"}
    assert progress.fsrs_step is not None
    assert progress.fsrs_stability is not None
    assert progress.fsrs_difficulty is not None
    assert as_utc(due) > now
    assert as_utc(progress.due_at) == as_utc(due)
    assert as_utc(progress.last_reviewed_at) == now
    reconstructed = build_card(progress, now + timedelta(seconds=2))
    assert reconstructed.card_id == progress.progress_id
    assert reconstructed.state.name == progress.fsrs_state
