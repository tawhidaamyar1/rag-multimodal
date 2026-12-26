"""Tests de nDCG@k et MRR@k sur des valeurs calculées à la main."""
import math

import pytest

from metrics import mean, mrr_at_k, ndcg_at_k


def test_ndcg_parfait_et_nul():
    assert ndcg_at_k([1, 1, 0], 5) == 1
    assert ndcg_at_k([0, 0, 0], 5) == 0
    assert ndcg_at_k([], 5) == 0


def test_ndcg_valeur_connue():
    assert ndcg_at_k([0, 1], 5) == pytest.approx(1 / math.log2(3))


def test_ndcg_ignore_au_dela_de_k():
    assert ndcg_at_k([0, 0, 1], 2) == 0


def test_ndcg_penalise_les_pertinents_non_retrouves():
    attendu = 1 / (1 + 1 / math.log2(3))
    assert ndcg_at_k([1, 0], 5, all_rels=[1, 0, 1]) == pytest.approx(attendu)


def test_mrr():
    assert mrr_at_k([1, 1], 10) == 1
    assert mrr_at_k([0, 0, 1], 10) == pytest.approx(1 / 3)
    assert mrr_at_k([0, 0, 1], 2) == 0
    assert mrr_at_k([], 10) == 0


def test_mean():
    assert mean([1, 0]) == 0.5
    assert mean([]) == 0
