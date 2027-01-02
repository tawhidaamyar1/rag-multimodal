# Expérience v3 : ajout d'un vrai manuel constructeur

Généré par `scripts/exp_v3.py` le 2027-01-02. Index : 182 chunks, 10 candidats reclassés.

## Manuel Summit (pages jamais vues) : 48 questions, 16 faits

Passage correct parmi les 10 candidats : 47/48 questions.

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Sans reranker | 0.739 | 0.750 |
| Base | 0.815 | 0.852 |
| v1 | 0.827 | 0.850 |
| v2 | 0.826 | 0.859 |
| v3 | 0.832 | 0.843 |

v3 - Base (nDCG@5) : +0.017, intervalle à 95 % [-0.030 ; +0.086] ; v3 meilleure sur 6, moins bonne sur 7, égale sur 35.

v3 - v2 (nDCG@5) : +0.006, intervalle à 95 % [-0.039 ; +0.072] ; v3 meilleure sur 5, moins bonne sur 6, égale sur 37.

## Fiches, questions rédigées : 18 questions, 6 faits

Passage correct parmi les 10 candidats : 18/18 questions.

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Sans reranker | 0.848 | 0.877 |
| Base | 0.874 | 0.861 |
| v1 | 0.792 | 0.826 |
| v2 | 0.837 | 0.847 |
| v3 | 0.864 | 0.875 |

v3 - Base (nDCG@5) : -0.010, intervalle à 95 % [-0.095 ; +0.080] ; v3 meilleure sur 2, moins bonne sur 6, égale sur 10.

v3 - v2 (nDCG@5) : +0.027, intervalle à 95 % [-0.007 ; +0.089] ; v3 meilleure sur 2, moins bonne sur 2, égale sur 14.

## Fiches, questions par gabarits : 60 questions, 6 faits

Passage correct parmi les 10 candidats : 60/60 questions.

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Sans reranker | 0.974 | 0.967 |
| Base | 0.974 | 0.992 |
| v1 | 0.988 | 0.992 |
| v2 | 0.993 | 0.992 |
| v3 | 1.000 | 1.000 |

v3 - Base (nDCG@5) : +0.026, intervalle à 95 % [+0.001 ; +0.067] ; v3 meilleure sur 10, moins bonne sur 0, égale sur 50.

v3 - v2 (nDCG@5) : +0.007, intervalle à 95 % [+0.000 ; +0.021] ; v3 meilleure sur 2, moins bonne sur 0, égale sur 58.

## Limites

- Questions rédigées avec l'aide d'une IA à partir du manuel, non relues par un technicien.
- Un seul manuel, une seule séparation et une seule graine aléatoire.
- Un passage qui répond sans contenir la phrase de référence est compté comme non pertinent.
