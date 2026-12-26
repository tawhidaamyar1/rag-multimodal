"""Compare 3 configurations sur les faits de test et l'index PGVector réel.

Un chunk est pertinent s'il vient du bon document et contient le texte exact du fait.
Usage : python scripts/eval_reranker.py [--version v1]
"""
import argparse
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from metrics import mean, mrr_at_k, ndcg_at_k  # noqa: E402
from reranker import BASE_MODEL, MODELS, Reranker  # noqa: E402
from retrieval import connect, embed, hybrid_search, load_index  # noqa: E402

CANDIDATES = 10


def squash(text):
    return " ".join(text.split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    args = ap.parse_args()
    tuned = MODELS / f"reranker-{args.version}"
    if not tuned.is_dir():
        sys.exit(f"{tuned} introuvable : lancer train_reranker.py d'abord")

    with open(ROOT / "data" / "rerank" / "test.jsonl", encoding="utf-8") as fh:
        tests = [json.loads(line) for line in fh]
    conn = connect()
    corpus = list(load_index(conn)["chunks"].values())
    conn.close()

    def relevant(chunk, t):
        return int(chunk.doc == t["doc"] and squash(t["text"]) in squash(chunk.text))

    for t in tests:
        t["all"] = [relevant(c, t) for c in corpus]
        if not any(t["all"]):
            sys.exit(f"fait absent de l'index : {t['fact']}")
        t["cands"] = hybrid_search(t["question"], k=CANDIDATES, vector=embed(t["question"]))
    recall = mean(any(relevant(c, t) for c in t["cands"]) for t in tests)
    print(f"{len(tests)} questions, {len(corpus)} chunks, candidats prêts", flush=True)

    configs = [("Hybride (vectoriel + BM25), sans reranker", None),
               ("Hybride + reranker de base", BASE_MODEL),
               (f"Hybride + reranker fine-tuné ({args.version})", tuned)]
    results, per_fact = [], defaultdict(list)
    for name, path in configs:
        model = Reranker(path) if path else None
        scores = defaultdict(list)
        for t in tests:
            ranked = t["cands"]
            if model:
                s = model.scores(t["question"], [c.passage for c in ranked])
                ranked = [c for _, c in sorted(zip(s, ranked), key=lambda p: -p[0])]
            rels = [relevant(c, t) for c in ranked]
            scores[t["fact"]].append((ndcg_at_k(rels, 5, t["all"]), mrr_at_k(rels, 10)))
        flat = [x for v in scores.values() for x in v]
        results.append((name, mean(x[0] for x in flat), mean(x[1] for x in flat)))
        for fact, v in scores.items():
            per_fact[fact].append(mean(x[0] for x in v))
        print(f"{name} : nDCG@5={results[-1][1]:.3f} MRR@10={results[-1][2]:.3f}", flush=True)

    lines = ["# Évaluation du reranker", "",
             f"Généré par `scripts/eval_reranker.py` le {date.today().isoformat()}.", "",
             f"- {len(tests)} questions de test sur {len(per_fact)} faits jamais vus à l'entraînement",
             f"- {len(corpus)} chunks dans l'index, {CANDIDATES} candidats reclassés par question",
             f"- Au moins un chunk pertinent parmi les candidats : {recall:.1%} des questions",
             f"- Modèle de base : `{BASE_MODEL}`", "",
             "| Configuration | nDCG@5 | MRR@10 |", "|---|---|---|"]
    lines += [f"| {n} | {a:.3f} | {b:.3f} |" for n, a, b in results]
    lines += ["", "## nDCG@5 par fait de test", "",
              "| Fait | Sans reranker | Base | Fine-tuné |", "|---|---|---|---|"]
    lines += [f"| {f} | " + " | ".join(f"{x:.3f}" for x in v) + " |" for f, v in per_fact.items()]
    lines += ["", "## Limites", "",
              "- Les questions sont générées par gabarits et n'ont pas été vérifiées par un humain.",
              f"- Les questions d'un même fait se ressemblent : l'échantillon indépendant est de "
              f"{len(per_fact)} faits, pas de {len(tests)} questions. Un petit écart n'est pas significatif.",
              "- L'intitulé du fait figure dans la question, ce qui favorise la recherche lexicale."]
    out = ROOT / "results" / "reranker_report.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("rapport :", out)


if __name__ == "__main__":
    main()
