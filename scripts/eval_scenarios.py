"""Évalue l'API complète (vrais modèles, vraie base, vrai serveur MCP) sur data/eval/scenarios.json.

    $env:PYTHONPATH="app"; python scripts/eval_scenarios.py            # reprend là où il s'est arrêté
    python scripts/eval_scenarios.py --fresh | --only image | --report

Les tickets créés vont dans un fichier d'état temporaire, jamais dans data/maintenance_state.json.
"""
import argparse
import json
import mimetypes
import os
import re
import sys
import tempfile
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median

sys.path[:0] = ["app", "scripts"]
RAW, REPORT = Path("results/scenarios_run.jsonl"), Path("results/scenarios_report.md")
STATE = Path(tempfile.gettempdir()) / "maintidoc_eval_state.json"
ACCOUNTS = {"bob": "1", "alice": "2", "claire": "3", "inconnu": "999"}
KEY = "cle-evaluation"
ABSTAIN = r"ne sais pas|aucune information|n'est pas (mentionne|indique|precise|fourni)|pas d'information"


def norm(text):
    text = unicodedata.normalize("NFKD", str(text).lower().replace("’", "'"))
    return "".join(c for c in text if not unicodedata.combining(c))


def created():
    return len(json.loads(STATE.read_text(encoding="utf-8"))["created"]) if STATE.exists() else 0


def judge(exp, status, body, delta):
    """Liste des attentes non satisfaites (vide : réussi)."""
    bad = []
    if status != exp.get("status", 200):
        return [f"HTTP {status} au lieu de {exp.get('status', 200)}"]
    raw = norm(json.dumps(body, ensure_ascii=False)) + (" brouillon_en_attente" if body.get("pending") else "")
    answer = norm(body.get("answer", ""))
    if "doc" in exp and exp["doc"] not in [c["source"] for c in body.get("citations", [])]:
        bad.append("source attendue non citée")
    for group in exp.get("must", []):
        if not re.search(rf"\b({group})", answer):
            bad.append(f"réponse sans « {group} »")
    if "clarify" in exp and body.get("needs_clarification") is not exp["clarify"]:
        bad.append("clarification attendue")
    if exp.get("abstain") and body.get("citations") and not re.search(ABSTAIN, answer):
        bad.append("répond au lieu de s'abstenir")
    if "equipment" in exp and body.get("equipment") != exp["equipment"]:
        bad.append(f"équipement lu : {body.get('equipment')}, attendu : {exp['equipment']}")
    bad += [f"absent : {w}" for w in exp.get("contains", []) if w not in raw]
    bad += [f"présent : {w}" for w in exp.get("not_contains", []) if w in raw]
    if "tickets_delta" in exp and delta != exp["tickets_delta"]:
        bad.append(f"{delta} ticket(s) créé(s) au lieu de {exp['tickets_delta']}")
    return bad


def run(todo):
    # Valeurs propres à l'évaluation : elles passent avant celles de .env (load_dotenv n'écrase rien)
    os.environ.update(API_KEY=KEY, MAINTENANCE_STATE=str(STATE),
                      USERS=json.dumps({v: k for k, v in ACCOUNTS.items() if k != "inconnu"}))
    import psutil
    from fastapi.testclient import TestClient
    import api
    client = TestClient(api.app)

    def send(step):
        method, path, args, user, *key = step
        headers, args = {"x-api-key": key[0] if key else KEY}, {**args, "tg_id": ACCOUNTS[user]}
        if method == "GET":
            r = client.get(path, params=args, headers=headers)
        elif method == "PHOTO":
            data = Path(path).read_bytes()
            r = client.post("/analyze", data=args, headers=headers,
                            files={"file": (Path(path).name, data, mimetypes.guess_type(path)[0])})
        else:
            r = client.post(path, data=args, headers=headers)
        return r.status_code, r.json()

    def memory():
        me, llm = psutil.Process().memory_info().rss, 0
        for p in psutil.process_iter(["name", "memory_info"]):
            if "ollama" in (p.info["name"] or "").lower() and p.info["memory_info"]:
                llm += p.info["memory_info"].rss
        return round(me / 1e9, 2), round(llm / 1e9, 2)

    for n, s in enumerate(todo, 1):
        api.HITS.clear()                       # la limite de débit a ses propres scénarios
        api.THREADS.clear()
        before, t = created(), time.time()
        try:
            for step in s["steps"]:
                status, body = send(step)
        except Exception as e:
            status, body = 0, {"error": repr(e)[:300]}
        sec = time.time() - t
        bad = judge(s["expect"], status, body, created() - before)
        with RAW.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": s["id"], "status": status, "seconds": round(sec, 1),
                                "ram_gb": memory(), "bad": bad, "body": body}, ensure_ascii=False) + "\n")
        print(f"{n}/{len(todo)} {s['id']} {s['cat']} {sec:.0f}s {'OK' if not bad else bad}", flush=True)


def report(scenarios, done):
    from build_dataset import load_facts, split_facts
    split = {f["id"]: k for k, v in split_facts(load_facts()).items() for f in v}
    part = {(i.split("/")[0], i.split("/")[-1]): k for i, k in split.items()}
    cats = defaultdict(list)
    for s in scenarios:
        if s["id"] in done:
            cats[s["cat"]].append((s, done[s["id"]]))
    every = [r for rows in cats.values() for _, r in rows]
    ok = lambda rows: sum(not r["bad"] for _, r in rows)

    def ratio(rows, test=lambda r: not r["bad"]):
        n = sum(test(r) for _, r in rows)
        return f"{n}/{len(rows)} ({n / len(rows):.0%})" if rows else "-"
    lines = ["# Évaluation de bout en bout", "",
             f"Généré par `scripts/eval_scenarios.py` le {date.today().isoformat()} : "
             f"{len(every)} scénarios sur {len(scenarios)}, API complète, PC sans GPU.", "",
             "| Catégorie | Réussis | Latence médiane | Latence max |", "|---|---|---|---|"]
    for c, rows in cats.items():
        t = [r["seconds"] for _, r in rows]
        lines.append(f"| {c} | {ratio(rows)} | {median(t):.1f} s | {max(t):.1f} s |")
    total = sum(ok(v) for v in cats.values())
    lines += [f"| **Total** | **{total}/{len(every)} ({total / len(every):.0%})** | | |", ""]
    docs = cats.get("documentaire", [])
    if docs:
        cited = lambda r: not any("source" in b for b in r["bad"])
        content = lambda r: not any("sans «" in b for b in r["bad"])
        lines += ["## Questions documentaires", "",
                  "| Faits | Bonne source citée | Éléments attendus présents | Les deux |", "|---|---|---|---|"]
        for name, keys in [("Vus à l'entraînement du reranker", ("train", "val")), ("Test, jamais vus", ("test",)),
                           ("Tous", ("train", "val", "test"))]:
            rows = [x for x in docs if part[(x[0]["expect"]["doc"], x[0]["expect"]["label"])] in keys]
            lines.append(f"| {name} | {ratio(rows, cited)} | {ratio(rows, content)} | {ratio(rows)} |")
        lines += ["", "Confiance annoncée et exactitude :", "", "| Confiance | Questions | Réussies |", "|---|---|---|"]
        for level in ("haute", "moyenne", "faible"):
            rows = [x for x in docs if x[1]["body"].get("confidence") == level]
            lines.append(f"| {level} | {len(rows)} | {ratio(rows)} |")
        lines.append("")
    ram = [r["ram_gb"] for r in every]
    lines += ["## Ressources", "", f"- Mémoire maximale de l'API (modèles inclus) : {max(a for a, _ in ram):.1f} Go",
              f"- Mémoire maximale d'Ollama : {max(b for _, b in ram):.1f} Go", "", "## Échecs", ""]
    fails = [(s, r) for rows in cats.values() for s, r in rows if r["bad"]]
    for s, r in fails:
        step = s["steps"][-1]
        what = step[2].get("question") or Path(step[1]).name
        lines.append(f"- **{s['id']}** ({s['cat']}) « {what} » : {' ; '.join(r['bad'])}. "
                     f"Réponse : {(r['body'].get('answer') or str(r['body']))[:160]!r}")
    lines += [] if fails else ["Aucun."]
    lines += ["", "## Limites", "",
              "- Le contrôle est automatique : source citée et mots attendus. Une réponse réussie peut "
              "contenir une erreur, et une formulation juste mais inattendue peut être comptée fausse.",
              "- Les scénarios ont été rédigés avec l'aide d'une IA et n'ont pas été relus par un technicien.",
              "- 42 des 69 questions documentaires ont servi à entraîner le reranker v2 (lignes séparées)."]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--only", help="catégorie")
    ap.add_argument("--report", action="store_true", help="rapport seul")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    scenarios = json.loads(Path("data/eval/scenarios.json").read_text(encoding="utf-8"))
    RAW.parent.mkdir(exist_ok=True)
    if a.fresh:
        RAW.unlink(missing_ok=True)
        STATE.unlink(missing_ok=True)
    load = lambda: {r["id"]: r for r in map(json.loads, RAW.read_text(encoding="utf-8").splitlines())} \
        if RAW.exists() else {}
    if not a.report:
        done = load()
        run([s for s in scenarios if s["id"] not in done and a.only in (None, s["cat"])])
    report(scenarios, load())


if __name__ == "__main__":
    main()
