"""Relation discovery pipeline.

Candidate retrieval is intentionally separate from relation classification.
Similarity, BM25, and RRF scores are retrieval diagnostics, not relation strength.
"""

from server.relations.retrieval import (
    HybridCandidate,
    RelationDocument,
    build_relation_document,
    collapse_unique_pairs,
    generate_hybrid_candidates,
)
from server.relations.validation import (
    GraphValidationReport,
    RelationRecord,
    ValidationIssue,
    normalize_relations,
    validate_relation_graph,
)

__all__ = [
    "HybridCandidate",
    "RelationDocument",
    "build_relation_document",
    "collapse_unique_pairs",
    "generate_hybrid_candidates",
    "GraphValidationReport",
    "RelationRecord",
    "ValidationIssue",
    "normalize_relations",
    "validate_relation_graph",
]
