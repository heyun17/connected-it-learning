from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import Date, func, or_, select, type_coerce
from sqlalchemy.orm import Session

from server.core.christmas_event import EVENT_END, EVENT_START
from server.core.fsrs_scheduler import as_utc
from server.core.learning_day import LEARNING_TIMEZONE
from server.core.new_learning import scope_counts
from server.db.database import get_db
from server.models import (
    Glossary, GlossaryLink, ReviewLog, User, UserDisplaySettings, UserTermProgress, UserUnlock,
)
from server.routes.api import _available_font_keys, _require_user_id, get_display_settings
from server.routes.pages import home_learning_summary

router = APIRouter(prefix="/api/design-v4")
EVENT_TOTAL = 40
DECORATION_PREFIX = "christmas2026:ornament:"


class FontIn(BaseModel):
    font_key: str = Field(min_length=1, max_length=100, strict=True)


class OrnamentIn(BaseModel):
    slot: int = Field(ge=0, lt=EVENT_TOTAL, strict=True)
    design: int = Field(ge=0, lt=EVENT_TOTAL, strict=True)


def _seoul_day(value: datetime) -> date:
    return as_utc(value).astimezone(LEARNING_TIMEZONE).date()


def _event_info(activity, unlock_keys, today):
    ledger = {}
    earned = 0
    for day in sorted(set(activity) | {
        key.removeprefix("daily_complete:")
        for key in unlock_keys if key.startswith("daily_complete:")
    }):
        if not EVENT_START <= day <= min(EVENT_END, today):
            continue
        count = activity.get(day, {}).get("total", 0)
        ten = count >= 10 and earned < EVENT_TOTAL
        earned += int(ten)
        goal = f"daily_complete:{day}" in unlock_keys and earned < EVENT_TOTAL
        earned += int(goal)
        ledger[day] = {"count": count, "ten": ten, "goal": goal}
    decorations = []
    for key in sorted(unlock_keys):
        if key.startswith(DECORATION_PREFIX):
            slot, design = map(int, key.removeprefix(DECORATION_PREFIX).split(":"))
            decorations.append({"slot": slot, "design": design})
    return ledger, decorations, earned


def _activity(db, user_id):
    if db.get_bind().dialect.name == "sqlite":
        # SQLite tests store UTC timestamps and have no IANA timezone support.
        local_day = type_coerce(func.date(ReviewLog.reviewed_at, "+9 hours"), Date)
    else:
        local_day = func.timezone(LEARNING_TIMEZONE.key, ReviewLog.reviewed_at).cast(Date)
    review_days = (
        select(
            local_day.label("day"), ReviewLog.rating,
            UserTermProgress.term_id,
        )
        .join(UserTermProgress, ReviewLog.progress_id == UserTermProgress.progress_id)
        .where(UserTermProgress.user_id == user_id)
        .subquery()
    )
    first_days = (
        select(
            review_days.c.term_id, func.min(review_days.c.day).label("first_day")
        )
        .group_by(review_days.c.term_id).subquery()
    )
    activity = defaultdict(lambda: {"fresh": 0, "review": 0, "total": 0, "ratings": [0, 0, 0]})
    for day, rating, total in db.execute(
        select(review_days.c.day, review_days.c.rating, func.count())
        .group_by(review_days.c.day, review_days.c.rating)
    ):
        activity[day.isoformat()]["ratings"][{1: 0, 3: 1, 4: 2}[rating]] = total
    for day, total, fresh in db.execute(
        select(
            review_days.c.day,
            func.count(func.distinct(review_days.c.term_id)),
            func.count(func.distinct(review_days.c.term_id)).filter(
                first_days.c.first_day == review_days.c.day
            ),
        )
        .join(first_days, first_days.c.term_id == review_days.c.term_id)
        .group_by(review_days.c.day)
    ):
        activity[day.isoformat()].update(total=total, fresh=fresh, review=total - fresh)
    return activity


def _user(db, request, lock=False):
    user_id = _require_user_id(request)
    user = db.get(User, user_id, with_for_update=lock)
    if not user:
        raise HTTPException(401, "로그인해 주세요.")
    if user.learning_scope not in (1, 2):
        raise HTTPException(409, "학습 범위를 먼저 선택해 주세요.")
    return user


def _unlock_keys(db, user_id):
    return set(db.scalars(select(UserUnlock.unlock_key).where(UserUnlock.user_id == user_id)))


def _poster_relation(db, user_id, today):
    latest = db.scalars(
        select(UserTermProgress.term_id)
        .join(ReviewLog, ReviewLog.progress_id == UserTermProgress.progress_id)
        .where(UserTermProgress.user_id == user_id)
        .order_by(ReviewLog.reviewed_at.desc(), ReviewLog.review_id.desc())
        .limit(1)
    ).first()
    if not latest or not today:
        return ["학습 기록을 기다리고 있어요", "용어를 학습하면 관계를 표시합니다."]
    link = db.scalars(
        select(GlossaryLink)
        .where(or_(GlossaryLink.source_term_id == latest, GlossaryLink.target_term_id == latest))
        .order_by((GlossaryLink.strength == "강함").desc(), GlossaryLink.link_id)
        .limit(1)
    ).first()
    if link:
        return [f"{link.source_term.term} — {link.target_term.term}", link.description or link.relation_type.name]
    return [db.get(Glossary, latest).term, "등록된 연결 용어가 없습니다."]


@router.get("/dashboard")
def dashboard(request: Request, db: Session = Depends(get_db)):
    user = _user(db, request)
    now = datetime.now(timezone.utc)
    today = _seoul_day(now)
    today_key = today.isoformat()
    counts = scope_counts(db)
    activity = _activity(db, user.user_id)
    unlocks = _unlock_keys(db, user.user_id)
    ledger, decorations, _ = _event_info(activity, unlocks, today_key)
    stages = Counter()
    due = Counter()
    stability = [0, 0, 0, 0]
    difficulty = [0, 0, 0]
    overdue = 0
    for stage, due_at, stable, difficult in db.execute(
        select(
            UserTermProgress.learning_stage, UserTermProgress.due_at,
            UserTermProgress.fsrs_stability, UserTermProgress.fsrs_difficulty,
        ).where(
            UserTermProgress.user_id == user.user_id,
            UserTermProgress.last_reviewed_at.is_not(None),
        )
    ):
        stages[stage] += 1
        if due_at:
            due_day = _seoul_day(due_at)
            overdue += int(due_day < today)
            if today <= due_day <= today + timedelta(days=30):
                due[due_day.isoformat()] += 1
        if stable is not None:
            stability[sum(stable >= boundary for boundary in (1, 7, 30))] += 1
        if difficult is not None:
            difficulty[sum(difficult >= boundary for boundary in (4, 7))] += 1
    learned = sum(stages.values())
    started_today = activity.get(today_key, {}).get("total", 0)
    streak_day = today if started_today else today - timedelta(days=1)
    streak = 0
    while activity.get(streak_day.isoformat(), {}).get("total", 0):
        streak += 1
        streak_day -= timedelta(days=1)
    return {
        "date": today_key,
        "summary": home_learning_summary(db, user.user_id),
        "started": bool(request.session.get("learning_started")),
        "scope": user.learning_scope,
        "scopeCounts": counts,
        "display": get_display_settings(request, db),
        "activity": {key: value for key, value in activity.items()
                     if key >= (today - timedelta(days=89)).isoformat()},
        "stages": [stages[1], stages[2], stages[3], max(0, counts[2] - learned)],
        "learned": learned,
        "due": due,
        "overdue": overdue,
        "stability": stability,
        "difficulty": difficulty,
        "streak": streak,
        "relation": _poster_relation(db, user.user_id, started_today),
        "eventLedger": ledger,
        "decorations": decorations,
    }


@router.post("/ornaments")
def attach_ornament(payload: OrnamentIn, request: Request, db: Session = Depends(get_db)):
    user = _user(db, request, lock=True)
    today = datetime.now(LEARNING_TIMEZONE).date().isoformat()
    if not EVENT_START <= today <= EVENT_END:
        raise HTTPException(409, "이벤트 참여 기간이 아닙니다.")
    _, decorations, earned = _event_info(
        _activity(db, user.user_id), _unlock_keys(db, user.user_id), today
    )
    placed = {"slot": payload.slot, "design": payload.design}
    if placed in decorations:
        return decorations
    if len(decorations) >= earned or any(
        item["slot"] == payload.slot or item["design"] == payload.design for item in decorations
    ):
        raise HTTPException(409, "사용할 수 없는 자리 또는 오너먼트입니다.")
    db.add(UserUnlock(
        user_id=user.user_id,
        unlock_key=f"{DECORATION_PREFIX}{payload.slot:02}:{payload.design:02}",
    ))
    db.commit()
    return [*decorations, placed]

@router.put("/font")
def select_font(payload: FontIn, request: Request, db: Session = Depends(get_db)):
    user = _user(db, request, lock=True)
    if payload.font_key not in _available_font_keys(db, user.user_id):
        raise HTTPException(422, "아직 해금되지 않은 폰트입니다.")
    settings = db.get(UserDisplaySettings, user.user_id)
    if settings is None:
        settings = UserDisplaySettings(
            user_id=user.user_id, field_visibility={}, font_key=payload.font_key,
            font_scale_percent=100,
        )
        db.add(settings)
    else:
        settings.font_key = payload.font_key
    db.commit()
    return get_display_settings(request, db)
