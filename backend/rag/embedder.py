import os

_model = None


def _get_model():
    global _model
    if _model is None:
        # fastembed runs the same all-MiniLM-L6-v2 model (384 dimensions) through ONNX.
        # It is a small install (no PyTorch), so it fits on free hosting.
        from fastembed import TextEmbedding
        _model = TextEmbedding(
            "sentence-transformers/all-MiniLM-L6-v2",
            cache_dir=os.getenv("FASTEMBED_CACHE_PATH") or None,
        )
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    return [vector.tolist() for vector in _get_model().embed(texts)]
