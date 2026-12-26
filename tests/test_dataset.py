"""Séparation train/validation/test : aucun fait commun, aucune fuite par les négatifs."""
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_dataset as bd  # noqa: E402

FAITS = bd.load_facts()


@pytest.mark.parametrize("seed", [0, 42, 7])
def test_aucun_fait_commun(seed):
    s = bd.split_facts(FAITS, seed)
    ids = {k: {f["id"] for f in v} for k, v in s.items()}
    assert not ids["train"] & ids["test"]
    assert not ids["train"] & ids["val"]
    assert not ids["val"] & ids["test"]
    assert set().union(*ids.values()) == {f["id"] for f in FAITS}
    textes = {k: {f["text"] for f in v} for k, v in s.items()}
    assert not textes["train"] & textes["test"]


def test_faits_de_test_absents_des_paires():
    s = bd.split_facts(FAITS)
    paires = bd.make_pairs(s["train"], s["train"], 400, random.Random(0))
    interdits = {f["id"] for f in s["test"] + s["val"]}
    assert len(paires) == 400
    assert not interdits & {p["passage_fact"] for p in paires}
    assert not interdits & {p["question_fact"] for p in paires}


def test_labels_coherents():
    s = bd.split_facts(FAITS)
    for p in bd.make_pairs(s["train"], s["train"], 200, random.Random(0)):
        assert p["label"] == int(p["question_fact"] == p["passage_fact"])


def test_gabarits_de_test_distincts():
    for f in FAITS:
        assert not set(bd.questions(f)) & set(bd.questions(f, test=True))


# ------------------------------------------------------------ option --qa
QA = bd.load_qa(bd.QA_FILE, FAITS)


def noeuds():
    """Imite l'index réel : un noeud par page (tous les faits) et un par tableau."""
    par_doc, par_section = {}, {}
    for f in FAITS:
        par_doc.setdefault(f["doc"], []).append(f"{f['label']} \n{f['text']}")
        par_section.setdefault((f["doc"], f["section"]), []).append(f"{f['label']} | {f['text']}")
    return ([(d, "\n".join(v)) for d, v in par_doc.items()]
            + [(d, "\n".join(v)) for (d, _), v in par_section.items()])


def test_qa_couvre_tous_les_faits():
    assert len(QA) >= 60
    assert {q["fact"] for q in QA} == {f["id"] for f in FAITS}
    assert all(q["question"].strip() and q["answer"].strip() for q in QA)


def test_qa_aucun_fait_de_test_dans_les_passages():
    s = bd.split_facts(FAITS)
    train = [q for q in QA if q["fact"] in {f["id"] for f in s["train"]}]
    paires = bd.make_qa_pairs(train, FAITS, s["val"] + s["test"], noeuds(), random.Random(0))
    assert {p["question_fact"] for p in paires} == {f["id"] for f in s["train"]}
    for f in s["val"] + s["test"]:
        assert not any(f["text"] in bd.squash(p["passage"]) for p in paires), f["id"]


def test_qa_label_correspond_au_contenu():
    textes = {f["id"]: f["text"] for f in FAITS}
    for p in bd.make_qa_pairs(QA, FAITS, [], noeuds(), random.Random(0)):
        assert p["label"] == int(textes[p["question_fact"]] in bd.squash(p["passage"]))


def test_redact_supporte_les_retours_a_la_ligne():
    f = {"label": "Roulements des rouleaux", "text": "Graisser toutes les 500 heures."}
    texte = "Avant\nRoulements des\nrouleaux | Graisser toutes\nles 500 heures.\nAprès"
    assert bd.redact(texte, [f]) == "Avant\nAprès"
