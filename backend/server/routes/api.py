from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from server.core.learning_day import MAX_DAILY_EXPOSURES, learning_day_bounds
from server.db.database import get_db
from server.models import (
    Category,
    Glossary,
    GlossaryLink,
    RelationType,
    ReviewLog,
    Tag,
    User,
    UserTermProgress,
)
from server.routes.pages import initialize_learning_session
from server.schemas.learning import (
    CategoryOut,
    GlossaryDetailOut,
    GlossarySummaryOut,
    LearningCardOut,
    RatingIn,
    RelationOut,
    SessionUserOut,
    TagOut,
    UsernameIn,
)

router = APIRouter(prefix="/api")


def _glossary_query():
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
    )


def _detail(item: Glossary) -> GlossaryDetailOut:
    return GlossaryDetailOut(
        **_summary(item).model_dump(),
        pronunciation_audio=item.pronunciation_audio,
        full_name=item.full_name,
        full_name_pronunciation_audio=item.full_name_pronunciation_audio,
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
    if "learning_queue" not in request.session:
        initialize_learning_session(request, db, user_id)


def _daily_review_count(db: Session, progress_id: int, now: datetime | None = None) -> int:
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
            .where(
                *base_conditions,
                ReviewLog.rating.in_((3, 4)),
            )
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


def _mark_daily_limited(request: Request, term_id: int) -> None:
    limited_terms = {int(value) for value in request.session.get("daily_limited_terms", [])}
    limited_terms.add(int(term_id))
    request.session["daily_limited_terms"] = sorted(limited_terms)


def _advance_to_retry_lap_if_needed(request: Request) -> None:
    queue = list(request.session.get("learning_queue", []))
    retry_queue = list(request.session.get("retry_queue", []))

    if queue or not retry_queue:
        return

    request.session["learning_queue"] = retry_queue
    request.session["retry_queue"] = []
    request.session["lap_number"] = int(request.session.get("lap_number", 1)) + 1
    request.session["lap_size"] = len(retry_queue)
    request.session["lap_index"] = 0


def _learning_card_response(
    request: Request,
    db: Session,
    *,
    message: str | None = None,
) -> LearningCardOut:
    _advance_to_retry_lap_if_needed(request)

    queue = list(request.session.get("learning_queue", []))
    user_id = _require_user_id(request)
    completed_count, again_count = _daily_learning_summary(db, user_id)
    deferred_count = len(request.session.get("daily_limited_terms", []))
    target_count = int(request.session.get("session_target_count", 0))
    lap_number = int(request.session.get("lap_number", 1))
    lap_size = int(request.session.get("lap_size", len(queue)))
    lap_index = int(request.session.get("lap_index", 0))

    if not queue:
        if target_count == 0:
            done_message = "현재 테스트 용어의 1단계 학습이 모두 완료되어 있습니다."
        else:
            done_message = "오늘의 학습을 완료했습니다."

        return LearningCardOut(
            complete=True,
            completed_count=completed_count,
            again_count=again_count,
            deferred_count=deferred_count,
            session_target_count=target_count,
            lap_number=lap_number,
            lap_position=lap_index,
            lap_size=lap_size,
            message=message or done_message,
        )

    term_id = int(queue[0])
    item = db.scalar(_glossary_query().where(Glossary.term_id == term_id))
    if not item:
        raise HTTPException(status_code=404, detail="현재 학습 용어를 찾을 수 없습니다.")

    progress = db.scalar(
        select(UserTermProgress).where(
            UserTermProgress.user_id == user_id,
            UserTermProgress.term_id == term_id,
        )
    )
    learning_stage = progress.learning_stage if progress else 1

    return LearningCardOut(
        complete=False,
        term=_detail(item),
        learning_stage=learning_stage,
        lap_number=lap_number,
        lap_position=lap_index + 1,
        lap_size=lap_size,
        completed_count=completed_count,
        again_count=again_count,
        deferred_count=deferred_count,
        session_target_count=target_count,
        message=message,
    )


@router.post("/session/login", response_model=SessionUserOut)
def login(
    payload: UsernameIn,
    request: Request,
    db: Session = Depends(get_db),
):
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
def logout(request: Request):
    # Every rating is committed immediately.
    # An answer that was only revealed but not rated has no DB record.
    request.session.clear()
    return {"ok": True}


@router.get("/session", response_model=SessionUserOut)
def current_session(request: Request, db: Session = Depends(get_db)):
    user_id = _require_user_id(request)
    user = db.get(User, user_id)
    if not user:
        request.session.clear()
        raise HTTPException(status_code=401, detail="사용자 정보를 찾을 수 없습니다.")
    return SessionUserOut(user_id=user.user_id, username=user.username)


@router.get("/learning/current", response_model=LearningCardOut)
def current_learning_card(
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = _require_user_id(request)
    _ensure_learning_session(request, db, user_id)
    return _learning_card_response(request, db)


@router.post("/learning/rate", response_model=LearningCardOut)
def rate_learning_card(
    payload: RatingIn,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = _require_user_id(request)
    _ensure_learning_session(request, db, user_id)

    if payload.rating not in (1, 3, 4):
        raise HTTPException(status_code=400, detail="평가는 다시(1), 보통(3), 쉬움(4)만 사용할 수 있습니다.")

    queue = list(request.session.get("learning_queue", []))
    if not queue:
        _advance_to_retry_lap_if_needed(request)
        queue = list(request.session.get("learning_queue", []))

    if not queue:
        return _learning_card_response(request, db)

    term_id = int(queue.pop(0))
    progress = db.scalar(
        select(UserTermProgress).where(
            UserTermProgress.user_id == user_id,
            UserTermProgress.term_id == term_id,
        )
    )

    if not progress:
        progress = UserTermProgress(
            user_id=user_id,
            term_id=term_id,
            learning_stage=1,
        )
        db.add(progress)
        db.flush()

    evaluated_stage = progress.learning_stage
    now = datetime.now(timezone.utc)
    reviews_before = _daily_review_count(db, progress.progress_id, now)

    # Server-side guard for stale/multiple browser sessions.
    # Never record or schedule an exposure beyond the daily limit.
    if reviews_before >= MAX_DAILY_EXPOSURES:
        _mark_daily_limited(request, term_id)
        request.session["learning_queue"] = queue
        request.session["lap_index"] = int(request.session.get("lap_index", 0)) + 1
        return _learning_card_response(request, db)

    current_exposure = reviews_before + 1

    if payload.rating == 1:
        request.session["again_count"] = int(request.session.get("again_count", 0)) + 1

        if current_exposure < MAX_DAILY_EXPOSURES:
            retry_queue = list(request.session.get("retry_queue", []))
            retry_queue.append(term_id)
            request.session["retry_queue"] = retry_queue
        else:
            _mark_daily_limited(request, term_id)
    else:
        if progress.learning_stage < 3:
            progress.learning_stage += 1
        request.session["completed_count"] = int(
            request.session.get("completed_count", 0)
        ) + 1

    progress.last_reviewed_at = now
    progress.updated_at = now

    db.add(
        ReviewLog(
            progress=progress,
            rating=payload.rating,
            learning_stage=evaluated_stage,
            reviewed_at=now,
            next_due_at=None,
        )
    )
    db.commit()

    request.session["learning_queue"] = queue
    request.session["lap_index"] = int(request.session.get("lap_index", 0)) + 1

    return _learning_card_response(request, db)


@router.get("/glossary", response_model=list[GlossarySummaryOut])
def list_glossary(db: Session = Depends(get_db)):
    items = db.scalars(_glossary_query().order_by(Glossary.term_id)).all()
    return [_summary(item) for item in items]


@router.get("/glossary/{term_id}", response_model=GlossaryDetailOut)
def get_glossary(term_id: int, db: Session = Depends(get_db)):
    item = db.scalar(_glossary_query().where(Glossary.term_id == term_id))
    if not item:
        raise HTTPException(status_code=404, detail="용어를 찾을 수 없습니다.")
    return _detail(item)


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.category_id)).all()


@router.get("/tags", response_model=list[TagOut])
def list_tags(db: Session = Depends(get_db)):
    return db.scalars(select(Tag).order_by(Tag.tag_id)).all()


@router.get("/relation-types")
def list_relation_types(db: Session = Depends(get_db)):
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
def get_glossary_links(term_id: int, db: Session = Depends(get_db)):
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
