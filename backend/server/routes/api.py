from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from collections.abc import Sequence

from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from server.core.fsrs_scheduler import as_utc, review_progress
from server.core.learning_day import (
    LEARN_AHEAD_LIMIT,
    LEARNING_TIMEZONE,
    MAX_DAILY_EXPOSURES,
    STAGE2_UNLOCK_COUNT,
    learning_day_bounds,
)
from server.core.rating_revision import ProgressSnapshot, RatingSnapshot
from server.db.database import get_db
from server.models import (
    Category,
    Glossary,
    GlossaryLink,
    LastRating,
    RelationType,
    ReviewLog,
    Tag,
    User,
    UserDisplaySettings,
    UserTermProgress,
    UserUnlock,
)
from server.routes.pages import initialize_learning_session, invalidate_learning_session
from server.schemas.learning import (
    CategoryOut,
    DisplaySettingsIn,
    DisplaySettingsOut,
    GlossaryDetailOut,
    GlossarySummaryOut,
    LearningCardOut,
    RatingIn,
    RatingReplacementIn,
    RelationOut,
    SessionUserOut,
    StudySettingsIn,
    StudySettingsOut,
    TagOut,
    UsernameIn,
)

router = APIRouter(prefix="/api")

DEFAULT_DISPLAY_FIELD_VISIBILITY = {
    "full_name": True,
    "dictionary_meaning": True,
    "it_definition": True,
    "core_content": False,
    "common_usage": True,
    "usage_example": False,
}

FONT_TIERS = {
    "default": ["default"],
    "tier1": ["pretendard"],
    "tier2": [
        "nanum-square",
        "nanum-myeongjo",
        "nanum-barun-gothic",
        "ridi-batang",
        "gmarket-sans",
    ],
    "tier3": [
        "nanum-square-neo",
        "nanum-square-round",
        "maru-buri",
        "line-seed-kr",
        "gangwon-education-modu",
        "gg-century-batang",
    ],
}

FONT_TIER_UNLOCK_KEYS = {
    "tier1": "font_tier_1",
    "tier2": "font_tier_2",
    "tier3": "font_tier_3",
}


def _glossary_query() -> Select[tuple[Glossary]]:
    return select(Glossary).options(
        joinedload(Glossary.category),
        selectinload(Glossary.tags),
    )


def _summary(item: Glossary) -> GlossarySummaryOut:
    return GlossarySummaryOut(
        term_id=item.term_id,
        term=item.term,
        category=CategoryOut.model_validate(item.category),
        tags=[TagOut.model_validate(tag) for tag in item.tags],
        priority_level=item.priority_level,
        learning_order=item.learning_order,
    )


def _detail(item: Glossary) -> GlossaryDetailOut:
    return GlossaryDetailOut(
        **_summary(item).model_dump(),
        pronunciation_audio=None if any('\u1100' <= ch <= '\u11ff' or '\u3130' <= ch <= '\u318f' or '\uac00' <= ch <= '\ud7ff' or '\ua960' <= ch <= '\ua97f' or '\uffa0' <= ch <= '\uffdc' for ch in item.term) else item.pronunciation_audio,
        full_name=item.full_name,
        full_name_pronunciation_audio=None if any('\u1100' <= ch <= '\u11ff' or '\u3130' <= ch <= '\u318f' or '\uac00' <= ch <= '\ud7ff' or '\ua960' <= ch <= '\ua97f' or '\uffa0' <= ch <= '\uffdc' for ch in (item.full_name or '')) else item.full_name_pronunciation_audio,
        dictionary_meaning=item.dictionary_meaning,
        it_definition=item.it_definition,
        core_content=item.core_content,
        common_usage=item.common_usage or [],
        usage_example=item.usage_example or [],
        visual_material=item.visual_material or [],
    )


def _require_user_id(request: Request) -> int:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="사용자 이름을 먼저 입력해 주세요.")
    return int(user_id)


def _ensure_learning_session(request: Request, db: Session, user_id: int) -> None:
    if "new_queue" not in request.session:
        initialize_learning_session(request, db, user_id)


def _daily_review_count(
    db: Session,
    progress_id: int,
    now: datetime | None = None,
) -> int:
    day_start, day_end = learning_day_bounds(now)
    return int(
        db.scalar(
            select(func.count(ReviewLog.review_id)).where(
                ReviewLog.progress_id == progress_id,
                ReviewLog.reviewed_at >= day_start,
                ReviewLog.reviewed_at < day_end,
            )
        )
        or 0
    )


def _daily_limited_progress_ids(
    db: Session,
    user_id: int,
    now: datetime | None = None,
) -> set[int]:
    day_start, day_end = learning_day_bounds(now)
    rows = db.execute(
        select(ReviewLog.progress_id)
        .join(
            UserTermProgress,
            ReviewLog.progress_id == UserTermProgress.progress_id,
        )
        .where(
            UserTermProgress.user_id == user_id,
            ReviewLog.reviewed_at >= day_start,
            ReviewLog.reviewed_at < day_end,
        )
        .group_by(ReviewLog.progress_id)
        .having(func.count(ReviewLog.review_id) >= MAX_DAILY_EXPOSURES)
    ).all()
    return {int(progress_id) for (progress_id,) in rows}


def _daily_learning_summary(
    db: Session,
    user_id: int,
    now: datetime | None = None,
) -> tuple[int, int]:
    day_start, day_end = learning_day_bounds(now)

    base_conditions = (
        UserTermProgress.user_id == user_id,
        ReviewLog.reviewed_at >= day_start,
        ReviewLog.reviewed_at < day_end,
    )

    completed_count = int(
        db.scalar(
            select(func.count(func.distinct(ReviewLog.progress_id)))
            .join(
                UserTermProgress,
                ReviewLog.progress_id == UserTermProgress.progress_id,
            )
            .where(*base_conditions)
        )
        or 0
    )

    again_count = int(
        db.scalar(
            select(func.count(ReviewLog.review_id))
            .join(
                UserTermProgress,
                ReviewLog.progress_id == UserTermProgress.progress_id,
            )
            .where(
                *base_conditions,
                ReviewLog.rating == 1,
            )
        )
        or 0
    )

    return completed_count, again_count



def _stage1_completed_progress_ids(db: Session, user_id: int) -> list[int]:
    rows = db.execute(
        select(ReviewLog.progress_id)
        .join(
            UserTermProgress,
            ReviewLog.progress_id == UserTermProgress.progress_id,
        )
        .where(
            UserTermProgress.user_id == user_id,
            ReviewLog.learning_stage == 1,
            ReviewLog.rating.in_((3, 4)),
        )
        .distinct()
    ).all()
    return [int(progress_id) for (progress_id,) in rows]


def _user_unlock_keys(db: Session, user_id: int) -> set[str]:
    return set(
        db.scalars(
            select(UserUnlock.unlock_key).where(UserUnlock.user_id == user_id)
        ).all()
    )


def _available_font_keys(db: Session, user_id: int) -> list[str]:
    unlocks = _user_unlock_keys(db, user_id)
    result = list(FONT_TIERS["default"])
    for tier in ("tier1", "tier2", "tier3"):
        if FONT_TIER_UNLOCK_KEYS[tier] in unlocks:
            result.extend(FONT_TIERS[tier])
    return result


def _record_daily_completion_and_font_unlocks(
    db: Session,
    user_id: int,
    *,
    now: datetime | None = None,
) -> str | None:
    current = (now or datetime.now(timezone.utc)).astimezone(LEARNING_TIMEZONE)
    today_key = f"daily_complete:{current.date().isoformat()}"
    unlocks = _user_unlock_keys(db, user_id)

    if today_key not in unlocks:
        db.add(UserUnlock(user_id=user_id, unlock_key=today_key))
        db.flush()
        unlocks.add(today_key)

    daily_dates = sorted(
        datetime.fromisoformat(key.split(":", 1)[1]).date()
        for key in unlocks
        if key.startswith("daily_complete:")
    )
    streak = 0
    cursor = current.date()
    date_set = set(daily_dates)
    while cursor in date_set:
        streak += 1
        cursor -= timedelta(days=1)

    completed_cards = len(_stage1_completed_progress_ids(db, user_id))
    messages: list[str] = []

    tier1_key = FONT_TIER_UNLOCK_KEYS["tier1"]
    tier2_key = FONT_TIER_UNLOCK_KEYS["tier2"]
    tier3_key = FONT_TIER_UNLOCK_KEYS["tier3"]

    if tier1_key not in unlocks:
        db.add(UserUnlock(user_id=user_id, unlock_key=tier1_key))
        unlocks.add(tier1_key)
        messages.append("첫 학습일 완주 보상으로 Pretendard가 해금되었습니다.")

    if completed_cards >= 500 and tier3_key not in unlocks:
        early_tier2 = tier2_key not in unlocks
        if early_tier2:
            db.add(UserUnlock(user_id=user_id, unlock_key=tier2_key))
            unlocks.add(tier2_key)
        db.add(UserUnlock(user_id=user_id, unlock_key=tier3_key))
        unlocks.add(tier3_key)
        if early_tier2:
            messages.append("서로 다른 카드 500개 학습을 먼저 달성해 2차·3차 폰트를 동시에 해금했습니다.")
        else:
            messages.append("서로 다른 카드 500개 학습 달성으로 3차 폰트가 해금되었습니다.")
    elif streak >= 7 and tier2_key not in unlocks:
        db.add(UserUnlock(user_id=user_id, unlock_key=tier2_key))
        unlocks.add(tier2_key)
        messages.append("7일 연속 완주로 2차 폰트가 해금되었습니다.")

    db.flush()
    return " ".join(messages) or None


def _display_settings_unlocked(db: Session, user_id: int) -> bool:
    return len(_stage1_completed_progress_ids(db, user_id)) >= STAGE2_UNLOCK_COUNT


def _promote_stage1_completions_if_unlocked(
    db: Session, user_id: int
) -> list[tuple[int, datetime]]:
    """Unlock stage 2 after 100 distinct terms complete stage 1.

    Until the threshold is reached, a term that received Good/Easy in stage 1
    remains displayed as stage 1 on same-day reviews. Once unlocked, every term
    that has already completed stage 1 advances to stage 2 for its next review.
    """
    completed_ids = _stage1_completed_progress_ids(db, user_id)
    if len(completed_ids) < STAGE2_UNLOCK_COUNT:
        return []

    rows = db.scalars(
        select(UserTermProgress).where(
            UserTermProgress.user_id == user_id,
            UserTermProgress.learning_stage == 1,
            UserTermProgress.progress_id.in_(completed_ids),
        )
    ).all()
    promoted = [(row.progress_id, row.updated_at) for row in rows]
    for row in rows:
        row.learning_stage = 2
    return promoted


def _learning_due_overrides(request: Request) -> dict[int, datetime]:
    """Return transient intraday queue due overrides stored in the session.

    These values affect display order only. The persisted FSRS due_at is never
    changed by this queue-spacing rule.
    """
    raw = request.session.get("learning_due_overrides", {})
    result: dict[int, datetime] = {}
    if not isinstance(raw, dict):
        return result

    for key, value in raw.items():
        try:
            progress_id = int(key)
            parsed = datetime.fromisoformat(str(value))
        except (TypeError, ValueError):
            continue
        result[progress_id] = as_utc(parsed)
    return result


def _set_learning_due_override(
    request: Request,
    progress_id: int,
    due: datetime | None,
) -> None:
    overrides = {
        str(key): value.isoformat()
        for key, value in _learning_due_overrides(request).items()
    }
    key = str(progress_id)
    if due is None:
        overrides.pop(key, None)
    else:
        overrides[key] = as_utc(due).isoformat()

    if overrides:
        request.session["learning_due_overrides"] = overrides
    else:
        request.session.pop("learning_due_overrides", None)


def _effective_due(request: Request, progress: UserTermProgress) -> datetime | None:
    override = _learning_due_overrides(request).get(progress.progress_id)
    return override or as_utc(progress.due_at)


def _eligible_review_progresses(
    request: Request,
    db: Session,
    user_id: int,
    now: datetime,
) -> list[UserTermProgress]:
    """Return cards in the two-stage order used for intraday learning.

    Due-now cards are exhausted first. Only after that queue is empty can
    Learning/Relearning cards inside the 20-minute learn-ahead window be shown.
    A transient queue due override may be used to prevent an intraday learning
    card from appearing immediately after it was just answered.
    """
    now = as_utc(now)
    cutoff = now + LEARN_AHEAD_LIMIT
    limited_progress_ids = _daily_limited_progress_ids(db, user_id, now)

    rows = list(
        db.scalars(
            select(UserTermProgress).where(UserTermProgress.user_id == user_id)
        ).all()
    )
    if limited_progress_ids:
        rows = [row for row in rows if row.progress_id not in limited_progress_ids]

    def sort_key(row: UserTermProgress) -> tuple[bool, datetime, int]:
        due = _effective_due(request, row)
        return (due is not None, due or datetime.min.replace(tzinfo=timezone.utc), row.progress_id)

    due_now = [
        row
        for row in rows
        if _effective_due(request, row) is None
        or _effective_due(request, row) <= now
    ]
    if due_now:
        return sorted(due_now, key=sort_key)

    learn_ahead = [
        row
        for row in rows
        if row.fsrs_step is not None
        and _effective_due(request, row) is not None
        and now < _effective_due(request, row) <= cutoff
    ]
    return sorted(learn_ahead, key=sort_key)


def _has_due_main_review(
    request: Request,
    db: Session,
    user_id: int,
    now: datetime,
    *,
    exclude_progress_id: int,
) -> bool:
    """Whether the main queue still has a due non-learning review card."""
    limited_progress_ids = _daily_limited_progress_ids(db, user_id, now)
    rows = list(
        db.scalars(
            select(UserTermProgress).where(
                UserTermProgress.user_id == user_id,
                UserTermProgress.progress_id != exclude_progress_id,
                UserTermProgress.fsrs_step.is_(None),
            )
        ).all()
    )
    for row in rows:
        if row.progress_id in limited_progress_ids:
            continue
        due = _effective_due(request, row)
        if due is None or due <= now:
            return True
    return False


def _requeue_intraday_learning(
    request: Request,
    db: Session,
    user_id: int,
    progress: UserTermProgress,
    now: datetime,
) -> None:
    """Apply the intraday anti-immediate-repeat queue rule.

    The FSRS due_at remains untouched. When the just-answered intraday learning
    card would be pulled straight back by Learn Ahead and the main review queue
    is empty, temporarily position it just after the next intraday learning card
    when possible. This is a queue-only adjustment.
    """
    _set_learning_due_override(request, progress.progress_id, None)

    if progress.fsrs_step is None or progress.due_at is None:
        return

    now = as_utc(now)
    entry_due = as_utc(progress.due_at)
    cutoff = now + LEARN_AHEAD_LIMIT
    if entry_due > cutoff:
        return

    # The queue is considered collapsed only when the main review queue is empty.
    if _has_due_main_review(
        request,
        db,
        user_id,
        now,
        exclude_progress_id=progress.progress_id,
    ):
        return

    limited_progress_ids = _daily_limited_progress_ids(db, user_id, now)
    others = list(
        db.scalars(
            select(UserTermProgress).where(
                UserTermProgress.user_id == user_id,
                UserTermProgress.progress_id != progress.progress_id,
                UserTermProgress.fsrs_step.is_not(None),
                UserTermProgress.due_at.is_not(None),
            )
        ).all()
    )
    candidates: list[tuple[datetime, int]] = []
    for other in others:
        if other.progress_id in limited_progress_ids:
            continue
        due = _effective_due(request, other)
        if due is not None:
            candidates.append((due, other.progress_id))

    if not candidates:
        return

    next_due, _ = min(candidates, key=lambda item: (item[0], item[1]))

    # Only move the card when it would otherwise be shown immediately, and
    # keep the temporary due inside the learn-ahead window.
    if next_due >= entry_due and next_due + timedelta(seconds=1) < cutoff:
        _set_learning_due_override(
            request,
            progress.progress_id,
            next_due + timedelta(seconds=1),
        )


def _next_review_progress(
    request: Request,
    db: Session,
    user_id: int,
    now: datetime,
) -> UserTermProgress | None:
    eligible = _eligible_review_progresses(request, db, user_id, now)
    return eligible[0] if eligible else None

def _learning_card_response(
    request: Request,
    db: Session,
    *,
    now: datetime,
) -> LearningCardOut:
    user_id = _require_user_id(request)
    completed_count, again_count = _daily_learning_summary(db, user_id, now)
    display_settings_unlocked = _display_settings_unlocked(db, user_id)
    new_queue = [int(value) for value in request.session.get("new_queue", [])]
    new_total = int(request.session.get("new_total", len(new_queue)))

    if new_queue:
        request.session.pop("current_review_progress_id", None)
        term_id = new_queue[0]
        phase = "new"
        new_position = new_total - len(new_queue) + 1
        progress = db.scalar(
            select(UserTermProgress).where(
                UserTermProgress.user_id == user_id,
                UserTermProgress.term_id == term_id,
            )
        )
    else:
        progress = _next_review_progress(request, db, user_id, now)
        if progress is None:
            request.session.pop("current_review_progress_id", None)
            if new_total == 0 and completed_count == 0:
                done_message = "현재 학습할 카드가 없습니다."
            else:
                done_message = "오늘의 학습을 완료했습니다."
                unlock_message = _record_daily_completion_and_font_unlocks(
                    db, user_id, now=now
                )
                if unlock_message:
                    done_message = f"{done_message} {unlock_message}"

            return LearningCardOut(
                complete=True,
                completed_count=completed_count,
                again_count=again_count,
                new_total=new_total,
                display_settings_unlocked=display_settings_unlocked,
                message=done_message,
            )

        request.session["current_review_progress_id"] = progress.progress_id
        term_id = progress.term_id
        phase = "review"
        new_position = new_total

    item = db.scalar(_glossary_query().where(Glossary.term_id == term_id))
    if not item:
        raise HTTPException(status_code=404, detail="현재 학습 용어를 찾을 수 없습니다.")

    learning_stage = progress.learning_stage if progress else 1

    return LearningCardOut(
        complete=False,
        phase=phase,
        term=_detail(item),
        learning_stage=learning_stage,
        new_position=new_position,
        new_total=new_total,
        completed_count=completed_count,
        again_count=again_count,
        display_settings_unlocked=display_settings_unlocked,
    )


@router.post("/session/login", response_model=SessionUserOut)
def login(
    payload: UsernameIn,
    request: Request,
    db: Session = Depends(get_db),
) -> SessionUserOut:
    username = payload.username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="사용자 이름을 입력해 주세요.")

    if len(username) > 100:
        raise HTTPException(status_code=400, detail="사용자 이름은 100자 이하로 입력해 주세요.")

    user = db.scalar(
        select(User).where(func.lower(User.username) == username.lower())
    )

    if not user:
        user = User(username=username)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            user = db.scalar(
                select(User).where(func.lower(User.username) == username.lower())
            )
            if not user:
                raise
        else:
            db.refresh(user)

    request.session.clear()
    request.session["user_id"] = user.user_id
    request.session["username"] = user.username
    return SessionUserOut(user_id=user.user_id, username=user.username)


@router.post("/session/logout")
def logout(request: Request) -> dict[str, bool]:
    # Every rating is committed immediately.
    # An answer that was only revealed but not rated has no DB record.
    request.session.clear()
    return {"ok": True}


@router.get("/session", response_model=SessionUserOut)
def current_session(request: Request, db: Session = Depends(get_db)) -> SessionUserOut:
    user_id = _require_user_id(request)
    user = db.get(User, user_id)
    if not user:
        request.session.clear()
        raise HTTPException(status_code=401, detail="사용자 정보를 찾을 수 없습니다.")
    return SessionUserOut(user_id=user.user_id, username=user.username)


@router.put("/settings", response_model=StudySettingsOut)
def update_study_settings(
    payload: StudySettingsIn,
    request: Request,
    db: Session = Depends(get_db),
) -> StudySettingsOut:
    user_id = _require_user_id(request)
    user = _lock_learning_user(db, user_id)

    user.learning_scope = payload.learning_scope
    user.daily_new_limit = payload.daily_new_limit
    db.commit()

    # Rebuild today's queue immediately so widening the learning scope or
    # increasing the daily-new limit can add eligible new cards on the same day.
    # Already-rated cards and Review Log rows are preserved.
    invalidate_learning_session(request)
    initialize_learning_session(request, db, user_id)

    return StudySettingsOut(
        learning_scope=user.learning_scope,
        daily_new_limit=user.daily_new_limit,
    )


@router.get("/display-settings", response_model=DisplaySettingsOut)
def get_display_settings(
    request: Request,
    db: Session = Depends(get_db),
) -> DisplaySettingsOut:
    user_id = _require_user_id(request)
    unlocked = _display_settings_unlocked(db, user_id)
    settings = db.get(UserDisplaySettings, user_id)

    available_fonts = _available_font_keys(db, user_id)
    return DisplaySettingsOut(
        unlocked=unlocked,
        customized=bool(settings and settings.field_visibility),
        field_visibility=(
            {
                **DEFAULT_DISPLAY_FIELD_VISIBILITY,
                **settings.field_visibility,
            }
            if settings
            else DEFAULT_DISPLAY_FIELD_VISIBILITY
        ),
        font_key=settings.font_key if settings and settings.font_key in available_fonts else "default",
        available_fonts=available_fonts,
        font_scale_percent=settings.font_scale_percent if settings else 100,
    )


@router.put("/display-settings", response_model=DisplaySettingsOut)
def update_display_settings(
    payload: DisplaySettingsIn,
    request: Request,
    db: Session = Depends(get_db),
) -> DisplaySettingsOut:
    user_id = _require_user_id(request)
    _lock_learning_user(db, user_id)
    if not _display_settings_unlocked(db, user_id):
        raise HTTPException(
            status_code=403,
            detail=f"서로 다른 용어 {STAGE2_UNLOCK_COUNT}개의 1단계를 완료하면 화면 설정을 사용할 수 있습니다.",
        )

    field_visibility = {
        **DEFAULT_DISPLAY_FIELD_VISIBILITY,
        **dict(payload.field_visibility),
    }
    available_fonts = _available_font_keys(db, user_id)
    if payload.font_key not in available_fonts:
        raise HTTPException(status_code=422, detail="아직 해금되지 않은 폰트입니다.")

    settings = db.get(UserDisplaySettings, user_id)
    if settings is None:
        settings = UserDisplaySettings(
            user_id=user_id,
            field_visibility=field_visibility,
            font_key=payload.font_key,
            font_scale_percent=payload.font_scale_percent,
        )
        db.add(settings)
    else:
        settings.field_visibility = field_visibility
        settings.font_key = payload.font_key
        settings.font_scale_percent = payload.font_scale_percent

    db.commit()
    db.refresh(settings)

    return DisplaySettingsOut(
        unlocked=True,
        customized=True,
        field_visibility=settings.field_visibility,
        font_key=settings.font_key,
        available_fonts=available_fonts,
        font_scale_percent=settings.font_scale_percent,
    )


def _lock_learning_user(db: Session, user_id: int) -> User:
    # Ratings and completion rewards share user-wide counters and unlocks.
    user = db.scalar(select(User).where(User.user_id == user_id).with_for_update())
    if user is None:
        raise HTTPException(status_code=401, detail="사용자 정보를 찾을 수 없습니다.")
    return user


def _sync_learning_queue(
    request: Request, db: Session, user_id: int, last: LastRating | None
) -> None:
    review_id = last.review_id if last else None
    if request.session.get("learning_queue_review_id") != review_id:
        invalidate_learning_session(request)
    _ensure_learning_session(request, db, user_id)
    request.session["learning_queue_review_id"] = review_id


def _editable_log(
    request: Request, db: Session, last: LastRating | None, now: datetime
) -> ReviewLog | None:
    if last is None or request.session.get("editable_review_id") != last.review_id:
        return None
    log = db.get(ReviewLog, last.review_id)
    start, end = learning_day_bounds(now)
    if log is None or not start <= as_utc(log.reviewed_at) < end:
        return None
    return log


def _current_response(
    request: Request, db: Session, last: LastRating | None, now: datetime
) -> LearningCardOut:
    response = _learning_card_response(request, db, now=now)
    if last is not None:
        response.latest_review_id = last.review_id
        response.rating_revision = last.revision
        if _editable_log(request, db, last, now) is not None:
            response.previous_review_id = last.review_id
    return response


def _validate_rating(rating: int) -> None:
    if rating not in (1, 3, 4):
        raise HTTPException(status_code=400, detail="평가는 다시(1), 보통(3), 쉬움(4)만 사용할 수 있습니다.")


def _apply_rating(
    db: Session, progress: UserTermProgress, log: ReviewLog, rating: int
) -> list[tuple[int, datetime]]:
    log.rating = rating
    log.next_due_at = review_progress(progress, rating, as_utc(log.reviewed_at))
    db.flush()

    promoted = []
    if rating in (3, 4):
        if log.learning_stage == 1:
            promoted = _promote_stage1_completions_if_unlocked(db, progress.user_id)
        elif log.learning_stage == 2:
            progress.learning_stage = 3

    db.flush()
    return promoted


def _finish_rating(
    request: Request,
    db: Session,
    progress: UserTermProgress,
    last: LastRating,
    snapshot: RatingSnapshot,
    now: datetime,
) -> LearningCardOut:
    user_id = progress.user_id
    request.session["editable_review_id"] = last.review_id
    request.session["learning_queue_review_id"] = last.review_id
    request.session.pop("current_review_progress_id", None)
    if snapshot.phase == "review":
        _requeue_intraday_learning(request, db, user_id, progress, now)

    unlocks_before_completion = _user_unlock_keys(db, user_id)
    response = _current_response(request, db, last, now)
    snapshot.unlock_keys = sorted(_user_unlock_keys(db, user_id) - unlocks_before_completion)
    last.snapshot = snapshot.model_dump(mode="json")
    db.add(last)
    db.commit()
    return response


@router.get("/learning/current", response_model=LearningCardOut)
def current_learning_card(
    request: Request,
    db: Session = Depends(get_db),
) -> LearningCardOut:
    user_id = _require_user_id(request)
    _lock_learning_user(db, user_id)
    last = db.get(LastRating, user_id)
    _sync_learning_queue(request, db, user_id, last)
    response = _current_response(request, db, last, datetime.now(timezone.utc))
    db.commit()
    return response


@router.post("/learning/rate", response_model=LearningCardOut)
def rate_learning_card(
    payload: RatingIn,
    request: Request,
    db: Session = Depends(get_db),
) -> LearningCardOut:
    _validate_rating(payload.rating)
    user_id = _require_user_id(request)
    _lock_learning_user(db, user_id)
    last = db.get(LastRating, user_id)
    if payload.term_id is not None and (
        payload.expected_review_id != (last.review_id if last else None)
        or payload.expected_rating_revision != (last.revision if last else None)
    ):
        raise HTTPException(status_code=409, detail="학습 평가가 변경됐어요. 현재 카드를 다시 불러옵니다.")
    _sync_learning_queue(request, db, user_id, last)

    new_queue = [int(value) for value in request.session.get("new_queue", [])]
    new_total = int(request.session.get("new_total", len(new_queue)))
    now = datetime.now(timezone.utc)

    if new_queue:
        phase = "new"
        term_id = new_queue[0]
        progress = db.scalar(
            select(UserTermProgress).where(
                UserTermProgress.user_id == user_id,
                UserTermProgress.term_id == term_id,
            )
        )
    else:
        phase = "review"
        current_progress_id = request.session.get("current_review_progress_id")
        if current_progress_id is not None:
            progress = db.scalar(
                select(UserTermProgress).where(
                    UserTermProgress.progress_id == int(current_progress_id),
                    UserTermProgress.user_id == user_id,
                )
            )
        else:
            progress = _next_review_progress(request, db, user_id, now)
        term_id = progress.term_id if progress else None

    if payload.term_id is not None and payload.term_id != term_id:
        raise HTTPException(status_code=409, detail="학습 카드가 변경됐어요. 현재 카드를 다시 불러옵니다.")

    if term_id is None:
        response = _current_response(request, db, last, now)
        db.commit()
        return response

    if progress is None:
        progress = UserTermProgress(user_id=user_id, term_id=term_id, learning_stage=1)
        db.add(progress)
        db.flush()

    if _daily_review_count(db, progress.progress_id, now) >= MAX_DAILY_EXPOSURES:
        if phase == "new":
            request.session["new_queue"] = new_queue[1:]
        else:
            request.session.pop("current_review_progress_id", None)
        response = _current_response(request, db, last, now)
        db.commit()
        return response

    snapshot = RatingSnapshot(
        progress=ProgressSnapshot.capture(progress),
        phase=phase,
        new_position=(new_total - len(new_queue) + 1) if new_queue else new_total,
        new_total=new_total,
        due_override=_learning_due_overrides(request).get(progress.progress_id),
    )
    log = ReviewLog(
        progress=progress,
        rating=payload.rating,
        learning_stage=progress.learning_stage,
        reviewed_at=now,
    )
    db.add(log)
    snapshot.promoted = _apply_rating(db, progress, log, payload.rating)
    if last is None:
        last = LastRating(user_id=user_id, review_id=log.review_id, revision=0)
    else:
        last.review_id = log.review_id
        last.revision = 0
    if new_queue:
        request.session["new_queue"] = new_queue[1:]
    return _finish_rating(request, db, progress, last, snapshot, now)


def _require_editable_log(
    request: Request, db: Session, user_id: int, review_id: int, now: datetime
) -> tuple[LastRating, ReviewLog]:
    last = db.get(LastRating, user_id)
    log = _editable_log(request, db, last, now)
    if last is None or log is None or log.review_id != review_id:
        raise HTTPException(status_code=409, detail="현재 학습일의 직전 평가만 바꿀 수 있어요.")
    return last, log


@router.get("/learning/rating/{review_id}", response_model=LearningCardOut)
def previous_learning_card(
    review_id: int, request: Request, db: Session = Depends(get_db)
) -> LearningCardOut:
    user_id = _require_user_id(request)
    _lock_learning_user(db, user_id)
    now = datetime.now(timezone.utc)
    last, log = _require_editable_log(request, db, user_id, review_id, now)
    snapshot = RatingSnapshot.model_validate(last.snapshot)
    item = db.scalar(_glossary_query().where(Glossary.term_id == log.progress.term_id))
    if item is None:
        raise HTTPException(status_code=404, detail="이전 학습 용어를 찾을 수 없습니다.")
    completed_count, again_count = _daily_learning_summary(db, user_id, now)
    return LearningCardOut(
        complete=False,
        term=_detail(item),
        phase=snapshot.phase,
        learning_stage=log.learning_stage,
        new_position=snapshot.new_position,
        new_total=snapshot.new_total,
        completed_count=completed_count,
        again_count=again_count,
        display_settings_unlocked=_display_settings_unlocked(db, user_id),
        previous_review_id=last.review_id,
        rating_revision=last.revision,
        previous_rating=log.rating,
    )


@router.put("/learning/rating/{review_id}", response_model=LearningCardOut)
def replace_learning_rating(
    review_id: int,
    payload: RatingReplacementIn,
    request: Request,
    db: Session = Depends(get_db),
) -> LearningCardOut:
    _validate_rating(payload.rating)
    user_id = _require_user_id(request)
    _lock_learning_user(db, user_id)
    now = datetime.now(timezone.utc)
    last, log = _require_editable_log(request, db, user_id, review_id, now)
    if payload.revision != last.revision:
        raise HTTPException(status_code=409, detail="평가가 이미 수정됐어요. 현재 카드를 다시 불러옵니다.")

    if log.rating == payload.rating:
        response = _current_response(request, db, last, now)
        db.commit()
        return response

    snapshot = RatingSnapshot.model_validate(last.snapshot)
    progress = log.progress
    promoted_at = dict(snapshot.promoted)
    if promoted_at:
        for row in db.scalars(
            select(UserTermProgress).where(
                UserTermProgress.user_id == user_id,
                UserTermProgress.progress_id.in_(promoted_at),
            )
        ):
            row.learning_stage = 1
            row.updated_at = promoted_at[row.progress_id]
    snapshot.progress.restore(progress)

    if snapshot.unlock_keys:
        db.execute(
            delete(UserUnlock).where(
                UserUnlock.user_id == user_id,
                UserUnlock.unlock_key.in_(snapshot.unlock_keys),
            )
        )
    _set_learning_due_override(request, progress.progress_id, snapshot.due_override)
    snapshot.promoted = _apply_rating(db, progress, log, payload.rating)
    last.revision += 1
    return _finish_rating(request, db, progress, last, snapshot, now)


@router.get("/glossary", response_model=list[GlossarySummaryOut])
def list_glossary(db: Session = Depends(get_db)) -> list[GlossarySummaryOut]:
    items = db.scalars(_glossary_query().order_by(Glossary.term_id)).all()
    return [_summary(item) for item in items]


@router.get("/glossary/{term_id}", response_model=GlossaryDetailOut)
def get_glossary(term_id: int, db: Session = Depends(get_db)) -> GlossaryDetailOut:
    item = db.scalar(_glossary_query().where(Glossary.term_id == term_id))
    if not item:
        raise HTTPException(status_code=404, detail="용어를 찾을 수 없습니다.")
    return _detail(item)


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)) -> Sequence[Category]:
    return db.scalars(select(Category).order_by(Category.category_id)).all()


@router.get("/tags", response_model=list[TagOut])
def list_tags(db: Session = Depends(get_db)) -> Sequence[Tag]:
    return db.scalars(select(Tag).order_by(Tag.tag_id)).all()


@router.get("/relation-types")
def list_relation_types(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    items = db.scalars(
        select(RelationType).order_by(RelationType.relation_type_id)
    ).all()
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
def get_glossary_links(term_id: int, db: Session = Depends(get_db)) -> list[RelationOut]:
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
