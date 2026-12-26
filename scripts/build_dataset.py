"""Construit le jeu de données du reranker à partir des faits de scripts/make_corpus.py.

La séparation se fait PAR FAIT (et non par question) : aucun fait de test n'apparaît à
l'entraînement, ni comme passage positif, ni comme passage négatif. Les questions de test
utilisent en plus des gabarits jamais vus à l'entraînement.

Usage : python scripts/build_dataset.py --n 1200   (n = nombre de paires d'entraînement)
        python scripts/build_dataset.py --n 1200 --qa data/qa/qa_maintenance.json

Avec --qa, les questions rédigées suivent la même séparation par fait. Leurs passages sont les
noeuds PGVector réels. Un noeud contient souvent plusieurs faits : à l'entraînement, le texte des
faits de validation et de test en est retiré, sinon ces faits seraient vus par le modèle.
Les fichiers vont alors dans data/rerank/qa/ et ceux de la v1 restent intacts.
"""
import argparse
import ast
import csv
import json
import random
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from retrieval import format_passage  # noqa: E402

OUT = ROOT / "data" / "rerank"
QA_FILE = ROOT / "data" / "qa" / "qa_maintenance.json"
NEG = 3                 # négatifs par question
TEST_PER_FACT = 10

EQUIPMENT = {"fiche_pompe01": ["POMPE-01", "la pompe POMPE-01", "pompe 01"],
             "fiche_conv02": ["CONV-02", "le convoyeur CONV-02", "conv 02"],
             "procedure_securite": [""]}
PREFIXES = ["", "Bonjour, ", "Question urgente : "]

# Gabarits par section : (entraînement/validation, test)
TEMPLATES = {
    "Voyants": (
        ["{label} allumé sur {eq}, que faire ?", "Que signifie {label} sur {eq} ?",
         "{eq} affiche {label}, quelle est la cause ?", "Signification du {label} de {eq}",
         "J'ai un {label} sur {eq}, est-ce grave ?", "{label} {eq}"],
        ["Quelle conduite tenir si {eq} montre un {label} ?",
         "Le {label} vient de s'allumer ({eq}), quelles vérifications ?",
         "Consigne à suivre : {label}, équipement {eq}",
         "Pourquoi {eq} a-t-il un {label} ?"]),
    "Maintenance préventive": (
        ["À quelle fréquence entretenir : {label}, sur {eq} ?", "Entretien {label} de {eq}",
         "Quand intervenir sur {label} de {eq} ?", "Périodicité pour {label} ({eq}) ?",
         "Maintenance préventive de {eq} : {label}", "Tous les combien s'occuper de {label} sur {eq} ?"],
        ["Quel est le plan d'entretien prévu pour {label} sur {eq} ?",
         "{eq} : quelle opération planifier concernant {label} ?",
         "Que prévoit la fiche de {eq} pour {label} ?",
         "Rappel d'intervalle : {label}, équipement {eq}"]),
    "Pannes courantes": (
        ["{label} sur {eq}, que faire ?", "Comment résoudre : {label} sur {eq} ?",
         "{eq} a un problème : {label}", "Dépannage {label} {eq}",
         "Que vérifier en cas de {label} sur {eq} ?", "Je constate {label} sur {eq}"],
        ["Quelle réparation effectuer quand {eq} présente : {label} ?",
         "Symptôme observé : {label} ({eq}). Quelle action corrective ?",
         "Comment corriger {label} constaté sur {eq} ?",
         "Remède pour {label}, équipement {eq}"]),
    "Consignation": (
        ["Que faire à l'{label} de la consignation ?", "Consignation, {label}",
         "En quoi consiste l'{label} de la procédure de consignation ?",
         "Rappelle-moi l'{label} de consignation", "Détail de l'{label} pour consigner un équipement",
         "Procédure de sécurité : {label} ?"],
        ["Quelle action correspond à l'{label} quand on consigne une machine ?",
         "Je consigne un équipement, j'en suis à l'{label} : que dois-je faire ?",
         "Contenu de l'{label} (consignation)", "Explique l'{label} de la mise en consignation"]),
    "Équipements de protection": (
        ["Quand porter : {label} ?", "{label} : obligatoires dans quels cas ?",
         "Règle de sécurité sur {label}", "Port des EPI : {label}",
         "Dans quelles situations faut-il des {label} ?", "Les {label} sont-ils nécessaires ?"],
        ["Pour quels travaux les {label} sont-ils exigés ?",
         "Ai-je besoin de {label} pour intervenir ?",
         "Que dit la procédure de sécurité à propos de {label} ?", "Obligation de {label} : laquelle ?"]),
    "Signalement": (
        ["Quand créer un {label} ?", "Règle pour ouvrir un {label} de maintenance",
         "Faut-il un {label} pour une anomalie ?", "Qui valide un {label} ?",
         "Signalement par {label} : comment ça marche ?", "Procédure de signalement : {label}"],
        ["L'anomalie persiste, dois-je faire un {label} ?",
         "Dans quel cas un {label} de maintenance est-il exigé ?",
         "Comment signaler une anomalie avec un {label} ?", "Conditions d'un {label} de maintenance"]),
}


def load_facts():
    """Lit le dictionnaire DOCS de make_corpus.py sans exécuter le script (il recrée les PDF)."""
    tree = ast.parse((ROOT / "scripts" / "make_corpus.py").read_text(encoding="utf-8"))
    docs = next(ast.literal_eval(n.value) for n in tree.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "DOCS")
    return [{"id": f"{doc}/{section}/{label}", "doc": doc, "section": section,
             "label": label, "text": text}
            for doc, (_, sections) in docs.items()
            for section, rows in sections for label, text in rows]


def split_facts(facts, seed=42):
    """Séparation par fait, équilibrée par document : 2 faits de test et 1 de validation chacun."""
    rng = random.Random(seed)
    by_doc = defaultdict(list)
    for f in facts:
        by_doc[f["doc"]].append(f)
    split = {"train": [], "val": [], "test": []}
    for group in by_doc.values():
        group = rng.sample(group, len(group))
        split["test"] += group[:2]
        split["val"] += group[2:3]
        split["train"] += group[3:]
    return split


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def questions(fact, test=False):
    label = fact["label"][0].lower() + fact["label"][1:]
    base = {p + t.format(label=label, eq=eq)
            for t in TEMPLATES[fact["section"]][int(test)]
            for eq in EQUIPMENT[fact["doc"]] for p in PREFIXES}
    return sorted(base | {strip_accents(q.lower()) for q in base})


def passage(fact):
    return format_passage(fact["doc"], f"{fact['label']} | {fact['text']}")


def negatives(fact, pool, rng, k=NEG):
    """Négatifs difficiles d'abord : même section ou même intitulé, puis au hasard."""
    others = [f for f in pool if f["id"] != fact["id"]]
    hard = [f for f in others if f["section"] == fact["section"] or f["label"] == fact["label"]]
    chosen = rng.sample(hard, min(k - 1, len(hard)))
    rest = [f for f in others if f not in chosen]
    return chosen + rng.sample(rest, k - len(chosen))


def make_pairs(facts, pool, n, rng):
    """n paires (question, passage, label), réparties également entre les faits."""
    queues = {f["id"]: rng.sample(questions(f), len(questions(f))) for f in facts}
    rows = []
    while len(rows) < n and any(queues.values()):
        for f in facts:
            if not queues[f["id"]] or len(rows) >= n:
                continue
            q = queues[f["id"]].pop()
            for g, label in [(f, 1)] + [(g, 0) for g in negatives(f, pool, rng)]:
                rows.append({"question": q, "passage": passage(g), "label": label,
                             "question_fact": f["id"], "passage_fact": g["id"]})
    return rows


def squash(text):
    return " ".join(text.split())


def load_qa(path, facts):
    """Lit les questions/réponses et rattache chacune à son fait (doc + label)."""
    by_key = {(f["doc"], f["label"]): f for f in facts}
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    for r in rows:
        fact = by_key.get((r["doc"], r["label"]))
        if fact is None:
            sys.exit(f"fait inconnu : {r['doc']} / {r['label']}")
        r.update(fact=fact["id"], section=fact["section"])
    doubles = len(rows) - len({r["question"].lower() for r in rows})
    if doubles:
        sys.exit(f"{doubles} question(s) en double dans {path}")
    return rows


def redact(text, facts):
    """Retire du texte d'un noeud l'intitulé et la description des faits donnés."""
    for f in facts:
        label, desc = (r"\s+".join(map(re.escape, f[k].split())) for k in ("label", "text"))
        text = re.sub(rf"(?:{label}[\s|]*)?{desc}", "\n", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def make_qa_pairs(qa, facts, hidden, nodes, rng, k=NEG):
    """Paires (question, noeud). nodes : [(doc, texte)] ; hidden : faits à retirer des noeuds."""
    by_id = {f["id"]: f for f in facts}
    texts = {f["text"] for f in facts}
    clean = [(doc, redact(text, hidden)) for doc, text in nodes]
    # Un noeud vidé de tous ses faits n'est ni un positif ni un négatif utile
    clean = [(doc, t) for doc, t in clean if any(x in squash(t) for x in texts)]
    rows = []
    for item in qa:
        fact = by_id[item["fact"]]
        pos = [n for n in clean if n[0] == fact["doc"] and fact["text"] in squash(n[1])]
        neg = [n for n in clean if fact["text"] not in squash(n[1])]
        if not pos:
            sys.exit(f"aucun noeud PGVector ne contient le fait {fact['id']}")
        for (doc, text), label in ([(n, 1) for n in pos]
                                   + [(n, 0) for n in rng.sample(neg, min(k, len(neg)))]):
            rows.append({"question": item["question"], "passage": format_passage(doc, text),
                         "label": label, "question_fact": fact["id"], "source": "qa"})
    return rows


def load_nodes(docs):
    from retrieval import connect, load_index
    conn = connect()
    try:
        return [(c.doc, c.text) for c in load_index(conn)["chunks"].values() if c.doc in docs]
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1200, help="nombre de paires d'entraînement")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--qa", help="fichier JSON de questions/réponses à ajouter")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    facts = load_facts()
    split = split_facts(facts, args.seed)

    train = make_pairs(split["train"], split["train"], args.n, rng)
    val = make_pairs(split["val"], split["train"] + split["val"], 120, rng)
    test = [{"question": q, "fact": f["id"], "doc": f["doc"], "text": f["text"]}
            for f in split["test"]
            for q in rng.sample(questions(f, test=True), TEST_PER_FACT)]

    out = OUT
    if args.qa:
        out = OUT / "qa"
        qa = load_qa(args.qa, facts)
        nodes = load_nodes({f["doc"] for f in facts})
        part = {k: [q for q in qa if q["fact"] in {f["id"] for f in v}] for k, v in split.items()}
        qa_train = make_qa_pairs(part["train"], facts, split["val"] + split["test"], nodes, rng)
        qa_val = make_qa_pairs(part["val"], facts, split["test"], nodes, rng)
        leaked = [f["id"] for f in split["test"] for r in qa_train + qa_val
                  if f["text"] in squash(r["passage"])]
        if leaked:
            sys.exit(f"fuite : faits de test présents dans les passages : {set(leaked)}")
        train += qa_train
        val += qa_val
        texts = {f["id"]: f["text"] for f in facts}
        test += [{"question": q["question"], "fact": q["fact"], "doc": q["doc"],
                  "text": texts[q["fact"]], "source": "qa"} for q in part["test"]]
        print("questions rédigées : " + ", ".join(f"{k}={len(v)}" for k, v in part.items())
              + f" ; paires ajoutées : train={len(qa_train)}, val={len(qa_val)}")

    out.mkdir(parents=True, exist_ok=True)
    for name, rows in [("train", train), ("val", val), ("test", test)]:
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with open(out / "review_sample.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["split", "question", "passage", "label", "correct (oui/non)"])
        for r in rng.sample(train, min(40, len(train))):
            w.writerow(["train", r["question"], r["passage"], r["label"], ""])
        for r in rng.sample(test, 20):
            w.writerow(["test", r["question"], r["text"], 1, ""])
    print(f"{len(facts)} faits : " + ", ".join(f"{k}={len(v)}" for k, v in split.items()))
    print(f"train={len(train)} paires, val={len(val)} paires, test={len(test)} questions")
    print("faits de test :", *[f["id"] for f in split["test"]], sep="\n  ")


if __name__ == "__main__":
    main()
