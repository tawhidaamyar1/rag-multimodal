# Évaluation du reranker

Généré par `scripts/eval_reranker.py` le 2026-12-26.

- 78 questions de test sur 6 faits jamais vus à l'entraînement
- 42 chunks dans l'index, 10 candidats reclassés par question
- Au moins un chunk pertinent parmi les candidats : 100.0% des questions
- Modèle de base : `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`

## Questions rédigées (18)

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Hybride (vectoriel + BM25), sans reranker | 0.833 | 0.840 |
| Hybride + reranker de base | 0.966 | 0.944 |
| Hybride + reranker fine-tuné (v1) | 0.897 | 0.944 |
| Hybride + reranker fine-tuné (v2) | 0.933 | 0.944 |

## Questions par gabarits (60)

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Hybride (vectoriel + BM25), sans reranker | 0.993 | 0.992 |
| Hybride + reranker de base | 0.990 | 1.000 |
| Hybride + reranker fine-tuné (v1) | 0.997 | 1.000 |
| Hybride + reranker fine-tuné (v2) | 0.999 | 1.000 |

## Ensemble (78)

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Hybride (vectoriel + BM25), sans reranker | 0.956 | 0.957 |
| Hybride + reranker de base | 0.984 | 0.987 |
| Hybride + reranker fine-tuné (v1) | 0.974 | 0.987 |
| Hybride + reranker fine-tuné (v2) | 0.984 | 0.987 |

## Comparaison question par question (nDCG@5)

- Questions rédigées : v2 meilleur que v1 sur 5, moins bon sur 1, égal sur 12
- Questions par gabarits : v2 meilleur que v1 sur 2, moins bon sur 1, égal sur 57

## nDCG@5 par fait de test

| Fait | Sans reranker | Base | v1 | v2 |
|---|---|---|---|---|
| fiche_pompe01/Voyants/Voyant rouge | 1.000 | 1.000 | 0.991 | 1.000 |
| fiche_pompe01/Voyants/Voyant orange | 1.000 | 1.000 | 1.000 | 1.000 |
| fiche_conv02/Pannes courantes/Patinage de la bande | 0.953 | 0.981 | 0.970 | 0.994 |
| fiche_conv02/Voyants/Voyant orange | 0.958 | 0.976 | 0.973 | 0.970 |
| procedure_securite/Signalement/Ticket | 0.941 | 0.976 | 0.953 | 0.953 |
| procedure_securite/Équipements de protection/Lunettes | 0.885 | 0.972 | 0.959 | 0.984 |

## Limites

- Les questions n'ont pas été vérifiées par un humain.
- Les questions d'un même fait se ressemblent : l'échantillon indépendant est de 6 faits, pas de 78 questions. Un petit écart n'est pas significatif.
- L'intitulé du fait figure dans les questions par gabarits, ce qui favorise la recherche lexicale.
