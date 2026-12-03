"""Sentence embeddings from the local model, for search by meaning."""

from __future__ import annotations

import os

import numpy as np
import openai

EMBED_MODEL = os.environ.get("JANA_EMBED_MODEL", "nomic-embed-text")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")


def embed(texts: list[str], model: str = EMBED_MODEL) -> list[np.ndarray] | None:
    """Unit-length vectors, or None when the embedding model is unavailable."""
    if not texts:
        return []
    client = openai.OpenAI(
        base_url=f"{OLLAMA_URL}/v1", api_key="ollama", timeout=120, max_retries=0
    )
    # Only an unreachable server means "unavailable". Any other error, such as a model
    # that was never pulled, is a fault to fix and is raised.
    try:
        response = client.embeddings.create(model=model, input=texts)
    except openai.APIConnectionError:
        return None
    return [_normalise(np.asarray(item.embedding, dtype=np.float32)) for item in response.data]


def _normalise(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm else vector
