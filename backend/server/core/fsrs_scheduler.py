from datetime import datetime, timezone
from typing import overload

from fsrs import Card, Rating, Scheduler, State

from server.models import UserTermProgress


scheduler = Scheduler()


@overload
def as_utc(value: datetime) -> datetime:
    ...


@overload
def as_utc(value: None) -> None:
    ...


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def build_card(progress: UserTermProgress, now: datetime) -> Card:
    """Rebuild a py-fsrs Card from the persisted progress row."""
    current = as_utc(now)
    if progress.fsrs_state is None:
        return Card(card_id=progress.progress_id, due=current)

    return Card(
        card_id=progress.progress_id,
        state=State[progress.fsrs_state],
        step=progress.fsrs_step,
        stability=progress.fsrs_stability,
        difficulty=progress.fsrs_difficulty,
        due=as_utc(progress.due_at) or current,
        last_review=as_utc(progress.last_reviewed_at),
    )


def review_progress(progress: UserTermProgress, rating_value: int, now: datetime) -> datetime:
    """Apply one rating with py-fsrs and persist the resulting scheduler state."""
    card = build_card(progress, now)
    updated_card, _ = scheduler.review_card(
        card,
        Rating(rating_value),
        review_datetime=as_utc(now),
    )

    progress.fsrs_state = updated_card.state.name
    progress.fsrs_step = updated_card.step
    progress.fsrs_stability = updated_card.stability
    progress.fsrs_difficulty = updated_card.difficulty
    progress.due_at = updated_card.due
    progress.last_reviewed_at = as_utc(now)
    progress.updated_at = as_utc(now)
    return updated_card.due
