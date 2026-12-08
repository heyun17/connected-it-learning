from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from openpyxl import load_workbook
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload, selectinload

from server.db.database import SessionLocal
from server.models import Category, Glossary, Tag


HEADER_ALIASES = {
    "term_id": "term_id",
    "용어": "term",
    "분류": "category",
    "풀네임": "full_name",
    "사전적 의미": "dictionary_meaning",
    "IT에서의 정의": "it_definition",
    "핵심 내용": "core_content",
    "자주 사용하는 곳": "common_usage",
    "사용 예시": "usage_example",
    "도메인태그": "domain_tags",
    "도메인 태그": "domain_tags",
    "세부 태그": "detail_tags",
    "우선 순위": "priority_level",
    "우선순위": "priority_level",
}

KNOWN_SOURCE_ONLY_HEADERS = {
    "상세분류",
    "상세 분류",
    "용어 읽기 보정",
    "풀네임 읽기 보정",
}

REQUIRED_FIELDS = {
    "term_id",
    "term",
    "category",
    "priority_level",
}

SYNC_FIELDS = (
    "term",
    "category",
    "full_name",
    "dictionary_meaning",
    "it_definition",
    "core_content",
    "common_usage",
    "usage_example",
    "domain_tags",
    "detail_tags",
    "priority_level",
    "learning_order",
)

MULTI_VALUE_SPLIT = re.compile(r"(?:\r\n|\r|\n|\||;)+")


@dataclass(frozen=True)
class SourceTerm:
    term_id: int
    term: str
    category: str
    full_name: str | None
    dictionary_meaning: str | None
    it_definition: str | None
    core_content: str | None
    common_usage: tuple[str, ...]
    usage_example: tuple[str, ...]
    domain_tags: tuple[str, ...]
    detail_tags: tuple[str, ...]
    priority_level: int
    learning_order: int


@dataclass(frozen=True)
class SyncItem:
    term_id: int
    term: str
    changed_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class SyncReport:
    new: tuple[SyncItem, ...]
    updated: tuple[SyncItem, ...]
    unchanged: tuple[SyncItem, ...]
    missing: tuple[SyncItem, ...]
    ignored_source_columns: tuple[str, ...]

    @property
    def total_source(self) -> int:
        return len(self.new) + len(self.updated) + len(self.unchanged)


def _normalize_header(value: Any) -> str:
    return str(value or "").strip()


def _required_text(value: Any, field_name: str, row_number: int) -> str:
    result = str(value or "").strip()
    if not result:
        raise ValueError(f"Row {row_number}: {field_name} is required.")
    return result


def _optional_text(value: Any) -> str | None:
    result = str(value or "").strip()
    return result or None


def _positive_int(value: Any, field_name: str, row_number: int) -> int:
    if isinstance(value, bool):
        raise ValueError(f"Row {row_number}: {field_name} must be a positive integer.")

    if isinstance(value, int):
        result = value
    elif isinstance(value, float) and value.is_integer():
        result = int(value)
    else:
        raw = str(value or "").strip()
        try:
            result = int(raw)
        except ValueError as exc:
            raise ValueError(
                f"Row {row_number}: {field_name} must be a positive integer."
            ) from exc

    if result <= 0:
        raise ValueError(f"Row {row_number}: {field_name} must be a positive integer.")
    return result


def _split_multi_value(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()

    raw = str(value).strip()
    if not raw:
        return ()

    values = [part.strip() for part in MULTI_VALUE_SPLIT.split(raw)]
    return tuple(dict.fromkeys(part for part in values if part))


def _canonical_headers(headers: Iterable[Any]) -> tuple[dict[int, str], tuple[str, ...]]:
    mapping: dict[int, str] = {}
    ignored: list[str] = []
    seen_fields: set[str] = set()

    for index, raw_header in enumerate(headers):
        header = _normalize_header(raw_header)
        if not header:
            continue

        canonical = HEADER_ALIASES.get(header)
        if canonical:
            if canonical in seen_fields:
                raise ValueError(f"Duplicate source column for {canonical}: {header}")
            mapping[index] = canonical
            seen_fields.add(canonical)
            continue

        if header in KNOWN_SOURCE_ONLY_HEADERS:
            ignored.append(header)
            continue

        raise ValueError(
            f"Unsupported source column: {header}. "
            "Add an explicit mapping before syncing this field."
        )

    missing = REQUIRED_FIELDS - seen_fields
    if missing:
        raise ValueError(f"Missing required source columns: {sorted(missing)}")

    return mapping, tuple(ignored)


def _source_term_from_values(
    values: dict[str, Any],
    *,
    row_number: int,
    learning_order: int,
) -> SourceTerm:
    term_id = _positive_int(values.get("term_id"), "term_id", row_number)
    priority_level = _positive_int(
        values.get("priority_level"), "priority_level", row_number
    )
    if priority_level not in (1, 2):
        raise ValueError(
            f"Row {row_number}: priority_level must be 1 or 2, got {priority_level}."
        )

    return SourceTerm(
        term_id=term_id,
        term=_required_text(values.get("term"), "term", row_number),
        category=_required_text(values.get("category"), "category", row_number),
        full_name=_optional_text(values.get("full_name")),
        dictionary_meaning=_optional_text(values.get("dictionary_meaning")),
        it_definition=_optional_text(values.get("it_definition")),
        core_content=_optional_text(values.get("core_content")),
        common_usage=_split_multi_value(values.get("common_usage")),
        usage_example=_split_multi_value(values.get("usage_example")),
        domain_tags=_split_multi_value(values.get("domain_tags")),
        detail_tags=_split_multi_value(values.get("detail_tags")),
        priority_level=priority_level,
        learning_order=learning_order,
    )


def _validate_source_glossary(glossary_items: list[SourceTerm]) -> None:
    term_ids: set[int] = set()
    term_names: set[str] = set()
    tag_kinds: dict[str, str] = {}

    for item in glossary_items:
        if item.term_id in term_ids:
            raise ValueError(f"Duplicate term_id in source: {item.term_id}")
        term_ids.add(item.term_id)

        if item.term in term_names:
            raise ValueError(f"Duplicate term name in source: {item.term}")
        term_names.add(item.term)

        for tag_name in item.domain_tags:
            previous = tag_kinds.setdefault(tag_name, "domain")
            if previous != "domain":
                raise ValueError(f"Tag kind conflict in source: {tag_name}")

        for tag_name in item.detail_tags:
            previous = tag_kinds.setdefault(tag_name, "detail")
            if previous != "detail":
                raise ValueError(f"Tag kind conflict in source: {tag_name}")


def _rows_from_xlsx(
    path: Path,
    sheet_name: str | None,
) -> tuple[list[SourceTerm], tuple[str, ...]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        worksheet = workbook[sheet_name] if sheet_name else workbook.active
        rows = worksheet.iter_rows(values_only=True)
        headers = next(rows, None)
        if headers is None:
            raise ValueError("The workbook is empty.")

        mapping, ignored = _canonical_headers(headers)
        glossary_items: list[SourceTerm] = []
        learning_order = 0

        for row_number, row in enumerate(rows, start=2):
            if not any(value not in (None, "") for value in row):
                continue

            values = {
                canonical: row[index] if index < len(row) else None
                for index, canonical in mapping.items()
            }
            learning_order += 1
            glossary_items.append(
                _source_term_from_values(
                    values,
                    row_number=row_number,
                    learning_order=learning_order,
                )
            )
    finally:
        workbook.close()

    _validate_source_glossary(glossary_items)
    return glossary_items, ignored


def _rows_from_csv(path: Path) -> tuple[list[SourceTerm], tuple[str, ...]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        headers = next(reader, None)
        if headers is None:
            raise ValueError("The CSV file is empty.")

        mapping, ignored = _canonical_headers(headers)
        glossary_items: list[SourceTerm] = []
        learning_order = 0

        for row_number, row in enumerate(reader, start=2):
            if not any(str(value).strip() for value in row):
                continue

            values = {
                canonical: row[index] if index < len(row) else None
                for index, canonical in mapping.items()
            }
            learning_order += 1
            glossary_items.append(
                _source_term_from_values(
                    values,
                    row_number=row_number,
                    learning_order=learning_order,
                )
            )

    _validate_source_glossary(glossary_items)
    return glossary_items, ignored


def read_master_data(
    path: str | Path,
    *,
    sheet_name: str | None = None,
) -> tuple[list[SourceTerm], tuple[str, ...]]:
    source_path = Path(path)
    suffix = source_path.suffix.lower()

    if suffix == ".xlsx":
        return _rows_from_xlsx(source_path, sheet_name)
    if suffix == ".csv":
        if sheet_name:
            raise ValueError("--sheet can only be used with .xlsx files.")
        return _rows_from_csv(source_path)

    raise ValueError("Only .xlsx and .csv master data files are supported.")


def _glossary_query():
    return select(Glossary).options(
        joinedload(Glossary.category),
        selectinload(Glossary.tags),
    )


def _source_state(item: SourceTerm) -> dict[str, object]:
    return {
        "term": item.term,
        "category": item.category,
        "full_name": item.full_name,
        "dictionary_meaning": item.dictionary_meaning,
        "it_definition": item.it_definition,
        "core_content": item.core_content,
        "common_usage": item.common_usage,
        "usage_example": item.usage_example,
        "domain_tags": tuple(sorted(item.domain_tags)),
        "detail_tags": tuple(sorted(item.detail_tags)),
        "priority_level": item.priority_level,
        "learning_order": item.learning_order,
    }


def _database_state(item: Glossary) -> dict[str, object]:
    return {
        "term": item.term,
        "category": item.category.name,
        "full_name": item.full_name,
        "dictionary_meaning": item.dictionary_meaning,
        "it_definition": item.it_definition,
        "core_content": item.core_content,
        "common_usage": tuple(item.common_usage or []),
        "usage_example": tuple(item.usage_example or []),
        "domain_tags": tuple(
            sorted(tag.name for tag in item.tags if tag.tag_kind == "domain")
        ),
        "detail_tags": tuple(
            sorted(tag.name for tag in item.tags if tag.tag_kind == "detail")
        ),
        "priority_level": item.priority_level,
        "learning_order": item.learning_order,
    }


def build_sync_report(
    db: Session,
    source_glossary: Iterable[SourceTerm],
    *,
    ignored_source_columns: Iterable[str] = (),
) -> SyncReport:
    source = list(source_glossary)
    _validate_source_glossary(source)

    existing = list(db.scalars(_glossary_query()).unique().all())
    by_id = {item.term_id: item for item in existing}
    term_owner = {item.term: item.term_id for item in existing}

    new: list[SyncItem] = []
    updated: list[SyncItem] = []
    unchanged: list[SyncItem] = []

    for item in source:
        owner_id = term_owner.get(item.term)
        if owner_id is not None and owner_id != item.term_id:
            raise ValueError(
                f"Stable ID conflict: term '{item.term}' already belongs to "
                f"term_id={owner_id}, not term_id={item.term_id}."
            )

        current = by_id.get(item.term_id)
        if current is None:
            new.append(SyncItem(term_id=item.term_id, term=item.term))
            continue

        current_state = _database_state(current)
        desired_state = _source_state(item)
        changed_fields = tuple(
            field_name
            for field_name in SYNC_FIELDS
            if current_state[field_name] != desired_state[field_name]
        )

        target_owner = term_owner.get(item.term)
        if target_owner is not None and target_owner != current.term_id:
            raise ValueError(
                f"Cannot rename term_id={item.term_id} to '{item.term}': "
                f"the name is already used by term_id={target_owner}."
            )

        sync_item = SyncItem(
            term_id=item.term_id,
            term=item.term,
            changed_fields=changed_fields,
        )
        if changed_fields:
            updated.append(sync_item)
        else:
            unchanged.append(sync_item)

    source_ids = {item.term_id for item in source}
    missing = tuple(
        SyncItem(term_id=item.term_id, term=item.term)
        for item in sorted(existing, key=lambda row: row.term_id)
        if item.term_id not in source_ids
    )

    source_learning_orders = {item.learning_order for item in source}
    for item in existing:
        if item.term_id in source_ids:
            continue
        if item.learning_order in source_learning_orders:
            raise ValueError(
                "A source learning_order collides with a DB-only term that is "
                f"preserved by the no-delete policy: term_id={item.term_id}, "
                f"learning_order={item.learning_order}. Resolve the missing term "
                "before applying the sync."
            )

    return SyncReport(
        new=tuple(new),
        updated=tuple(updated),
        unchanged=tuple(unchanged),
        missing=missing,
        ignored_source_columns=tuple(sorted(set(ignored_source_columns))),
    )


def _get_or_create_categories(
    db: Session,
    source_terms: Iterable[SourceTerm],
) -> dict[str, Category]:
    names = {item.category for item in source_terms}
    categories = {
        item.name: item
        for item in db.scalars(select(Category).where(Category.name.in_(names))).all()
    }
    for name in sorted(names - categories.keys()):
        row = Category(name=name)
        db.add(row)
        categories[name] = row
    db.flush()
    return categories


def _get_or_create_tags(
    db: Session,
    source_terms: Iterable[SourceTerm],
) -> dict[str, Tag]:
    desired: dict[str, str] = {}
    for item in source_terms:
        for name in item.domain_tags:
            desired[name] = "domain"
        for name in item.detail_tags:
            previous = desired.setdefault(name, "detail")
            if previous != "detail":
                raise ValueError(f"Tag kind conflict in source: {name}")

    existing = {
        item.name: item
        for item in db.scalars(select(Tag).where(Tag.name.in_(desired.keys()))).all()
    }

    for name, tag_kind in desired.items():
        row = existing.get(name)
        if row is not None:
            if row.tag_kind != tag_kind:
                raise ValueError(
                    f"Tag kind conflict for '{name}': DB={row.tag_kind}, source={tag_kind}."
                )
            continue

        row = Tag(name=name, tag_kind=tag_kind)
        db.add(row)
        existing[name] = row

    db.flush()
    return existing


def _sync_postgres_term_id_sequence(db: Session) -> None:
    if db.get_bind().dialect.name != "postgresql":
        return

    sequence_name = db.scalar(
        text("SELECT pg_get_serial_sequence('glossary', 'term_id')")
    )
    if not sequence_name:
        return

    maximum = int(db.scalar(select(func.max(Glossary.term_id))) or 0)
    if maximum <= 0:
        return

    db.execute(
        text("SELECT setval(CAST(:sequence_name AS regclass), :maximum, true)"),
        {"sequence_name": sequence_name, "maximum": maximum},
    )


def apply_master_sync(
    db: Session,
    source_terms: Iterable[SourceTerm],
    *,
    ignored_source_columns: Iterable[str] = (),
) -> SyncReport:
    source = list(source_terms)
    report = build_sync_report(
        db,
        source,
        ignored_source_columns=ignored_source_columns,
    )

    categories = _get_or_create_categories(db, source)
    tags = _get_or_create_tags(db, source)

    existing_rows = {
        item.term_id: item
        for item in db.scalars(_glossary_query()).unique().all()
    }

    changed_existing = [
        item
        for item in source
        if item.term_id in existing_rows
        and existing_rows[item.term_id].learning_order != item.learning_order
    ]

    if changed_existing:
        current_max = int(db.scalar(select(func.max(Glossary.learning_order))) or 0)
        source_max = max(item.learning_order for item in source)
        temporary_base = max(current_max, source_max) + 100000

        for offset, item in enumerate(changed_existing, start=1):
            existing_rows[item.term_id].learning_order = temporary_base + offset
        db.flush()

    try:
        for item in source:
            row = existing_rows.get(item.term_id)
            if row is None:
                row = Glossary(
                    term_id=item.term_id,
                    term=item.term,
                    category=categories[item.category],
                    full_name=item.full_name,
                    dictionary_meaning=item.dictionary_meaning,
                    it_definition=item.it_definition,
                    core_content=item.core_content,
                    common_usage=list(item.common_usage),
                    usage_example=list(item.usage_example),
                    priority_level=item.priority_level,
                    learning_order=item.learning_order,
                    tags=[
                        *(tags[name] for name in item.domain_tags),
                        *(tags[name] for name in item.detail_tags),
                    ],
                )
                db.add(row)
                continue

            row.term = item.term
            row.category = categories[item.category]
            row.full_name = item.full_name
            row.dictionary_meaning = item.dictionary_meaning
            row.it_definition = item.it_definition
            row.core_content = item.core_content
            row.common_usage = list(item.common_usage)
            row.usage_example = list(item.usage_example)
            row.priority_level = item.priority_level
            row.learning_order = item.learning_order
            row.tags = [
                *(tags[name] for name in item.domain_tags),
                *(tags[name] for name in item.detail_tags),
            ]

        db.flush()
        _sync_postgres_term_id_sequence(db)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return report


def _print_report(report: SyncReport, *, applied: bool) -> None:
    print("APPLIED" if applied else "DRY RUN")
    print(f"source:     {report.total_source}")
    print(f"new:        {len(report.new)}")
    print(f"updated:    {len(report.updated)}")
    print(f"unchanged:  {len(report.unchanged)}")
    print(f"missing:    {len(report.missing)}")
    print("deleted:    0")

    if report.ignored_source_columns:
        print(
            "source-only fields not synced: "
            + ", ".join(report.ignored_source_columns)
        )

    for item in report.updated:
        print(
            f"UPDATE term_id={item.term_id} {item.term} "
            f"[{', '.join(item.changed_fields)}]"
        )

    for item in report.new:
        print(f"NEW    term_id={item.term_id} {item.term}")

    for item in report.missing:
        print(f"MISSING term_id={item.term_id} {item.term} (kept in DB)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Safely sync Excel/CSV master glossary data into PostgreSQL. "
            "Dry-run is the default; use --apply to commit changes."
        )
    )
    parser.add_argument("source", help="Path to the .xlsx or .csv master data file")
    parser.add_argument("--sheet", help="Excel worksheet name; default is the active sheet")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply INSERT/UPDATE changes. Missing DB rows are never deleted.",
    )
    args = parser.parse_args()

    source_terms, ignored = read_master_data(args.source, sheet_name=args.sheet)

    with SessionLocal() as db:
        if args.apply:
            report = apply_master_sync(
                db,
                source_terms,
                ignored_source_columns=ignored,
            )
        else:
            report = build_sync_report(
                db,
                source_terms,
                ignored_source_columns=ignored,
            )

    _print_report(report, applied=args.apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
