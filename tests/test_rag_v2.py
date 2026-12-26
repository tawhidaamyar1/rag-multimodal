"""RAG v2 sans modèle ni base : garde-fou, clarification, citations, fusion."""
import pytest

import rag_v2
import retrieval
from retrieval import Chunk
from schemas import LLMAnswer


def chunk(doc, cosine=0.7):
    return Chunk("id-" + doc, "Voyant orange | texte", 1, "table",
                 f"data/maintenance\\{doc}.pdf", cosine)


@pytest.fixture
def faux(monkeypatch):
    def installer(classes, sortie=None):
        monkeypatch.setattr(rag_v2, "hybrid_search", lambda q: [c for c, _ in classes])
        monkeypatch.setattr(rag_v2, "rerank", lambda q, c: classes)

        def generer(q, ranked):
            assert sortie is not None, "le LLM ne devait pas être appelé"
            return sortie
        monkeypatch.setattr(rag_v2, "generate", generer)
    return installer


def test_rien_de_pertinent(faux):
    faux([(chunk("fiche_pompe01", cosine=0.2), 0.9)])
    r = rag_v2.answer_structured("Recette du couscous ?")
    assert r.answer == rag_v2.NO_INFO and r.confidence == "faible" and not r.citations


def test_clarification_si_equipement_ambigu(faux):
    faux([(chunk("fiche_pompe01"), 0.9), (chunk("fiche_conv02"), 0.8)])
    r = rag_v2.answer_structured("Voyant orange allumé, que faire ?")
    assert r.needs_clarification
    assert "CONV-02 ou POMPE-01" in r.clarification_question


def test_pas_de_clarification_si_equipement_cite(faux):
    faux([(chunk("fiche_pompe01"), 0.9), (chunk("fiche_conv02"), 0.8)],
         LLMAnswer(answer="Surchauffe.", passages=["P1"]))
    r = rag_v2.answer_structured("Voyant orange sur pompe 01 ?")
    assert not r.needs_clarification
    assert r.confidence == "haute"
    assert [c.source for c in r.citations] == ["fiche_pompe01"]


def test_citation_inventee_ignoree(faux):
    faux([(chunk("fiche_pompe01"), 0.9)], LLMAnswer(answer="Surchauffe.", passages=["P7", "P0", "3"]))
    r = rag_v2.answer_structured("Voyant orange POMPE-01")
    assert r.citations == [] and r.confidence == "faible"


def test_tokenize_normalise_les_codes():
    for texte in ["POMPE-01", "pompe 01", "[fiche pompe01]"]:
        assert "pompe01" in retrieval.tokenize(texte)


def test_rrf():
    assert retrieval.rrf([["a", "b"], ["b", "c"]])[0] == "b"


def test_passages_faibles_non_transmis_au_llm(faux, monkeypatch):
    classes = [(chunk("fiche_pompe01"), 0.9), (chunk("procedure_securite"), 0.05)]
    faux(classes)
    recus = []

    def generer(question, ranked):
        recus.extend(c.doc for c, _ in ranked)
        return LLMAnswer(answer="Surchauffe.", passages=["P1", "P2"])
    monkeypatch.setattr(rag_v2, "generate", generer)
    r = rag_v2.answer_structured("Voyant orange POMPE-01")
    assert recus == ["fiche_pompe01"]
    assert [c.source for c in r.citations] == ["fiche_pompe01"]
