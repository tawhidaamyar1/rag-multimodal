"""Compare sans reranker, reranker de base et versions fine-tunées, sur les faits de test et l'index PGVector réel.

Un chunk est pertinent s'il vient du bon document et contient le texte exact du fait.
Usage : python scripts/eval_reranker.py
        python scripts/eval_reranker.py --versions v1 v2 --data data/rerank/qa \\
            --out results/reranker_report_v2.md
"""
import argparse
import json
import sys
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
    ap.add_argument("--versions", nargs="+", default=["v1"])
    ap.add_argument("--data", default=str(ROOT / "data" / "rerank"))
    ap.add_argument("--out", default=str(ROOT / "results" / "reranker_report.md"))
    args = ap.parse_args()
    for v in args.versions:
        if not (MODELS / f"reranker-{v}").is_dir():
            sys.exit(f"models/reranker-{v} introuvable : lancer train_reranker.py d'abord")

    with open(Path(args.data) / "test.jsonl", encoding="utf-8") as fh:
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
               ("Hybride + reranker de base", BASE_MODEL)]
    configs += [(f"Hybride + reranker fine-tuné ({v})", MODELS / f"reranker-{v}")
                for v in args.versions]
    names = ["Sans reranker", "Base", *args.versions]
    for _, path in configs:
        model = Reranker(path) if path else None
        for t in tests:
            ranked = t["cands"]
            if model:
                s = model.scores(t["question"], [c.passage for c in ranked])
                ranked = [c for _, c in sorted(zip(s, ranked), key=lambda p: -p[0])]
            rels = [relevant(c, t) for c in ranked]
            t.setdefault("ndcg", []).append(ndcg_at_k(rels, 5, t["all"]))
            t.setdefault("mrr", []).append(mrr_at_k(rels, 10))

    def table(rows):
        lines = ["| Configuration | nDCG@5 | MRR@10 |", "|---|---|---|"]
        return lines + [f"| {name} | {mean(t['ndcg'][i] for t in rows):.3f} "
                        f"| {mean(t['mrr'][i] for t in rows):.3f} |"
                        for i, (name, _) in enumerate(configs)]

    facts = list(dict.fromkeys(t["fact"] for t in tests))
    templates = [t for t in tests if t.get("source") != "qa"]
    written = [t for t in tests if t.get("source") == "qa"]
    lines = ["# Évaluation du reranker", "",
             f"Généré par `scripts/eval_reranker.py` le {date.today().isoformat()}.", "",
             f"- {len(tests)} questions de test sur {len(facts)} faits jamais vus à l'entraînement",
             f"- {len(corpus)} chunks dans l'index, {CANDIDATES} candidats reclassés par question",
             f"- Au moins un chunk pertinent parmi les candidats : {recall:.1%} des questions",
             f"- Modèle de base : `{BASE_MODEL}`", ""]
    if written:
        lines += [f"## Questions rédigées ({len(written)})", "", *table(written), "",
                  f"## Questions par gabarits ({len(templates)})", "", *table(templates), "",
                  f"## Ensemble ({len(tests)})", ""]
    lines += table(tests)
    if len(args.versions) > 1:
        lines += ["", "## Comparaison question par question (nDCG@5)", ""]
        a, b = len(configs) - 2, len(configs) - 1
        for title, rows in [("rédigées", written), ("par gabarits", templates)]:
            better = sum(t["ndcg"][b] > t["ndcg"][a] + 1e-9 for t in rows)
            worse = sum(t["ndcg"][b] < t["ndcg"][a] - 1e-9 for t in rows)
            lines.append(f"- Questions {title} : {names[b]} meilleur que {names[a]} sur {better}, "
                         f"moins bon sur {worse}, égal sur {len(rows) - better - worse}")
    lines += ["", "## nDCG@5 par fait de test", "",
              "| Fait | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    for f in facts:
        rows = [t for t in tests if t["fact"] == f]
        lines.append(f"| {f} | " + " | ".join(
            f"{mean(t['ndcg'][i] for t in rows):.3f}" for i in range(len(names))) + " |")
    lines += ["", "## Limites", "",
              "- Les questions n'ont pas été vérifiées par un humain.",
              f"- Les questions d'un même fait se ressemblent : l'échantillon indépendant est de "
              f"{len(facts)} faits, pas de {len(tests)} questions. Un petit écart n'est pas significatif.",
              "- L'intitulé du fait figure dans les questions par gabarits, ce qui favorise la "
              "recherche lexicale."]
    out = Path(args.out)
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print("rapport :", out)


if __name__ == "__main__":
    main()
