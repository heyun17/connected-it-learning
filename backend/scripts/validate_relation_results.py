from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import select

from server.db.database import SessionLocal
from server.models import Glossary
from server.relations.validation import (
    RelationRecord,
    normalize_relations,
    relation_record_from_mapping,
    validate_relation_graph,
)


def _load_relation_json(path: Path) -> list[RelationRecord]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        rows = raw.get("relations")
    else:
        rows = raw

    if not isinstance(rows, list):
        raise ValueError(
            "Relation file must be a JSON array or an object with a 'relations' array."
        )

    records = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(f"relation[{index}] must be a JSON object.")
        records.append(relation_record_from_mapping(row, row_number=index))
    return records


def _load_term_ids() -> list[int]:
    with SessionLocal() as db:
        return list(db.scalars(select(Glossary.term_id).order_by(Glossary.term_id)).all())


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Validate manually produced relation judgments and graph structure. "
            "This command never writes glossary_links."
        )
    )
    parser.add_argument("relations", type=Path)
    parser.add_argument(
        "--normalized-output",
        type=Path,
        help="Optional path for canonicalized relation JSON.",
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        help="Optional path for the graph validation report JSON.",
    )
    parser.add_argument(
        "--strict-warnings",
        action="store_true",
        help="Return a non-zero exit code when graph warnings exist.",
    )
    args = parser.parse_args()

    records = _load_relation_json(args.relations)
    normalized = normalize_relations(records)
    term_ids = _load_term_ids()
    report = validate_relation_graph(term_ids, normalized)

    if args.normalized_output:
        args.normalized_output.parent.mkdir(parents=True, exist_ok=True)
        args.normalized_output.write_text(
            json.dumps(
                {"relations": [asdict(item) for item in normalized]},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    if args.report_output:
        args.report_output.parent.mkdir(parents=True, exist_ok=True)
        args.report_output.write_text(
            json.dumps(
                {
                    "term_count": report.term_count,
                    "relation_count": report.relation_count,
                    "isolated_term_ids": report.isolated_term_ids,
                    "issues": [asdict(issue) for issue in report.issues],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    print("Relation judgment validation")
    print(f"terms:       {report.term_count}")
    print(f"relations:   {report.relation_count}")
    print(f"errors:      {len(report.errors)}")
    print(f"warnings:    {len(report.warnings)}")
    print(f"isolated:    {len(report.isolated_term_ids)}")
    print("DB writes:   0")

    for issue in report.issues:
        print(f"[{issue.severity.upper()}] {issue.code}: {issue.message}")

    if report.errors:
        return 1
    if args.strict_warnings and report.warnings:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
