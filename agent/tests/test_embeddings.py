import numpy as np

from agent.embeddings import _normalise


def test_vectors_are_unit_length() -> None:
    """Cosine similarity is a dot product only if the vectors are normalised."""
    vector = _normalise(np.array([3.0, 4.0], dtype=np.float32))
    assert abs(float(np.linalg.norm(vector)) - 1.0) < 1e-5


def test_a_zero_vector_does_not_divide_by_zero() -> None:
    assert float(np.linalg.norm(_normalise(np.zeros(4, dtype=np.float32)))) == 0.0
