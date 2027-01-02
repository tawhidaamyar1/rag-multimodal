"""Expérience v3 : reranker entraîné aussi sur un vrai manuel constructeur (pompe Summit).

Ne modifie ni l'application, ni l'index PGVector, ni les versions v1 et v2.
    $env:PYTHONPATH="app"
    python scripts/exp_v3.py data                                             # paires + questions de test
    python scripts/train_reranker.py --version v3 --data data/rerank/v3
    python scripts/exp_v3.py eval                                             # results/reranker_report_v3.md

Les questions (data/qa/qa_summit.json) ont été rédigées avec l'aide d'une IA. Chaque fait est relié à
une phrase exacte du manuel (« ancre »). La séparation se fait par groupe de pages : aucun passage
des pages de test ou de validation n'apparaît à l'entraînement, ni en positif ni en négatif.
"""
import ctypes
import gc
import json
import random
import re
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from metrics import mean, mrr_at_k, ndcg_at_k  # noqa: E402
from reranker import BASE_MODEL, MODELS, Reranker  # noqa: E402
from retrieval import connect, embed, hybrid_search, load_index  # noqa: E402

DOC = "manuel_pompe_summit"
OLD, OUT = ROOT / "data/rerank/qa", ROOT / "data/rerank/v3"
SEED, HARD, EASY = 42, 3, 1


def norm(text):
    text = re.sub(r"[\uf000-\uf8ff|]", " ", text.replace("’", "'"))
    return " ".join(text.split()).lower()


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def write(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def corpus():
    conn = connect()
    try:
        return list(load_index(conn)["chunks"].values())
    finally:
        conn.close()


def load_facts(chunks):
    facts = json.loads((ROOT / "data/qa/qa_summit.json").read_text(encoding="utf-8"))
    for f in facts:
        f["nodes"] = [c for c in chunks if c.doc == DOC and any(norm(a) in norm(c.text) for a in f["anchors"])]
        f["pages"] = {c.page for c in f["nodes"]}
        if not f["nodes"]:
            sys.exit(f"ancre introuvable dans le manuel : {f['id']}")
    return facts


def split(facts):
    """Faits partageant une page : même groupe. Groupes tirés au hasard (60 / 15 / 25 %)."""
    groups = []
    for f in facts:
        hit = [g for g in groups if g["pages"] & f["pages"]]
        new = {"pages": set(f["pages"]), "facts": [f]}
        for g in hit:
            new["pages"] |= g["pages"]
            new["facts"] += g["facts"]
            groups.remove(g)
        groups.append(new)
    random.Random(SEED).shuffle(groups)
    parts, n = {"test": [], "val": [], "train": []}, len(facts)
    for g in groups:
        name = ("test" if sum(len(x["facts"]) for x in parts["test"]) < .25 * n else
                "val" if sum(len(x["facts"]) for x in parts["val"]) < .15 * n else "train")
        parts[name].append(g)
    return parts


def pairs(groups, allowed, rng):
    rows = []
    for f in (f for g in groups for f in g["facts"]):
        pos = {c.node_id for c in f["nodes"]}
        # Même page écartée des négatifs : elle peut répondre en partie
        pool = [c for c in allowed if c.node_id not in pos and c.page not in f["pages"]]
        ids = {c.node_id for c in pool}
        for q in f["questions"]:
            near = [c for c in hybrid_search(q, k=40, pool=60) if c.node_id in ids][:HARD]
            rest = [c for c in pool if c.node_id not in {x.node_id for x in near}]
            for c, label in ([(c, 1) for c in f["nodes"]]
                             + [(c, 0) for c in near + rng.sample(rest, EASY)]):
                rows.append({"question": q, "passage": c.passage, "label": label,
                             "question_fact": f["id"], "source": "qa", "node": c.node_id})
    return rows


def build():
    chunks = corpus()
    facts = load_facts(chunks)
    parts = split(facts)
    pages = {k: {p for g in v for p in g["pages"]} for k, v in parts.items()}
    summit = [c for c in chunks if c.doc == DOC]
    rng = random.Random(SEED)
    train = pairs(parts["train"], [c for c in summit if c.page not in pages["test"] | pages["val"]], rng)
    val = pairs(parts["val"], [c for c in summit if c.page not in pages["test"]], rng)
    page_of = {c.node_id: c.page for c in summit}
    leak = {page_of[r["node"]] for r in train} & (pages["test"] | pages["val"])
    leak |= {page_of[r["node"]] for r in val} & pages["test"]
    if leak:
        sys.exit(f"fuite : pages {leak}")
    test = [{"question": q, "fact": f["id"], "nodes": [c.node_id for c in f["nodes"]]}
            for g in parts["test"] for f in g["facts"] for q in f["questions"]]
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT / "train.jsonl", read(OLD / "train.jsonl") + train)
    write(OUT / "val.jsonl", read(OLD / "val.jsonl") + val)
    write(OUT / "test.jsonl", test)
    for k, v in parts.items():
        n = sum(len(g["facts"]) for g in v)
        print(f"{k} : {n} faits, {3 * n} questions, pages {sorted(pages[k])}")
    print(f"paires Summit : train={len(train)} (dont {sum(r['label'] for r in train)} positives), val={len(val)}")


def evaluate():
    chunks = corpus()
    tests = [{**t, "set": "summit", "rel": set(t["nodes"])} for t in read(OUT / "test.jsonl")]
    for t in read(OLD / "test.jsonl"):
        rel = {c.node_id for c in chunks if c.doc == t["doc"] and norm(t["text"]) in norm(c.text)}
        tests.append({**t, "set": "redigees" if t.get("source") == "qa" else "gabarits", "rel": rel})
    for t in tests:
        t["cands"] = hybrid_search(t["question"], k=10, vector=embed(t["question"]))
        t["all"] = [int(c.node_id in t["rel"]) for c in chunks]
        t["found"] = any(c.node_id in t["rel"] for c in t["cands"])
    print("candidats prêts", flush=True)
    import rag                       # BGE-M3 n'est plus utile : on libère la mémoire
    rag.Settings._embed_model = rag.retriever._embed_model = rag.index._embed_model = None
    gc.collect()
    names = ["Sans reranker", "Base", "v1", "v2", "v3"]
    for n in names:
        t0, model, flat = time.time(), None, []
        saved = OUT / f"scores_{n}.json"  # reprise après interruption
        key = [[t["question"]] + [c.node_id for c in t["cands"]] for t in tests]
        if saved.exists() and (old := json.loads(saved.read_text(encoding="utf-8")))["key"] == key:
            model, flat = True, old["scores"]
        elif n != "Sans reranker":
            model = Reranker(BASE_MODEL if n == "Base" else MODELS / f"reranker-{n}")
            # Toutes les paires ensemble : triées par longueur, donc moins de remplissage
            flat = model.model.predict([(t["question"], c.passage) for t in tests for c in t["cands"]],
                                       batch_size=16, activation_fn=model.sigmoid, show_progress_bar=False).tolist()
            saved.write_text(json.dumps({"key": key, "scores": flat}), encoding="utf-8")
        pos = 0
        for t in tests:
            ranked = t["cands"]
            if model:
                s, pos = flat[pos:pos + len(ranked)], pos + len(ranked)
                ranked = [c for _, c in sorted(zip(s, ranked), key=lambda p: -p[0])]
            rels = [int(c.node_id in t["rel"]) for c in ranked]
            t[n] = ndcg_at_k(rels, 5, t["all"]), mrr_at_k(rels, 10)
        print(n, f"{time.time() - t0:.0f}s", flush=True)
    titles = {"summit": "Manuel Summit (pages jamais vues)", "redigees": "Fiches, questions rédigées",
              "gabarits": "Fiches, questions par gabarits"}
    lines = ["# Expérience v3 : ajout d'un vrai manuel constructeur", "",
             f"Généré par `scripts/exp_v3.py` le {date.today().isoformat()}. Index : {len(chunks)} chunks, "
             "10 candidats reclassés."]
    for key, title in titles.items():
        rows = [t for t in tests if t["set"] == key]
        facts = {t["fact"] for t in rows}
        lines += ["", f"## {title} : {len(rows)} questions, {len(facts)} faits", "",
                  f"Passage correct parmi les 10 candidats : {sum(t['found'] for t in rows)}/{len(rows)} questions.", "",
                  "| Configuration | nDCG@5 | MRR@10 |", "|---|---|---|"]
        lines += [f"| {n} | {mean(t[n][0] for t in rows):.3f} | {mean(t[n][1] for t in rows):.3f} |" for n in names]
        # Bootstrap par fait : les questions d'un même fait ne sont pas indépendantes
        rng, ids = random.Random(SEED), sorted(facts)
        by = {f: [t for t in rows if t["fact"] == f] for f in ids}
        for a in ("Base", "v2"):
            d = {f: [t["v3"][0] - t[a][0] for t in by[f]] for f in ids}
            boot = sorted(mean(x for f in rng.choices(ids, k=len(ids)) for x in d[f]) for _ in range(4000))
            allv = [x for f in ids for x in d[f]]
            lines += ["", f"v3 - {a} (nDCG@5) : {mean(allv):+.3f}, intervalle à 95 % [{boot[100]:+.3f} ; {boot[3899]:+.3f}] ; "
                      f"v3 meilleure sur {sum(x > 1e-9 for x in allv)}, moins bonne sur "
                      f"{sum(x < -1e-9 for x in allv)}, égale sur {sum(abs(x) <= 1e-9 for x in allv)}."]
    lines += ["", "## Limites", "",
              "- Questions rédigées avec l'aide d'une IA à partir du manuel, non relues par un technicien.",
              "- Un seul manuel, une seule séparation et une seule graine aléatoire.",
              "- Un passage qui répond sans contenir la phrase de référence est compté comme non pertinent."]
    (ROOT / "results/reranker_report_v3.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    if sys.platform == "win32":      # empêche la mise en veille pendant le calcul
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    {"data": build, "eval": evaluate}[sys.argv[1]]()
