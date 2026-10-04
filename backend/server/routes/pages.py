from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.core.learning_day import MAX_DAILY_EXPOSURES, learning_day_bounds
from server.db.database import SessionLocal
from server.models import Glossary, ReviewLog, UserTermProgress

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter()


def initialize_learning_session(request: Request, db: Session, user_id: int) -> None:
    term_ids = list(db.scalars(select(Glossary.term_id).order_by(Glossary.term_id)).all())

    progress_rows = db.scalars(
        select(UserTermProgress).where(
            UserTermProgress.user_id == user_id,
            UserTermProgress.term_id.in_(term_ids) if term_ids else False,
        )
    ).all()
    progress_by_term = {row.term_id: row for row in progress_rows}

    day_start, day_end = learning_day_bounds()
    progress_ids = [row.progress_id for row in progress_rows]
    review_counts: dict[int, int] = {}
    if progress_ids:
        count_rows = db.execute(
            select(ReviewLog.progress_id, func.count(ReviewLog.review_id))
            .where(
                ReviewLog.progress_id.in_(progress_ids),
                ReviewLog.reviewed_at >= day_start,
                ReviewLog.reviewed_at < day_end,
            )
            .group_by(ReviewLog.progress_id)
        ).all()
        review_counts = {int(progress_id): int(count) for progress_id, count in count_rows}

    # Stage-1 progress rows are unfinished cards. Put them before never-seen cards.
    # A card with five ratings today is excluded until the next learning day.
    unfinished: list[int] = []
    new_terms: list[int] = []
    limited_terms: list[int] = []

    for term_id in term_ids:
        progress = progress_by_term.get(term_id)
        if progress is None:
            new_terms.append(term_id)
            continue

        if progress.learning_stage != 1:
            continue

        if review_counts.get(progress.progress_id, 0) >= MAX_DAILY_EXPOSURES:
            limited_terms.append(term_id)
            continue

        unfinished.append(term_id)

    queue = unfinished + new_terms

    request.session["learning_queue"] = queue
    request.session["retry_queue"] = []
    request.session["lap_number"] = 1
    request.session["lap_size"] = len(queue)
    request.session["lap_index"] = 0
    request.session["session_target_count"] = len(queue)
    request.session["completed_count"] = 0
    request.session["again_count"] = 0
    request.session["daily_limited_terms"] = limited_terms


def home_learning_summary(db: Session, user_id: int) -> dict[str, int | bool]:
    term_ids = list(db.scalars(select(Glossary.term_id).order_by(Glossary.term_id)).all())
    total_count = len(term_ids)

    if not term_ids:
        return {
            "total_count": 0,
            "remaining_count": 0,
            "today_learned_count": 0,
            "complete": True,
        }

    progress_rows = db.scalars(
        select(UserTermProgress).where(
            UserTermProgress.user_id == user_id,
            UserTermProgress.term_id.in_(term_ids),
        )
    ).all()
    progress_by_term = {row.term_id: row for row in progress_rows}

    day_start, day_end = learning_day_bounds()
    progress_ids = [row.progress_id for row in progress_rows]
    review_counts: dict[int, int] = {}
    if progress_ids:
        count_rows = db.execute(
            select(ReviewLog.progress_id, func.count(ReviewLog.review_id))
            .where(
                ReviewLog.progress_id.in_(progress_ids),
                ReviewLog.reviewed_at >= day_start,
                ReviewLog.reviewed_at < day_end,
            )
            .group_by(ReviewLog.progress_id)
        ).all()
        review_counts = {int(progress_id): int(count) for progress_id, count in count_rows}

    today_learned_count = sum(1 for count in review_counts.values() if count > 0)

    remaining_count = 0
    for term_id in term_ids:
        progress = progress_by_term.get(term_id)
        if progress is None:
            remaining_count += 1
            continue

        # v4.5 still uses the current stage-1 test queue.
        # FSRS/due_at-based review counts are connected in the next implementation step.
        if (
            progress.learning_stage == 1
            and review_counts.get(progress.progress_id, 0) < MAX_DAILY_EXPOSURES
        ):
            remaining_count += 1

    return {
        "total_count": total_count,
        "remaining_count": remaining_count,
        "today_learned_count": today_learned_count,
        "complete": remaining_count == 0,
    }


def _require_page_user(request: Request) -> tuple[int, str] | None:
    user_id = request.session.get("user_id")
    username = request.session.get("username")
    if not user_id or not username:
        return None
    return int(user_id), str(username)


@router.get("/", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse(url="/home", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={},
    )


@router.get("/home", response_class=HTMLResponse)
def home_page(request: Request):
    user = _require_page_user(request)
    if not user:
        return RedirectResponse(url="/", status_code=303)

    user_id, username = user
    with SessionLocal() as db:
        summary = home_learning_summary(db, user_id)

    queue = list(request.session.get("learning_queue", []))
    retry_queue = list(request.session.get("retry_queue", []))
    has_session_progress = bool(
        queue
        and (
            int(request.session.get("lap_index", 0)) > 0
            or bool(retry_queue)
            or int(request.session.get("lap_number", 1)) > 1
        )
    )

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
def learning_page(request: Request):
    user = _require_page_user(request)
    if not user:
        return RedirectResponse(url="/", status_code=303)

    user_id, username = user

    if "learning_queue" not in request.session:
        with SessionLocal() as db:
            initialize_learning_session(request, db, user_id)

    return templates.TemplateResponse(
        request=request,
        name="learning.html",
        context={"username": username},
    )


@router.get("/stats", response_class=HTMLResponse)
def stats_page(request: Request):
    user = _require_page_user(request)
    if not user:
        return RedirectResponse(url="/", status_code=303)

    _, username = user
    return templates.TemplateResponse(
        request=request,
        name="placeholder.html",
        context={
            "username": username,
            "page_title": "통계",
            "page_description": "누적 학습량과 단계별 현황은 다음 구현 단계에서 연결합니다.",
            "active_nav": "stats",
        },
    )


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):
    user = _require_page_user(request)
    if not user:
        return RedirectResponse(url="/", status_code=303)

    _, username = user
    return templates.TemplateResponse(
        request=request,
        name="placeholder.html",
        context={
            "username": username,
            "page_title": "설정",
            "page_description": "하루 신규 학습량과 화면 설정은 이후 구현에서 연결합니다.",
            "active_nav": "settings",
        },
    )
