from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import ceil
from typing import Iterable, Mapping, Sequence


RELATION_TYPES = {
    "구성",
    "종류",
    "동작 관련",
    "데이터 흐름",
    "선행 → 후행",
    "대조 / 짝",
    "함께 사용",
    "관련",
}
BIDIRECTIONAL_RELATION_TYPES = {
    "대조 / 짝",
    "함께 사용",
    "관련",
}
DIRECTIONAL_RELATION_TYPES = RELATION_TYPES - BIDIRECTIONAL_RELATION_TYPES
RELATION_STRENGTHS = {"강함", "보통", "약함"}


@dataclass(frozen=True)
class RelationRecord:
    source_term_id: int
    target_term_id: int
    relation_type: str
    strength: str
    description: str


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    severity: str
    message: str
    term_ids: tuple[int, ...] = ()


@dataclass(frozen=True)
class GraphValidationReport:
    term_count: int
    relation_count: int
    isolated_term_ids: tuple[int, ...]
    issues: tuple[ValidationIssue, ...]

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == "error")

    @property
    def warnings(self) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == "warning")


def _required_positive_int(value: object, field_name: str, row_number: int) -> int:
    if isinstance(value, bool):
        raise ValueError(f"relation[{row_number}].{field_name} must be a positive integer.")
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"relation[{row_number}].{field_name} must be a positive integer."
        ) from exc
    if result <= 0:
        raise ValueError(f"relation[{row_number}].{field_name} must be a positive integer.")
    return result


def relation_record_from_mapping(
    raw: Mapping[str, object],
    *,
    row_number: int,
) -> RelationRecord:
    source_term_id = _required_positive_int(
        raw.get("source_term_id"),
        "source_term_id",
        row_number,
    )
    target_term_id = _required_positive_int(
        raw.get("target_term_id"),
        "target_term_id",
        row_number,
    )
    relation_type = str(raw.get("relation_type") or "").strip()
    strength = str(raw.get("strength") or "").strip()
    description = str(raw.get("description") or "").strip()

    if relation_type not in RELATION_TYPES:
        raise ValueError(
            f"relation[{row_number}].relation_type must be one of "
            f"{sorted(RELATION_TYPES)}, got {relation_type!r}."
        )
    if strength not in RELATION_STRENGTHS:
        raise ValueError(
            f"relation[{row_number}].strength must be one of "
            f"{sorted(RELATION_STRENGTHS)}, got {strength!r}."
        )
    if not description:
        raise ValueError(f"relation[{row_number}].description is required.")
    if len(description) > 300:
        raise ValueError(
            f"relation[{row_number}].description must be at most 300 characters."
        )

    return RelationRecord(
        source_term_id=source_term_id,
        target_term_id=target_term_id,
        relation_type=relation_type,
        strength=strength,
        description=description,
    )


def normalize_relation(record: RelationRecord) -> RelationRecord:
    if record.relation_type not in BIDIRECTIONAL_RELATION_TYPES:
        return record

    if record.source_term_id <= record.target_term_id:
        return record

    return RelationRecord(
        source_term_id=record.target_term_id,
        target_term_id=record.source_term_id,
        relation_type=record.relation_type,
        strength=record.strength,
        description=record.description,
    )


def normalize_relations(records: Iterable[RelationRecord]) -> list[RelationRecord]:
    return [normalize_relation(record) for record in records]


def _find_directed_cycles(
    records: Sequence[RelationRecord],
    *,
    relation_type: str,
) -> list[tuple[int, ...]]:
    adjacency: dict[int, list[int]] = defaultdict(list)
    for record in records:
        if record.relation_type == relation_type:
            adjacency[record.source_term_id].append(record.target_term_id)

    visited: set[int] = set()
    active: set[int] = set()
    stack: list[int] = []
    cycles: set[tuple[int, ...]] = set()

    def canonical_cycle(nodes: list[int]) -> tuple[int, ...]:
        body = nodes[:-1]
        rotations = [
            tuple(body[index:] + body[:index])
            for index in range(len(body))
        ]
        best = min(rotations)
        return best + (best[0],)

    def visit(node: int) -> None:
        visited.add(node)
        active.add(node)
        stack.append(node)

        for target in adjacency.get(node, []):
            if target not in visited:
                visit(target)
            elif target in active:
                start = stack.index(target)
                cycles.add(canonical_cycle(stack[start:] + [target]))

        stack.pop()
        active.remove(node)

    for node in sorted(adjacency):
        if node not in visited:
            visit(node)

    return sorted(cycles)


def validate_relation_graph(
    term_ids: Iterable[int],
    records: Sequence[RelationRecord],
    *,
    hub_ratio: float = 0.12,
    hub_min_degree: int = 25,
    relation_type_share_warning: float = 0.55,
    strong_relation_share_warning: float = 0.60,
) -> GraphValidationReport:
    known_term_ids = set(term_ids)
    if not known_term_ids:
        raise ValueError("term_ids must contain at least one term.")
    if not 0 < hub_ratio <= 1:
        raise ValueError("hub_ratio must be within (0, 1].")
    if hub_min_degree < 1:
        raise ValueError("hub_min_degree must be at least 1.")

    issues: list[ValidationIssue] = []
    normalized = normalize_relations(records)

    seen_keys: set[tuple[int, int, str]] = set()
    degree: Counter[int] = Counter()
    relation_type_counts: Counter[str] = Counter()
    strong_count = 0

    for index, (raw_record, record) in enumerate(zip(records, normalized), start=1):
        if record.source_term_id == record.target_term_id:
            issues.append(
                ValidationIssue(
                    code="self_relation",
                    severity="error",
                    message=f"relation[{index}] connects a term to itself.",
                    term_ids=(record.source_term_id,),
                )
            )

        unknown = tuple(
            term_id
            for term_id in (record.source_term_id, record.target_term_id)
            if term_id not in known_term_ids
        )
        if unknown:
            issues.append(
                ValidationIssue(
                    code="unknown_term",
                    severity="error",
                    message=(
                        f"relation[{index}] references term IDs not present "
                        f"in the glossary: {unknown}."
                    ),
                    term_ids=unknown,
                )
            )

        key = (
            record.source_term_id,
            record.target_term_id,
            record.relation_type,
        )
        if key in seen_keys:
            issues.append(
                ValidationIssue(
                    code="duplicate_relation",
                    severity="error",
                    message=(
                        "Duplicate relation after bidirectional normalization: "
                        f"{key}."
                    ),
                    term_ids=(record.source_term_id, record.target_term_id),
                )
            )
        seen_keys.add(key)

        if (
            raw_record.relation_type in BIDIRECTIONAL_RELATION_TYPES
            and raw_record.source_term_id > raw_record.target_term_id
        ):
            issues.append(
                ValidationIssue(
                    code="bidirectional_not_canonical",
                    severity="error",
                    message=(
                        f"{raw_record.relation_type} must store the smaller term_id "
                        "as source_term_id."
                    ),
                    term_ids=(raw_record.source_term_id, raw_record.target_term_id),
                )
            )

        if record.source_term_id in known_term_ids and record.target_term_id in known_term_ids:
            degree[record.source_term_id] += 1
            degree[record.target_term_id] += 1
            relation_type_counts[record.relation_type] += 1
            if record.strength == "강함":
                strong_count += 1

    isolated = tuple(sorted(known_term_ids - degree.keys()))
    if isolated:
        issues.append(
            ValidationIssue(
                code="isolated_terms",
                severity="warning",
                message=f"{len(isolated)} glossary terms have no relation.",
                term_ids=isolated,
            )
        )

    hub_threshold = max(hub_min_degree, ceil(len(known_term_ids) * hub_ratio))
    for term_id, term_degree in sorted(degree.items()):
        if term_degree >= hub_threshold:
            issues.append(
                ValidationIssue(
                    code="hub_term",
                    severity="warning",
                    message=(
                        f"term_id={term_id} has degree {term_degree}, "
                        f"at or above hub threshold {hub_threshold}."
                    ),
                    term_ids=(term_id,),
                )
            )

    valid_relation_count = sum(relation_type_counts.values())
    if valid_relation_count:
        relation_type, count = relation_type_counts.most_common(1)[0]
        share = count / valid_relation_count
        if share >= relation_type_share_warning:
            issues.append(
                ValidationIssue(
                    code="relation_type_imbalance",
                    severity="warning",
                    message=(
                        f"{relation_type} accounts for {share:.1%} of valid relations "
                        f"({count}/{valid_relation_count})."
                    ),
                )
            )

        strong_share = strong_count / valid_relation_count
        if strong_share >= strong_relation_share_warning:
            issues.append(
                ValidationIssue(
                    code="strong_relation_density",
                    severity="warning",
                    message=(
                        f"Strong relations account for {strong_share:.1%} "
                        f"({strong_count}/{valid_relation_count})."
                    ),
                )
            )

    for cycle in _find_directed_cycles(normalized, relation_type="선행 → 후행"):
        issues.append(
            ValidationIssue(
                code="prerequisite_cycle",
                severity="error",
                message=(
                    "선행 → 후행 contains a directed cycle: "
                    + " -> ".join(map(str, cycle))
                ),
                term_ids=cycle,
            )
        )

    return GraphValidationReport(
        term_count=len(known_term_ids),
        relation_count=len(records),
        isolated_term_ids=isolated,
        issues=tuple(issues),
    )
