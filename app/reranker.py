"""Reranker cross-encoder : modèle de base ou version fine-tunée (models/reranker-<version>)."""
import os
from functools import lru_cache
from pathlib import Path

BASE_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
MODELS = Path(__file__).resolve().parent.parent / "models"
MAX_LENGTH = 512


class Reranker:
    def __init__(self, path):
        import torch
        from sentence_transformers import CrossEncoder
        self.sigmoid = torch.nn.Sigmoid()
        self.model = CrossEncoder(str(path), max_length=MAX_LENGTH, device="cpu",
                                  model_kwargs={"dtype": torch.float32})

    def scores(self, question, passages):
        """Scores entre 0 et 1, dans l'ordre des passages."""
        if not passages:
            return []
        out = self.model.predict([(question, p) for p in passages], batch_size=16,
                                 activation_fn=self.sigmoid, show_progress_bar=False)
        return [float(s) for s in out]


@lru_cache(maxsize=2)
def get_reranker(version=None):
    """version : 'base', 'v1'... Par défaut RERANKER_VERSION, sinon v1.
    Retombe sur le modèle de base si la version fine-tunée n'existe pas."""
    version = version or os.getenv("RERANKER_VERSION", "v1")
    path = MODELS / f"reranker-{version}"
    if version != "base" and path.is_dir():
        return Reranker(path)
    return Reranker(BASE_MODEL)


def rerank(question, chunks, top_k=5, reranker=None):
    """Retourne [(chunk, score)] trié par score décroissant."""
    reranker = reranker or get_reranker()
    scores = reranker.scores(question, [c.passage for c in chunks])
    return sorted(zip(chunks, scores), key=lambda p: -p[1])[:top_k]
