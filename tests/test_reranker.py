"""Choix de la version du reranker (sans charger de modèle)."""
import pytest

import reranker


def test_v2_par_defaut(monkeypatch):
    monkeypatch.delenv("RERANKER_VERSION", raising=False)
    assert reranker.resolve_version() == "v2"
    monkeypatch.setenv("RERANKER_VERSION", "")
    assert reranker.resolve_version() == "v2"


@pytest.mark.parametrize("version", ["base", "v1", "v2"])
def test_variable_environnement(monkeypatch, version):
    monkeypatch.setenv("RERANKER_VERSION", version)
    assert reranker.resolve_version() == version


def test_version_invalide(monkeypatch):
    monkeypatch.setenv("RERANKER_VERSION", "v9")
    with pytest.raises(ValueError, match="base, v1, v2"):
        reranker.resolve_version()


def test_chemin_et_repli(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(reranker, "MODELS", tmp_path)
    (tmp_path / "reranker-v2").mkdir()
    assert reranker.model_path("v2") == tmp_path / "reranker-v2"
    assert reranker.model_path("base") == reranker.BASE_MODEL
    assert reranker.model_path("v1") == reranker.BASE_MODEL
    assert "v1 introuvable" in caplog.text
