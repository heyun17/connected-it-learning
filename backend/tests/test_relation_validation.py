from __future__ import annotations

from server.relations.validation import (
    RelationRecord,
    normalize_relation,
    relation_record_from_mapping,
    validate_relation_graph,
)


def relation(
    source: int,
    target: int,
    relation_type: str,
    strength: str = "보통",
) -> RelationRecord:
    return RelationRecord(
        source_term_id=source,
        target_term_id=target,
        relation_type=relation_type,
        strength=strength,
        description="테스트 관계 설명",
    )


def test_relation_mapping_rejects_unknown_type_and_strength() -> None:
    try:
        relation_record_from_mapping(
            {
                "source_term_id": 1,
                "target_term_id": 2,
                "relation_type": "비공식 관계",
                "strength": "강함",
                "description": "설명",
            },
            row_number=1,
        )
    except ValueError as exc:
        assert "relation_type" in str(exc)
    else:
        raise AssertionError("Unknown relation type must fail.")

    try:
        relation_record_from_mapping(
            {
                "source_term_id": 1,
                "target_term_id": 2,
                "relation_type": "관련",
                "strength": "매우 강함",
                "description": "설명",
            },
            row_number=1,
        )
    except ValueError as exc:
        assert "strength" in str(exc)
    else:
        raise AssertionError("Unknown strength must fail.")


def test_bidirectional_relation_is_canonicalized_by_term_id() -> None:
    normalized = normalize_relation(relation(9, 3, "대조 / 짝"))
    assert normalized.source_term_id == 3
    assert normalized.target_term_id == 9


def test_bidirectional_relation_input_must_already_be_canonical() -> None:
    report = validate_relation_graph(
        {3, 9},
        [relation(9, 3, "대조 / 짝")],
        hub_min_degree=99,
    )
    assert any(
        issue.code == "bidirectional_not_canonical"
        for issue in report.errors
    )


def test_directional_relation_keeps_semantic_direction() -> None:
    normalized = normalize_relation(relation(9, 3, "종류"))
    assert normalized.source_term_id == 9
    assert normalized.target_term_id == 3


def test_duplicate_after_bidirectional_normalization_is_error() -> None:
    report = validate_relation_graph(
        {1, 2, 3},
        [
            relation(1, 2, "관련"),
            relation(2, 1, "관련"),
        ],
        hub_min_degree=99,
    )
    assert any(issue.code == "duplicate_relation" for issue in report.errors)


def test_self_relation_and_unknown_term_are_errors() -> None:
    report = validate_relation_graph(
        {1, 2},
        [
            relation(1, 1, "관련"),
            relation(1, 99, "동작 관련"),
        ],
        hub_min_degree=99,
    )
    codes = {issue.code for issue in report.errors}
    assert "self_relation" in codes
    assert "unknown_term" in codes


def test_graph_reports_isolated_terms() -> None:
    report = validate_relation_graph(
        {1, 2, 3},
        [relation(1, 2, "함께 사용")],
        hub_min_degree=99,
    )
    assert report.isolated_term_ids == (3,)
    assert any(issue.code == "isolated_terms" for issue in report.warnings)


def test_prerequisite_cycle_is_reported() -> None:
    report = validate_relation_graph(
        {1, 2, 3},
        [
            relation(1, 2, "선행 → 후행"),
            relation(2, 3, "선행 → 후행"),
            relation(3, 1, "선행 → 후행"),
        ],
        hub_min_degree=99,
        relation_type_share_warning=1.1,
        strong_relation_share_warning=1.1,
    )
    cycles = [
        issue for issue in report.errors
        if issue.code == "prerequisite_cycle"
    ]
    assert len(cycles) == 1
    assert cycles[0].term_ids == (1, 2, 3, 1)


def test_hub_and_distribution_warnings_are_reported() -> None:
    records = [
        relation(1, 2, "관련", "강함"),
        relation(1, 3, "관련", "강함"),
        relation(1, 4, "관련", "강함"),
        relation(1, 5, "함께 사용", "강함"),
    ]
    report = validate_relation_graph(
        {1, 2, 3, 4, 5},
        records,
        hub_ratio=0.5,
        hub_min_degree=3,
        relation_type_share_warning=0.7,
        strong_relation_share_warning=0.75,
    )
    warning_codes = {issue.code for issue in report.warnings}
    assert "hub_term" in warning_codes
    assert "relation_type_imbalance" in warning_codes
    assert "strong_relation_density" in warning_codes
