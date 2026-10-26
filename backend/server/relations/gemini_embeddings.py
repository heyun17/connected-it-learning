from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Sequence

from google import genai
from google.genai import types

from server.relations.retrieval import RelationDocument


DEFAULT_MODEL = "gemini-embedding-2"
DEFAULT_DIMENSION = 768
DEFAULT_BATCH_SIZE = 16
SEMANTIC_PREFIX = "task: sentence similarity | query: "


class EmbeddingProvider(Protocol):
    model: str
    output_dimensionality: int

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        ...


@dataclass(frozen=True)
class EmbeddingLoadResult:
    embeddings: dict[int, list[float]]
    cache_hits: int
    generated: int


def relation_text_digest(document: RelationDocument) -> str:
    return hashlib.sha256(document.search_text.encode("utf-8")).hexdigest()


class GeminiEmbeddingProvider:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        output_dimensionality: int = DEFAULT_DIMENSION,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        resolved_api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not resolved_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is required when uncached embeddings must be generated."
            )
        if output_dimensionality < 1:
            raise ValueError("output_dimensionality must be positive.")
        if batch_size < 1:
            raise ValueError("batch_size must be positive.")

        self.model = model
        self.output_dimensionality = output_dimensionality
        self.batch_size = batch_size
        self._client = genai.Client(api_key=resolved_api_key)

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        all_embeddings: list[list[float]] = []

        for start in range(0, len(texts), self.batch_size):
            batch = texts[start:start + self.batch_size]
            contents = [
                types.Content(
                    parts=[
                        types.Part.from_text(
                            text=SEMANTIC_PREFIX + text
                        )
                    ]
                )
                for text in batch
            ]
            response = self._client.models.embed_content(
                model=self.model,
                contents=contents,
                config=types.EmbedContentConfig(
                    output_dimensionality=self.output_dimensionality
                ),
            )
            embeddings = list(response.embeddings or [])
            if len(embeddings) != len(batch):
                raise RuntimeError(
                    "Gemini returned an unexpected embedding count: "
                    f"expected {len(batch)}, got {len(embeddings)}."
                )

            for embedding in embeddings:
                values = list(embedding.values or [])
                if len(values) != self.output_dimensionality:
                    raise RuntimeError(
                        "Gemini returned an unexpected embedding dimension: "
                        f"expected {self.output_dimensionality}, got {len(values)}."
                    )
                all_embeddings.append(values)

        return all_embeddings


def _read_cache(
    path: Path,
    *,
    model: str,
    output_dimensionality: int,
) -> dict[str, object]:
    if not path.exists():
        return {
            "model": model,
            "output_dimensionality": output_dimensionality,
            "entries": {},
        }

    raw = json.loads(path.read_text(encoding="utf-8"))
    if (
        raw.get("model") != model
        or raw.get("output_dimensionality") != output_dimensionality
    ):
        return {
            "model": model,
            "output_dimensionality": output_dimensionality,
            "entries": {},
        }

    entries = raw.get("entries")
    if not isinstance(entries, dict):
        raise ValueError("Embedding cache entries must be a JSON object.")
    return raw


def load_or_generate_embeddings(
    documents: Sequence[RelationDocument],
    *,
    cache_path: Path,
    provider: EmbeddingProvider | None = None,
    model: str = DEFAULT_MODEL,
    output_dimensionality: int = DEFAULT_DIMENSION,
) -> EmbeddingLoadResult:
    cache = _read_cache(
        cache_path,
        model=model,
        output_dimensionality=output_dimensionality,
    )
    raw_entries = cache["entries"]
    assert isinstance(raw_entries, dict)

    embeddings: dict[int, list[float]] = {}
    missing: list[RelationDocument] = []

    for document in documents:
        entry = raw_entries.get(str(document.term_id))
        digest = relation_text_digest(document)

        if isinstance(entry, dict) and entry.get("text_sha256") == digest:
            values = entry.get("values")
            if (
                isinstance(values, list)
                and len(values) == output_dimensionality
                and all(isinstance(value, (int, float)) for value in values)
            ):
                embeddings[document.term_id] = [float(value) for value in values]
                continue

        missing.append(document)

    if missing:
        if provider is None:
            provider = GeminiEmbeddingProvider(
                model=model,
                output_dimensionality=output_dimensionality,
            )

        if provider.model != model:
            raise ValueError(
                f"Provider model mismatch: {provider.model} != {model}"
            )
        if provider.output_dimensionality != output_dimensionality:
            raise ValueError(
                "Provider embedding dimension does not match cache configuration."
            )

        generated_vectors = provider.embed_texts(
            [document.search_text for document in missing]
        )
        if len(generated_vectors) != len(missing):
            raise RuntimeError("Embedding provider returned an unexpected result count.")

        for document, values in zip(missing, generated_vectors, strict=True):
            if len(values) != output_dimensionality:
                raise RuntimeError(
                    f"term_id={document.term_id} embedding dimension mismatch."
                )
            vector = [float(value) for value in values]
            embeddings[document.term_id] = vector
            raw_entries[str(document.term_id)] = {
                "text_sha256": relation_text_digest(document),
                "values": vector,
            }

        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(
            json.dumps(cache, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    return EmbeddingLoadResult(
        embeddings=embeddings,
        cache_hits=len(documents) - len(missing),
        generated=len(missing),
    )
