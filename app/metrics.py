"""Métriques de classement : nDCG@k et MRR@k (pertinences dans l'ordre du classement)."""
import math


def dcg_at_k(rels, k):
    return sum((2 ** r - 1) / math.log2(i + 2) for i, r in enumerate(rels[:k]))


def ndcg_at_k(rels, k, all_rels=None):
    """all_rels : pertinences de TOUT le corpus. Sans lui, un passage pertinent
    absent du classement ne serait pas pénalisé."""
    ideal = dcg_at_k(sorted(rels if all_rels is None else all_rels, reverse=True), k)
    return dcg_at_k(rels, k) / ideal if ideal else 0.0


def mrr_at_k(rels, k):
    return next((1 / (i + 1) for i, r in enumerate(rels[:k]) if r > 0), 0.0)


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0.0
