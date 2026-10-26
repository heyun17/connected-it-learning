from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from server.db.database import SessionLocal
from server.models import Glossary
from server.relations.gemini_embeddings import (
    DEFAULT_BATCH_SIZE,
    DEFAULT_DIMENSION,
    DEFAULT_MODEL,
    GeminiEmbeddingProvider,
    load_or_generate_embeddings,
)
from server.relations.retrieval import (
    RelationDocument,
    build_relation_document,
    collapse_unique_pairs,
    generate_hybrid_candidates,
)


DEFAULT_CACHE_PATH = Path("data/generated/relation_embeddings.json")
DEFAULT_OUTPUT_PATH = Path("data/generated/relation_candidates.json")


def load_relation_documents(*, limit: int | None = None) -> list[RelationDocument]:
    query = (
        select(Glossary)
        .options(
            joinedload(Glossary.category),
            selectinload(Glossary.tags),
        )
        .order_by(Glossary.learning_order, Glossary.term_id)
    )
    if limit is not None:
        if limit < 2:
            raise ValueError("--limit must be at least 2.")
        query = query.limit(limit)

    with SessionLocal() as db:
        rows = list(db.scalars(query).unique().all())

    return [build_relation_document(item) for item in rows]


def _candidate_payload(
    documents: list[RelationDocument],
    candidates,
    *,
    model: str,
    output_dimensionality: int,
    top_n: int,
    route_pool_size: int,
    rrf_k: int,
    cache_hits: int,
    generated: int,
) -> dict[str, object]:
    term_lookup = {document.term_id: document.term for document in documents}
    unique_pairs = collapse_unique_pairs(candidates)

    query_rows = []
    for document in documents:
        query_rows.append(
            {
                "term_id": document.term_id,
                "term": document.term,
                "candidates": [
                    {
                        **asdict(candidate),
                        "candidate_term": term_lookup[candidate.candidate_term_id],
                    }
                    for candidate in candidates[document.term_id]
                ],
            }
        )

    pair_rows = [
        {
            **asdict(pair),
            "term_a": term_lookup[pair.term_a_id],
            "term_b": term_lookup[pair.term_b_id],
        }
        for pair in unique_pairs
    ]

    return {
        "metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "term_count": len(documents),
            "embedding_model": model,
            "embedding_dimension": output_dimensionality,
            "top_n": top_n,
            "route_pool_size": route_pool_size,
            "rrf_k": rrf_k,
            "embedding_cache_hits": cache_hits,
            "embeddings_generated": generated,
            "note": (
                "Retrieval scores are candidate-discovery diagnostics only; "
                "they are not relation strength."
            ),
        },
        "queries": query_rows,
        "unique_pairs": pair_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Generate relation candidates using Gemini Embedding 2 vector "
            "similarity + BM25 + Reciprocal Rank Fusion. No DB rows are changed."
        )
    )
    parser.add_argument("--top-n", type=int, default=20)
    parser.add_argument(
        "--route-pool-size",
        type=int,
        default=100,
        help="Per-route candidate pool before RRF.",
    )
    parser.add_argument("--rrf-k", type=int, default=60)
    parser.add_argument(
        "--embedding-dimension",
        type=int,
        default=DEFAULT_DIMENSION,
    )
    parser.add_argument(
        "--embedding-batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
    )
    parser.add_argument(
        "--embedding-cache",
        type=Path,
        default=DEFAULT_CACHE_PATH,
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Optional small glossary subset for pipeline smoke tests.",
    )
    args = parser.parse_args()

    documents = load_relation_documents(limit=args.limit)
    if len(documents) < 2:
        raise RuntimeError("At least two glossary terms are required.")

    provider = None
    # load_or_generate_embeddings creates the provider lazily only when cache
    # entries are missing. The explicit provider below is only needed to honor
    # the CLI batch-size option.
    if args.embedding_batch_size != DEFAULT_BATCH_SIZE:
        provider = GeminiEmbeddingProvider(
            model=DEFAULT_MODEL,
            output_dimensionality=args.embedding_dimension,
            batch_size=args.embedding_batch_size,
        )

    embedding_result = load_or_generate_embeddings(
        documents,
        cache_path=args.embedding_cache,
        provider=provider,
        model=DEFAULT_MODEL,
        output_dimensionality=args.embedding_dimension,
    )

    max_candidates = len(documents) - 1
    effective_top_n = min(args.top_n, max_candidates)
    effective_pool = min(
        max(args.route_pool_size, effective_top_n),
        max_candidates,
    )

    candidates = generate_hybrid_candidates(
        documents,
        embedding_result.embeddings,
        top_n=effective_top_n,
        route_pool_size=effective_pool,
        rrf_k=args.rrf_k,
    )

    payload = _candidate_payload(
        documents,
        candidates,
        model=DEFAULT_MODEL,
        output_dimensionality=args.embedding_dimension,
        top_n=effective_top_n,
        route_pool_size=effective_pool,
        rrf_k=args.rrf_k,
        cache_hits=embedding_result.cache_hits,
        generated=embedding_result.generated,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("Hybrid relation candidate generation")
    print(f"terms:                 {len(documents)}")
    print(f"embedding model:       {DEFAULT_MODEL}")
    print(f"embedding dimension:   {args.embedding_dimension}")
    print(f"embedding cache hits:  {embedding_result.cache_hits}")
    print(f"embeddings generated:  {embedding_result.generated}")
    print(f"per-term top N:        {effective_top_n}")
    print(f"unique candidate pairs:{len(payload['unique_pairs'])}")
    print(f"output:                {args.output}")
    print("database writes:       0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
