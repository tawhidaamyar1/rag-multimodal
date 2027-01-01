"""Texte envoyé par le bot pour une réponse structurée."""
import importlib
import sys

import pytest


@pytest.fixture
def bot(monkeypatch):
    pytest.importorskip("telegram")
    monkeypatch.setenv("API_URL", "http://localhost:1")
    monkeypatch.setenv("API_KEY", "cle-de-test")
    sys.modules.pop("bot", None)
    return importlib.import_module("bot")


def test_reponse_avec_sources(bot):
    t = bot.format_answer({"answer": "Surchauffe.", "confidence": "haute", "needs_clarification": False,
                           "citations": [{"source": "fiche_pompe01", "page": 1}] * 2})
    assert t.count("fiche_pompe01 p.1") == 1 and "haute" in t


def test_clarification(bot):
    t = bot.format_answer({"answer": "Ambigu.", "needs_clarification": True, "citations": [],
                           "clarification_question": "CONV-02 ou POMPE-01 ?"})
    assert "CONV-02 ou POMPE-01 ?" in t
