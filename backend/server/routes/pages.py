from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select, true
from sqlalchemy.orm import Session

from server.core.fsrs_scheduler import as_utc
from server.core.learning_day import (
    LEARN_AHEAD_LIMIT,
    LEARNING_TIMEZONE,
    MAX_DAILY_EXPOSURES,
    learning_day_bounds,
)
from server.core.new_learning import (
    build_new_queue,
    eligible_unseen_count,
    first_seen_today_term_ids,
    scope_counts,
)
from server.db.database import SessionLocal
from server.models import Glossary, ReviewLog, User, UserTermProgress

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter()

SCOPE_LABELS = {
    1: "필수",
    2: "전체",
}


def invalidate_learning_session(request: Request) -> None:
    for key in (
        "new_queue",
        "new_total",
        "current_review_progress_id",
        "editable_review_id",
    ):
        request.session.pop(key, None)


def initialize_learning_session(request: Request, db: Session, user_id: int) -> None:
    """Build today's never-seen queue from user settings and strong relations."""
    user = db.get(User, user_id)
    if not user or user.learning_scope not in (1, 2):
        request.session["new_queue"] = []
        request.session["new_total"] = 0
        request.session.pop("current_review_progress_id", None)
        return

    new_terms, _, new_total = build_new_queue(db, user)
    request.session["new_queue"] = new_terms
    request.session["new_total"] = new_total
    request.session.pop("current_review_progress_id", None)
    for key in (
        "learning_queue",
        "retry_queue",
        "lap_number",
        "lap_size",
        "lap_index",
        "session_target_count",
        "completed_count",
        "again_count",
        "daily_limited_terms",
        "review_queue",
    ):
        request.session.pop(key, None)


def home_learning_summary(db: Session, user_id: int) -> dict[str, object]:
    user = db.get(User, user_id)
    if not user or user.learning_scope not in (1, 2):
        return {
            "total_count": 0,
            "remaining_count": 0,
            "today_learned_count": 0,
            "today_new_count": 0,
            "daily_new_limit": 20,
            "scope_label": "",
            "complete": True,
        }

    counts = scope_counts(db)
    total_count = counts[user.learning_scope]
    unseen_count = eligible_unseen_count(db, user)
    today_new_count = len(first_seen_today_term_ids(db, user_id))
    new_remaining = min(
        unseen_count,
        max(0, user.daily_new_limit - today_new_count),
    )

    now = datetime.now(timezone.utc)
    day_start, day_end = learning_day_bounds(now)
    limited_rows = db.execute(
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
    limited_progress_ids = {int(progress_id) for (progress_id,) in limited_rows}
    eligibility = [UserTermProgress.user_id == user_id]
    if limited_progress_ids:
        eligibility.append(UserTermProgress.progress_id.not_in(limited_progress_ids))

    due_count = int(
        db.scalar(
            select(func.count(UserTermProgress.progress_id)).where(
                *eligibility,
                or_(
                    UserTermProgress.due_at.is_(None),
                    UserTermProgress.due_at <= now,
                ),
            )
        )
        or 0
    )

    learn_ahead_count = 0
    if new_remaining == 0 and due_count == 0:
        learn_ahead_count = int(
            db.scalar(
                select(func.count(UserTermProgress.progress_id)).where(
                    *eligibility,
                    UserTermProgress.due_at.is_not(None),
                    UserTermProgress.due_at > now,
                    UserTermProgress.due_at <= now + LEARN_AHEAD_LIMIT,
                    UserTermProgress.fsrs_step.is_not(None),
                )
            )
            or 0
        )

    if new_remaining > 0:
        remaining_count = new_remaining
    elif due_count > 0:
        remaining_count = due_count
    else:
        remaining_count = learn_ahead_count

    today_learned_count = int(
        db.scalar(
            select(func.count(func.distinct(ReviewLog.progress_id)))
            .join(
                UserTermProgress,
                ReviewLog.progress_id == UserTermProgress.progress_id,
            )
            .where(
                UserTermProgress.user_id == user_id,
                ReviewLog.reviewed_at >= day_start,
                ReviewLog.reviewed_at < day_end,
            )
        )
        or 0
    )

    return {
        "total_count": total_count,
        "remaining_count": remaining_count,
        "today_learned_count": today_learned_count,
        "today_new_count": today_new_count,
        "daily_new_limit": user.daily_new_limit,
        "scope_label": SCOPE_LABELS[user.learning_scope],
        "complete": remaining_count == 0,
    }


def _require_page_user(request: Request) -> tuple[int, str] | None:
    user_id = request.session.get("user_id")
    username = request.session.get("username")
    if not user_id or not username:
        return None
    return int(user_id), str(username)


def _user_scope_ready(user_id: int) -> bool:
    with SessionLocal() as db:
        user = db.get(User, user_id)
        return bool(user and user.learning_scope in (1, 2))


@router.get("/", response_class=HTMLResponse)
def login_page(request: Request) -> Response:
    if request.session.get("user_id"):
        return RedirectResponse(url="/home", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={},
    )


@router.get("/scope", response_class=HTMLResponse)
def scope_page(request: Request) -> Response:
    current = _require_page_user(request)
    if not current:
        return RedirectResponse(url="/", status_code=303)

    user_id, username = current
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if not user:
            request.session.clear()
            return RedirectResponse(url="/", status_code=303)
        if user.learning_scope in (1, 2):
            return RedirectResponse(url="/home", status_code=303)
        counts = scope_counts(db)

    return templates.TemplateResponse(
        request=request,
        name="scope.html",
        context={"username": username, "scope_counts": counts},
    )


@router.get("/home", response_class=HTMLResponse)
def home_page(request: Request) -> Response:
    current = _require_page_user(request)
    if not current:
        return RedirectResponse(url="/", status_code=303)

    user_id, username = current
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if not user:
            request.session.clear()
            return RedirectResponse(url="/", status_code=303)
        if user.learning_scope not in (1, 2):
            return RedirectResponse(url="/scope", status_code=303)
        summary = home_learning_summary(db, user_id)

    has_session_progress = bool(request.session.get("learning_started")) and not summary["complete"]

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "username": username,
            "summary": summary,
            "study_button_label": "이어하기" if has_session_progress else "학습 시작",
        },
    )


@router.get("/learn", response_class=HTMLResponse)
def learning_page(request: Request) -> Response:
    current = _require_page_user(request)
    if not current:
        return RedirectResponse(url="/", status_code=303)

    user_id, username = current
    if not _user_scope_ready(user_id):
        return RedirectResponse(url="/scope", status_code=303)

    if "new_queue" not in request.session:
        with SessionLocal() as db:
            initialize_learning_session(request, db, user_id)

    # "이어하기"는 실제로 학습 화면에 들어온 뒤에만 사용한다.
    # 범위 선택/설정 저장 과정에서 큐를 준비한 것만으로는 학습 시작으로 보지 않는다.
    request.session["learning_started"] = True

    return templates.TemplateResponse(
        request=request,
        name="learning.html",
        context={"username": username},
    )


@router.get("/stats", response_class=HTMLResponse)
def stats_page(request: Request) -> Response:
    current = _require_page_user(request)
    if not current:
        return RedirectResponse(url="/", status_code=303)

    user_id, username = current
    if not _user_scope_ready(user_id):
        return RedirectResponse(url="/scope", status_code=303)

    reviews = (
        select(
            ReviewLog.review_id,
            ReviewLog.reviewed_at,
            ReviewLog.rating,
            ReviewLog.learning_stage,
            UserTermProgress.term_id,
            Glossary.term,
        )
        .join(UserTermProgress, ReviewLog.progress_id == UserTermProgress.progress_id)
        .join(Glossary, Glossary.term_id == UserTermProgress.term_id)
        .where(UserTermProgress.user_id == user_id)
        .cte("user_reviews")
    )
    counts = select(
        func.count(func.distinct(reviews.c.term_id)).label("learned"),
        func.count().label("total"),
        func.count().filter(reviews.c.rating == 1).label("again"),
        func.count().filter(reviews.c.rating == 3).label("good"),
        func.count().filter(reviews.c.rating == 4).label("easy"),
    ).subquery()
    recent = (
        select(reviews).order_by(reviews.c.reviewed_at.desc(), reviews.c.review_id.desc()).limit(30)
    ).subquery()
    with SessionLocal() as db:
        rows = db.execute(
            select(counts, recent)
            .select_from(counts.outerjoin(recent, true()))
            .order_by(recent.c.reviewed_at.desc(), recent.c.review_id.desc())
        ).mappings().all()

    history = [
        {
            "date": as_utc(row["reviewed_at"]).astimezone(LEARNING_TIMEZONE).strftime("%Y-%m-%d %H:%M"),
            "term": row["term"],
            "stage": row["learning_stage"],
            "rating": {1: "다시", 3: "보통", 4: "쉬움"}[row["rating"]],
        }
        for row in rows
        if row["review_id"] is not None
    ]
    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={"username": username, "counts": rows[0], "history": history},
    )


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request) -> Response:
    current = _require_page_user(request)
    if not current:
        return RedirectResponse(url="/", status_code=303)

    user_id, username = current
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if not user:
            request.session.clear()
            return RedirectResponse(url="/", status_code=303)
        if user.learning_scope not in (1, 2):
            return RedirectResponse(url="/scope", status_code=303)
        counts = scope_counts(db)
        learning_scope = user.learning_scope
        daily_new_limit = user.daily_new_limit

    return templates.TemplateResponse(
        request=request,
        name="settings.html",
        context={
            "username": username,
            "scope_counts": counts,
            "learning_scope": learning_scope,
            "daily_new_limit": daily_new_limit,
        },
    )
