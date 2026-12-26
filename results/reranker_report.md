# Évaluation du reranker

Généré par `scripts/eval_reranker.py` le 2026-12-26.

- 60 questions de test sur 6 faits jamais vus à l'entraînement
- 42 chunks dans l'index, 10 candidats reclassés par question
- Au moins un chunk pertinent parmi les candidats : 100.0% des questions
- Modèle de base : `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Hybride (vectoriel + BM25), sans reranker | 0.993 | 0.992 |
| Hybride + reranker de base | 0.990 | 1.000 |
| Hybride + reranker fine-tuné (v1) | 0.997 | 1.000 |

## nDCG@5 par fait de test

| Fait | Sans reranker | Base | Fine-tuné |
|---|---|---|---|
| fiche_pompe01/Voyants/Voyant rouge | 1.000 | 1.000 | 1.000 |
| fiche_pompe01/Voyants/Voyant orange | 1.000 | 1.000 | 1.000 |
| fiche_conv02/Pannes courantes/Patinage de la bande | 1.000 | 0.976 | 1.000 |
| fiche_conv02/Voyants/Voyant orange | 0.957 | 1.000 | 1.000 |
| procedure_securite/Signalement/Ticket | 1.000 | 1.000 | 1.000 |
| procedure_securite/Équipements de protection/Lunettes | 1.000 | 0.964 | 0.984 |

## Limites

- Les questions sont générées par gabarits et n'ont pas été vérifiées par un humain.
- Les questions d'un même fait se ressemblent : l'échantillon indépendant est de 6 faits, pas de 60 questions. Un petit écart n'est pas significatif.
- L'intitulé du fait figure dans la question, ce qui favorise la recherche lexicale.
