from __future__ import annotations

from dataclasses import dataclass

from server.relations.retrieval import (
    BM25Index,
    RelationDocument,
    ScoredTerm,
    collapse_unique_pairs,
    cosine_similarity,
    generate_hybrid_candidates,
    recall_at_k,
    reciprocal_rank_fusion,
    tokenize_lexical,
)


def _documents() -> list[RelationDocument]:
    return [
        RelationDocument(
            term_id=1,
            term="Docker",
            search_text="Term: Docker\nIT definition: container platform runtime",
        ),
        RelationDocument(
            term_id=2,
            term="Docker Compose",
            search_text=(
                "Term: Docker Compose\nIT definition: Docker multi-container "
                "application configuration"
            ),
        ),
        RelationDocument(
            term_id=3,
            term="Container Runtime",
            search_text=(
                "Term: Container Runtime\nIT definition: executes isolated "
                "container workloads"
            ),
        ),
        RelationDocument(
            term_id=4,
            term="DNS",
            search_text="Term: DNS\nIT definition: resolves domain names to IP addresses",
        ),
    ]


def test_tokenizer_preserves_technical_tokens() -> None:
    tokens = tokenize_lexical("C++ C# Node.js IPv4/IPv6 kubectl client-server 한글")
    assert "c++" in tokens
    assert "c#" in tokens
    assert "node.js" in tokens
    assert "ipv4/ipv6" in tokens
    assert "client-server" in tokens
    assert "한글" in tokens


def test_cosine_similarity_rejects_dimension_mismatch() -> None:
    try:
        cosine_similarity([1.0, 0.0], [1.0])
    except ValueError as exc:
        assert "same dimension" in str(exc)
    else:
        raise AssertionError("Expected dimension mismatch to fail")


def test_bm25_surfaces_exact_lexical_signal() -> None:
    documents = _documents()
    index = BM25Index(documents)
    ranking = index.rank(
        documents[0],
        exclude_term_id=1,
        limit=3,
    )
    ranked_ids = [item.term_id for item in ranking]
    assert 2 in ranked_ids[:2]
    docker_compose = next(item for item in ranking if item.term_id == 2)
    assert docker_compose.score > 0


def test_rrf_combines_vector_and_bm25_routes() -> None:
    fused = reciprocal_rank_fusion(
        [
            ScoredTerm(term_id=3, score=0.99),
            ScoredTerm(term_id=4, score=0.50),
            ScoredTerm(term_id=2, score=0.40),
        ],
        [
            ScoredTerm(term_id=2, score=8.0),
            ScoredTerm(term_id=4, score=1.0),
        ],
        top_n=3,
        rrf_k=60,
    )

    assert fused[0].candidate_term_id in {2, 4}
    docker_compose = next(item for item in fused if item.candidate_term_id == 2)
    assert docker_compose.vector_rank == 3
    assert docker_compose.bm25_rank == 1
    assert docker_compose.rrf_score > 0


def test_hybrid_pipeline_excludes_self_and_keeps_both_signals() -> None:
    documents = _documents()
    embeddings = {
        1: [1.0, 0.0, 0.0],
        2: [0.65, 0.35, 0.0],
        3: [0.98, 0.02, 0.0],
        4: [0.0, 0.0, 1.0],
    }

    result = generate_hybrid_candidates(
        documents,
        embeddings,
        top_n=3,
        route_pool_size=3,
    )

    assert all(
        item.candidate_term_id != query_term_id
        for query_term_id, items in result.items()
        for item in items
    )

    docker_candidates = result[1]
    by_id = {item.candidate_term_id: item for item in docker_candidates}
    assert by_id[3].vector_rank == 1
    assert by_id[2].bm25_rank is not None
    assert by_id[2].bm25_rank <= 2


def test_unique_pairs_collapse_reverse_discovery() -> None:
    documents = _documents()
    embeddings = {
        1: [1.0, 0.0],
        2: [0.9, 0.1],
        3: [0.7, 0.3],
        4: [0.0, 1.0],
    }
    result = generate_hybrid_candidates(
        documents,
        embeddings,
        top_n=2,
        route_pool_size=3,
    )
    pairs = collapse_unique_pairs(result)

    assert all(item.term_a_id < item.term_b_id for item in pairs)
    assert len({(item.term_a_id, item.term_b_id) for item in pairs}) == len(pairs)
    assert any(item.occurrences == 2 for item in pairs)


def test_recall_at_k_measures_candidate_pair_coverage() -> None:
    documents = _documents()
    embeddings = {
        1: [1.0, 0.0],
        2: [0.9, 0.1],
        3: [0.99, 0.01],
        4: [0.0, 1.0],
    }
    result = generate_hybrid_candidates(
        documents,
        embeddings,
        top_n=3,
        route_pool_size=3,
    )

    recall = recall_at_k(
        result,
        gold_pairs={(1, 2), (1, 3)},
        k=3,
    )
    assert recall == 1.0
