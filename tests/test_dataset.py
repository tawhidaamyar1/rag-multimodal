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
