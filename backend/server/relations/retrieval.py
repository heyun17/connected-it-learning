from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from server.models import Glossary


TOKEN_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._+#:/-]*|[가-힣]+",
    flags=re.UNICODE,
)


@dataclass(frozen=True)
class RelationDocument:
    term_id: int
    term: str
    search_text: str


@dataclass(frozen=True)
class ScoredTerm:
    term_id: int
    score: float


@dataclass(frozen=True)
class HybridCandidate:
    candidate_term_id: int
    rrf_score: float
    vector_rank: int | None
    vector_similarity: float | None
    bm25_rank: int | None
    bm25_score: float | None


@dataclass(frozen=True)
class UniquePairCandidate:
    term_a_id: int
    term_b_id: int
    best_rrf_score: float
    occurrences: int


def tokenize_lexical(text: str) -> tuple[str, ...]:
    return tuple(
        token.casefold()
        for token in TOKEN_PATTERN.findall(text)
        if token.strip()
    )


def _join_values(values: Iterable[str]) -> str:
    return ", ".join(value.strip() for value in values if value and value.strip())


def build_relation_document(item: Glossary) -> RelationDocument:
    domain_tags = sorted(tag.name for tag in item.tags if tag.tag_kind == "domain")
    detail_tags = sorted(tag.name for tag in item.tags if tag.tag_kind == "detail")

    fields = [
        ("Term", item.term),
        ("Full name", item.full_name),
        ("Category", item.category.name),
        ("Dictionary meaning", item.dictionary_meaning),
        ("IT definition", item.it_definition),
        ("Core content", item.core_content),
        ("Common usage", _join_values(item.common_usage or [])),
        ("Usage examples", _join_values(item.usage_example or [])),
        ("Domain tags", _join_values(domain_tags)),
        ("Detail tags", _join_values(detail_tags)),
    ]

    search_text = "\n".join(
        f"{label}: {value.strip()}"
        for label, value in fields
        if value and value.strip()
    )
    return RelationDocument(
        term_id=item.term_id,
        term=item.term,
        search_text=search_text,
    )


def cosine_similarity(first: Sequence[float], second: Sequence[float]) -> float:
    if len(first) != len(second):
        raise ValueError("Embedding vectors must have the same dimension.")
    if not first:
        raise ValueError("Embedding vectors must not be empty.")

    dot_product = sum(a * b for a, b in zip(first, second, strict=True))
    first_norm = math.sqrt(sum(value * value for value in first))
    second_norm = math.sqrt(sum(value * value for value in second))

    if first_norm == 0 or second_norm == 0:
        raise ValueError("Embedding vectors must not be zero vectors.")

    return dot_product / (first_norm * second_norm)


class BM25Index:
    def __init__(
        self,
        documents: Sequence[RelationDocument],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if not documents:
            raise ValueError("BM25 requires at least one document.")

        self.documents = tuple(documents)
        self.k1 = k1
        self.b = b
        self._tokens = [tokenize_lexical(item.search_text) for item in documents]
        self._term_frequencies = [Counter(tokens) for tokens in self._tokens]
        self._document_lengths = [len(tokens) for tokens in self._tokens]
        self._average_document_length = (
            sum(self._document_lengths) / len(self._document_lengths)
        )

        document_frequency: Counter[str] = Counter()
        for tokens in self._tokens:
            document_frequency.update(set(tokens))

        document_count = len(documents)
        self._idf = {
            token: math.log(
                1
                + (
                    document_count
                    - frequency
                    + 0.5
                )
                / (frequency + 0.5)
            )
            for token, frequency in document_frequency.items()
        }

    def score(self, query_tokens: Sequence[str], document_index: int) -> float:
        if not query_tokens:
            return 0.0

        frequencies = self._term_frequencies[document_index]
        document_length = self._document_lengths[document_index]
        average_length = self._average_document_length or 1.0
        score = 0.0

        for token in set(query_tokens):
            frequency = frequencies.get(token, 0)
            if frequency == 0:
                continue

            idf = self._idf.get(token, 0.0)
            denominator = frequency + self.k1 * (
                1 - self.b + self.b * document_length / average_length
            )
            score += idf * (
                frequency * (self.k1 + 1) / denominator
            )

        return score

    def rank(
        self,
        query_document: RelationDocument,
        *,
        exclude_term_id: int,
        limit: int,
    ) -> list[ScoredTerm]:
        query_tokens = tokenize_lexical(query_document.search_text)
        scored = []

        for index, document in enumerate(self.documents):
            if document.term_id == exclude_term_id:
                continue

            score = self.score(query_tokens, index)
            if score <= 0:
                continue
            scored.append(ScoredTerm(document.term_id, score))

        scored.sort(key=lambda item: (-item.score, item.term_id))
        return scored[:limit]


def _validate_documents(documents: Sequence[RelationDocument]) -> None:
    if len(documents) < 2:
        raise ValueError("Hybrid retrieval requires at least two glossary terms.")

    term_ids = [item.term_id for item in documents]
    if len(set(term_ids)) != len(term_ids):
        raise ValueError("Relation documents must have unique term_id values.")

    for item in documents:
        if not item.search_text.strip():
            raise ValueError(f"term_id={item.term_id} has empty relation search text.")


def _validate_embeddings(
    documents: Sequence[RelationDocument],
    embeddings: Mapping[int, Sequence[float]],
) -> None:
    expected_ids = {item.term_id for item in documents}
    missing = expected_ids - embeddings.keys()
    if missing:
        raise ValueError(f"Missing embeddings for term_id values: {sorted(missing)}")

    dimensions = {len(embeddings[term_id]) for term_id in expected_ids}
    if len(dimensions) != 1:
        raise ValueError("All embeddings must use the same dimension.")
    if not dimensions or next(iter(dimensions)) <= 0:
        raise ValueError("Embedding dimension must be positive.")

    for term_id in expected_ids:
        vector = embeddings[term_id]
        if not any(value != 0 for value in vector):
            raise ValueError(f"term_id={term_id} has a zero embedding vector.")


def _rank_vector_candidates(
    query_term_id: int,
    documents: Sequence[RelationDocument],
    embeddings: Mapping[int, Sequence[float]],
    *,
    limit: int,
) -> list[ScoredTerm]:
    query_vector = embeddings[query_term_id]
    scored = [
        ScoredTerm(
            document.term_id,
            cosine_similarity(query_vector, embeddings[document.term_id]),
        )
        for document in documents
        if document.term_id != query_term_id
    ]
    scored.sort(key=lambda item: (-item.score, item.term_id))
    return scored[:limit]


def reciprocal_rank_fusion(
    vector_ranking: Sequence[ScoredTerm],
    bm25_ranking: Sequence[ScoredTerm],
    *,
    top_n: int,
    rrf_k: int = 60,
) -> list[HybridCandidate]:
    if top_n < 1:
        raise ValueError("top_n must be at least 1.")
    if rrf_k < 1:
        raise ValueError("rrf_k must be at least 1.")

    vector_lookup = {
        item.term_id: (rank, item.score)
        for rank, item in enumerate(vector_ranking, start=1)
    }
    bm25_lookup = {
        item.term_id: (rank, item.score)
        for rank, item in enumerate(bm25_ranking, start=1)
    }

    candidates = []
    for term_id in vector_lookup.keys() | bm25_lookup.keys():
        vector = vector_lookup.get(term_id)
        lexical = bm25_lookup.get(term_id)

        score = 0.0
        if vector is not None:
            score += 1 / (rrf_k + vector[0])
        if lexical is not None:
            score += 1 / (rrf_k + lexical[0])

        candidates.append(
            HybridCandidate(
                candidate_term_id=term_id,
                rrf_score=score,
                vector_rank=vector[0] if vector else None,
                vector_similarity=vector[1] if vector else None,
                bm25_rank=lexical[0] if lexical else None,
                bm25_score=lexical[1] if lexical else None,
            )
        )

    candidates.sort(
        key=lambda item: (
            -item.rrf_score,
            item.vector_rank if item.vector_rank is not None else math.inf,
            item.bm25_rank if item.bm25_rank is not None else math.inf,
            item.candidate_term_id,
        )
    )
    return candidates[:top_n]


def generate_hybrid_candidates(
    documents: Sequence[RelationDocument],
    embeddings: Mapping[int, Sequence[float]],
    *,
    top_n: int = 20,
    route_pool_size: int | None = None,
    rrf_k: int = 60,
) -> dict[int, list[HybridCandidate]]:
    _validate_documents(documents)
    _validate_embeddings(documents, embeddings)

    if top_n < 1:
        raise ValueError("top_n must be at least 1.")

    max_candidates = len(documents) - 1
    effective_top_n = min(top_n, max_candidates)
    if route_pool_size is None:
        route_pool_size = max(50, effective_top_n * 5)
    if route_pool_size < effective_top_n:
        raise ValueError("route_pool_size must be greater than or equal to top_n.")
    route_pool_size = min(route_pool_size, max_candidates)

    bm25 = BM25Index(documents)
    results: dict[int, list[HybridCandidate]] = {}

    for document in documents:
        vector_ranking = _rank_vector_candidates(
            document.term_id,
            documents,
            embeddings,
            limit=route_pool_size,
        )
        bm25_ranking = bm25.rank(
            document,
            exclude_term_id=document.term_id,
            limit=route_pool_size,
        )
        results[document.term_id] = reciprocal_rank_fusion(
            vector_ranking,
            bm25_ranking,
            top_n=effective_top_n,
            rrf_k=rrf_k,
        )

    return results


def collapse_unique_pairs(
    candidates: Mapping[int, Sequence[HybridCandidate]],
) -> list[UniquePairCandidate]:
    pair_state: dict[tuple[int, int], tuple[float, int]] = {}

    for query_term_id, items in candidates.items():
        for item in items:
            if query_term_id == item.candidate_term_id:
                continue

            key = tuple(sorted((query_term_id, item.candidate_term_id)))
            previous_score, previous_count = pair_state.get(key, (0.0, 0))
            pair_state[key] = (
                max(previous_score, item.rrf_score),
                previous_count + 1,
            )

    pairs = [
        UniquePairCandidate(
            term_a_id=term_a_id,
            term_b_id=term_b_id,
            best_rrf_score=score,
            occurrences=count,
        )
        for (term_a_id, term_b_id), (score, count) in pair_state.items()
    ]
    pairs.sort(
        key=lambda item: (
            -item.best_rrf_score,
            item.term_a_id,
            item.term_b_id,
        )
    )
    return pairs


def recall_at_k(
    candidates: Mapping[int, Sequence[HybridCandidate]],
    gold_pairs: Iterable[tuple[int, int]],
    *,
    k: int,
) -> float:
    if k < 1:
        raise ValueError("k must be at least 1.")

    normalized_gold = {
        tuple(sorted(pair))
        for pair in gold_pairs
        if pair[0] != pair[1]
    }
    if not normalized_gold:
        raise ValueError("gold_pairs must contain at least one non-self pair.")

    discovered: set[tuple[int, int]] = set()
    for query_term_id, items in candidates.items():
        for item in items[:k]:
            if query_term_id == item.candidate_term_id:
                continue
            discovered.add(
                tuple(sorted((query_term_id, item.candidate_term_id)))
            )

    return len(normalized_gold & discovered) / len(normalized_gold)
