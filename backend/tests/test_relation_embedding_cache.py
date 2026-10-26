from __future__ import annotations

from pathlib import Path

from server.relations.gemini_embeddings import load_or_generate_embeddings
from server.relations.retrieval import RelationDocument


class FakeProvider:
    model = "gemini-embedding-2"
    output_dimensionality = 3

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed_texts(self, texts):
        batch = list(texts)
        self.calls.append(batch)
        return [
            [float(index + 1), 1.0, 0.5]
            for index, _ in enumerate(batch)
        ]


def test_embedding_cache_reuses_unchanged_terms_and_invalidates_changed_text(
    tmp_path: Path,
) -> None:
    cache_path = tmp_path / "embeddings.json"
    provider = FakeProvider()
    first_documents = [
        RelationDocument(1, "Docker", "Term: Docker"),
        RelationDocument(2, "Linux", "Term: Linux"),
    ]

    first = load_or_generate_embeddings(
        first_documents,
        cache_path=cache_path,
        provider=provider,
        output_dimensionality=3,
    )
    assert first.cache_hits == 0
    assert first.generated == 2
    assert len(provider.calls) == 1

    second_provider = FakeProvider()
    second = load_or_generate_embeddings(
        first_documents,
        cache_path=cache_path,
        provider=second_provider,
        output_dimensionality=3,
    )
    assert second.cache_hits == 2
    assert second.generated == 0
    assert second_provider.calls == []

    changed_documents = [
        RelationDocument(1, "Docker", "Term: Docker\nCore content: changed"),
        RelationDocument(2, "Linux", "Term: Linux"),
    ]
    third_provider = FakeProvider()
    third = load_or_generate_embeddings(
        changed_documents,
        cache_path=cache_path,
        provider=third_provider,
        output_dimensionality=3,
    )
    assert third.cache_hits == 1
    assert third.generated == 1
    assert third_provider.calls == [["Term: Docker\nCore content: changed"]]
