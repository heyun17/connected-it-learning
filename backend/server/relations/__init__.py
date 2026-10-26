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

__all__ = [
    "HybridCandidate",
    "RelationDocument",
    "build_relation_document",
    "collapse_unique_pairs",
    "generate_hybrid_candidates",
]
