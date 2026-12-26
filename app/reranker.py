"""Reranker cross-encoder : modèle de base ou version fine-tunée (models/reranker-<version>)."""
import logging
import os
from functools import lru_cache
from pathlib import Path

BASE_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
MODELS = Path(__file__).resolve().parent.parent / "models"
MAX_LENGTH = 512
VERSIONS = ("base", "v1", "v2")
DEFAULT_VERSION = "v2"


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


def resolve_version(version=None):
    """Version demandée : argument, sinon RERANKER_VERSION, sinon v2."""
    version = version or os.getenv("RERANKER_VERSION") or DEFAULT_VERSION
    if version not in VERSIONS:
        raise ValueError(f"RERANKER_VERSION={version!r} invalide, valeurs : {', '.join(VERSIONS)}")
    return version


def model_path(version):
    """Chemin du modèle. Retombe sur le modèle de base si la version n'est pas entraînée ici
    (models/ n'est pas versionné), avec un avertissement dans le journal."""
    if version == "base":
        return BASE_MODEL
    path = MODELS / f"reranker-{version}"
    if path.is_dir():
        return path
    logging.warning(f"RERANKER {version} introuvable dans {MODELS}, modèle de base utilisé")
    return BASE_MODEL


@lru_cache(maxsize=2)
def _load(version):
    path = model_path(version)
    logging.info(f"RERANKER version={version} modele={path}")
    return Reranker(path)


def get_reranker(version=None):
    return _load(resolve_version(version))


def rerank(question, chunks, top_k=5, reranker=None):
    """Retourne [(chunk, score)] trié par score décroissant."""
    reranker = reranker or get_reranker()
    scores = reranker.scores(question, [c.passage for c in chunks])
    return sorted(zip(chunks, scores), key=lambda p: -p[1])[:top_k]
