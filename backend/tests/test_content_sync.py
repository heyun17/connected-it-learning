from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.content_sync import (
    SourceTerm,
    apply_master_sync,
    build_sync_report,
    read_master_data,
)
from server.models import (
    Category,
    Glossary,
    ReviewLog,
    User,
    UserTermProgress,
)


def _source_term(
    *,
    term_id: int,
    term: str,
    learning_order: int,
    category: str = "개념",
    priority_level: int = 1,
) -> SourceTerm:
    return SourceTerm(
        term_id=term_id,
        term=term,
        category=category,
        full_name=None,
        dictionary_meaning=f"{term} dictionary",
        it_definition=f"{term} definition",
        core_content=f"{term} core",
        common_usage=("usage",),
        usage_example=("example",),
        domain_tags=("Software Development",),
        detail_tags=("테스트",),
        priority_level=priority_level,
        learning_order=learning_order,
    )


def test_xlsx_master_reader_uses_fixed_term_id_and_row_order(tmp_path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append([
        "term_id",
        "용어",
        "분류",
        "상세 분류",
        "사전적 의미",
        "용어 읽기 보정",
        "풀네임",
        "풀네임 읽기 보정",
        "IT에서의 정의",
        "핵심 내용",
        "자주 사용하는 곳",
        "사용 예시",
        "도메인태그",
        "세부 태그",
        "우선 순위",
    ])
    sheet.append([
        101,
        "Docker",
        "플랫폼",
        "컨테이너",
        "사전 의미",
        "도커",
        None,
        None,
        "IT 정의",
        "핵심",
        "개발 환경|배포",
        "docker run",
        "Cloud Native|Software Development",
        "Container",
        1,
    ])
    sheet.append([
        205,
        "Kubernetes",
        "플랫폼",
        "오케스트레이션",
        "사전 의미",
        "쿠버네티스",
        None,
        None,
        "IT 정의",
        "핵심",
        "운영",
        "kubectl get pods",
        "Cloud Native",
        "Orchestration",
        2,
    ])

    path = tmp_path / "master.xlsx"
    workbook.save(path)

    glossary_items, ignored = read_master_data(path)

    assert [item.term_id for item in glossary_items] == [101, 205]
    assert [item.learning_order for item in glossary_items] == [1, 2]
    assert glossary_items[0].domain_tags == ("Cloud Native", "Software Development")
    assert set(ignored) == {"상세 분류", "용어 읽기 보정", "풀네임 읽기 보정"}


def test_sync_preserves_progress_review_log_and_fsrs_state(db: Session) -> None:
    category = Category(name="기존 분류")
    db.add(category)
    db.flush()

    glossary = Glossary(
        term_id=101,
        term="Docker",
        category=category,
        dictionary_meaning="old",
        it_definition="old",
        core_content="old",
        common_usage=[],
        usage_example=[],
        priority_level=1,
        learning_order=1,
    )
    legacy = Glossary(
        term_id=999,
        term="Legacy",
        category=category,
        priority_level=2,
        learning_order=99,
    )
    db.add_all([glossary, legacy])

    user = User(username="sync-user", learning_scope=2, daily_new_limit=20)
    db.add(user)
    db.flush()

    progress = UserTermProgress(
        user_id=user.user_id,
        term_id=101,
        learning_stage=2,
        fsrs_state="Review",
        fsrs_step=None,
        fsrs_stability=12.5,
        fsrs_difficulty=4.2,
        due_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
    )
    db.add(progress)
    db.flush()

    log = ReviewLog(
        progress_id=progress.progress_id,
        learning_stage=2,
        rating=3,
        reviewed_at=datetime(2026, 10, 25, tzinfo=timezone.utc),
    )
    db.add(log)
    db.commit()

    original_progress_id = progress.progress_id
    original_review_id = log.review_id

    source = [
        _source_term(term_id=101, term="Docker Engine", learning_order=1),
        _source_term(term_id=202, term="Kubernetes", learning_order=2, priority_level=2),
    ]

    dry_run = build_sync_report(db, source)
    assert [item.term_id for item in dry_run.updated] == [101]
    assert [item.term_id for item in dry_run.new] == [202]
    assert [item.term_id for item in dry_run.missing] == [999]
    assert db.get(Glossary, 101).term == "Docker"

    applied = apply_master_sync(db, source)
    assert [item.term_id for item in applied.updated] == [101]
    assert [item.term_id for item in applied.new] == [202]
    assert [item.term_id for item in applied.missing] == [999]

    updated = db.get(Glossary, 101)
    assert updated is not None
    assert updated.term == "Docker Engine"
    assert updated.category.name == "개념"

    preserved_progress = db.scalar(
        select(UserTermProgress).where(
            UserTermProgress.user_id == user.user_id,
            UserTermProgress.term_id == 101,
        )
    )
    assert preserved_progress is not None
    assert preserved_progress.progress_id == original_progress_id
    assert preserved_progress.learning_stage == 2
    assert preserved_progress.fsrs_state == "Review"
    assert preserved_progress.fsrs_stability == 12.5
    assert preserved_progress.fsrs_difficulty == 4.2

    preserved_log = db.get(ReviewLog, original_review_id)
    assert preserved_log is not None
    assert preserved_log.progress_id == original_progress_id
    assert preserved_log.rating == 3

    assert db.get(Glossary, 202) is not None
    assert db.get(Glossary, 999) is not None


def test_sync_rejects_reusing_a_term_name_with_a_different_id(db: Session) -> None:
    category = Category(name="개념")
    db.add(category)
    db.add(
        Glossary(
            term_id=10,
            term="Docker",
            category=category,
            priority_level=1,
            learning_order=10,
        )
    )
    db.commit()

    source = [_source_term(term_id=20, term="Docker", learning_order=1)]

    try:
        build_sync_report(db, source)
    except ValueError as exc:
        assert "Stable ID conflict" in str(exc)
    else:
        raise AssertionError("Expected stable ID conflict")


def test_missing_term_is_never_deleted(db: Session) -> None:
    category = Category(name="개념")
    db.add(category)
    db.add(
        Glossary(
            term_id=77,
            term="Retained",
            category=category,
            priority_level=2,
            learning_order=77,
        )
    )
    db.commit()

    report = apply_master_sync(db, [])
    assert [item.term_id for item in report.missing] == [77]
    assert db.get(Glossary, 77) is not None



def test_case_distinct_term_names_are_allowed(db: Session) -> None:
    source = [
        _source_term(term_id=1, term="IP", learning_order=1),
        _source_term(term_id=2, term="ip", learning_order=2),
        _source_term(term_id=3, term="PATCH", learning_order=3),
        _source_term(term_id=4, term="Patch", learning_order=4),
        _source_term(term_id=5, term="lambda", learning_order=5),
        _source_term(term_id=6, term="Lambda", learning_order=6),
        _source_term(term_id=7, term="React", learning_order=7),
        _source_term(term_id=8, term="ReAct", learning_order=8),
    ]

    report = build_sync_report(db, source)

    assert [item.term for item in report.new] == [
        "IP",
        "ip",
        "PATCH",
        "Patch",
        "lambda",
        "Lambda",
        "React",
        "ReAct",
    ]


def test_exact_duplicate_term_name_is_still_rejected(db: Session) -> None:
    source = [
        _source_term(term_id=1, term="Docker", learning_order=1),
        _source_term(term_id=2, term="Docker", learning_order=2),
    ]

    try:
        build_sync_report(db, source)
    except ValueError as exc:
        assert "Duplicate term name in source" in str(exc)
    else:
        raise AssertionError("Expected duplicate term name error")
