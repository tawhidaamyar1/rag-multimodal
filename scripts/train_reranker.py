"""Fine-tuning du cross-encoder sur CPU. Usage : python scripts/train_reranker.py --version v1

Les embeddings de mots sont gelés : environ 21 M de paramètres entraînés au lieu de 118 M,
ce qui limite la mémoire nécessaire et le surapprentissage sur un corpus aussi petit.
"""
import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from reranker import BASE_MODEL, MODELS  # noqa: E402


def load(folder, name):
    with open(Path(folder) / f"{name}.jsonl", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--data", default=str(ROOT / "data" / "rerank"),
                    help="dossier de train.jsonl et val.jsonl (data/rerank/qa pour la v2)")
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-5)
    args = ap.parse_args()
    random.seed(42)
    torch.manual_seed(42)

    train, val = load(args.data, "train"), load(args.data, "val")
    tok = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(BASE_MODEL, dtype=torch.float32)
    model.base_model.embeddings.requires_grad_(False)
    params = [p for p in model.parameters() if p.requires_grad]
    print(f"{len(train)} paires, {sum(p.numel() for p in params) / 1e6:.1f} M paramètres entraînés",
          flush=True)

    loss_fn = torch.nn.BCEWithLogitsLoss()
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.01)
    total = args.epochs * math.ceil(len(train) / args.batch)
    warm = max(1, total // 10)
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min((s + 1) / warm, max(0.0, (total - s) / max(1, total - warm))))

    def forward(rows):
        enc = tok([r["question"] for r in rows], [r["passage"] for r in rows],
                  padding=True, truncation=True, max_length=512, return_tensors="pt")
        return loss_fn(model(**enc).logits.squeeze(-1),
                       torch.tensor([float(r["label"]) for r in rows]))

    def batches():
        random.shuffle(train)
        if not any(r.get("source") == "qa" for r in train):
            return [train[i:i + args.batch] for i in range(0, len(train), args.batch)]
        # Noeuds PGVector longs : on regroupe par longueur pour limiter le padding
        rows = sorted(train, key=lambda r: len(r["passage"]) // 200)
        groups = [rows[i:i + args.batch] for i in range(0, len(rows), args.batch)]
        random.shuffle(groups)
        return groups

    def evaluate():
        model.eval()
        with torch.no_grad():
            losses = [forward(val[i:i + 32]).item() * len(val[i:i + 32])
                      for i in range(0, len(val), 32)]
        return sum(losses) / len(val)

    best = evaluate()
    history = [{"epoch": 0, "val_loss": best}]
    print(f"avant entraînement : val_loss={best:.4f}", flush=True)
    best_state = None
    for epoch in range(1, args.epochs + 1):
        model.train()
        t0, run = time.time(), 0.0
        for step, rows in enumerate(batches(), 1):
            loss = forward(rows)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            sched.step()
            opt.zero_grad()
            run += loss.item()
            if step % 25 == 0:
                print(f"  époque {epoch} pas {step} loss={run / step:.4f} "
                      f"({time.time() - t0:.0f}s)", flush=True)
        vl = evaluate()
        history.append({"epoch": epoch, "train_loss": run / step, "val_loss": vl})
        print(f"époque {epoch} : train_loss={run / step:.4f} val_loss={vl:.4f} "
              f"({time.time() - t0:.0f}s)", flush=True)
        if vl < best:
            best = vl
            best_state = {k: v.clone() for k, v in model.state_dict().items()
                          if "embeddings" not in k}
    if best_state is None:
        sys.exit("La validation ne s'est pas améliorée : aucun modèle enregistré.")
    model.load_state_dict(best_state, strict=False)

    out = MODELS / f"reranker-{args.version}"
    out.mkdir(parents=True, exist_ok=True)
    model.half().save_pretrained(out)      # fp16 sur disque, rechargé en fp32
    tok.save_pretrained(out)
    (out / "training.json").write_text(
        json.dumps({"base": BASE_MODEL, "args": vars(args), "history": history}, indent=2),
        encoding="utf-8")
    print("modèle enregistré :", out)


if __name__ == "__main__":
    main()
