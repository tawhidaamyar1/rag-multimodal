import truststore
truststore.inject_into_ssl()

import os
import requests
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (Application, CommandHandler, MessageHandler,
                          ContextTypes, filters)

load_dotenv()
API = os.environ["API_URL"]
H = {"x-api-key": os.environ["API_KEY"]}


def call(method, path, **kw):
    try:
        r = requests.request(method, API + path, headers=H, timeout=600, **kw)
        data = r.json()
        if r.status_code != 200:
            return None, data.get("detail", "erreur")
        return data, None
    except Exception as e:
        return None, f"API indisponible : {e}"


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "MaintiDoc : assistant de maintenance.\n"
        "/ask question\n"
        "/analyze : envoie une photo avec la légende /analyze (et ta question)\n"
        "/history POMPE-01\n/tickets POMPE-01\n"
        "/create_ticket demande avec équipement\n/approve\n/cancel")


def format_answer(d):
    """Réponse structurée (/ask_v2, /analyze) en texte Telegram."""
    if d["needs_clarification"]:
        return f"❓ {d['answer']}\n{d['clarification_question']}"
    src = ", ".join(dict.fromkeys(f"{c['source']} p.{c['page']}" for c in d["citations"]))
    return f"{d['answer']}\n\nConfiance : {d['confidence']}\nSources : {src or 'aucune'}"


async def ask(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = " ".join(ctx.args)
    if not q:
        return await update.message.reply_text("Usage : /ask votre question")
    await update.message.reply_text("Recherche en cours...")
    d, err = call("POST", "/ask_v2",
                  data={"question": q, "tg_id": update.effective_user.id})
    if err:
        return await update.message.reply_text(f"⛔ {err}")
    await update.message.reply_text(format_answer(d))


async def analyze(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg.photo:
        return await msg.reply_text("Envoie une photo avec la légende /analyze")
    await msg.reply_text("Analyse de la photo (1 à 3 minutes)...")
    f = await msg.photo[-1].get_file()
    content = bytes(await f.download_as_bytearray())
    d, err = call("POST", "/analyze",
                  data={"tg_id": update.effective_user.id,
                        "question": (msg.caption or "").removeprefix("/analyze").strip()},
                  files={"file": ("photo.jpg", content, "image/jpeg")})
    if err:
        return await msg.reply_text(f"⛔ {err}")
    text = f"Description : {d['description']}\n"
    if d["lights"] and not d["needs_clarification"]:
        text += f"Voyants lus : {', '.join(d['lights'])}\n"
    text += "\n" + format_answer(d)
    if isinstance(d["history"], list) and d["history"]:
        text += "\n\nDernières interventions :\n" + "\n".join(
            f"{x['date']} - {x['action']}" for x in d["history"][-3:])
    if d["equipment"] and not d["needs_clarification"]:
        text += f"\n\nPour un ticket : /create_ticket {d['question']}"
    await msg.reply_text(text)


async def history(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        return await update.message.reply_text("Usage : /history POMPE-01")
    d, err = call("GET", f"/history/{ctx.args[0].upper()}",
                  params={"tg_id": update.effective_user.id})
    if err:
        return await update.message.reply_text(f"⛔ {err}")
    h = d["history"]
    lines = ([f"{x['date']} - {x['action']}" for x in h]
             if isinstance(h, list) else [str(h)])
    await update.message.reply_text("\n".join(lines) or "Aucun historique.")


async def tickets(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        return await update.message.reply_text("Usage : /tickets POMPE-01")
    d, err = call("GET", f"/tickets/{ctx.args[0].upper()}",
                  params={"tg_id": update.effective_user.id})
    if err:
        return await update.message.reply_text(f"⛔ {err}")
    t = d["tickets"]
    txt = ("\n".join(f"{x['id']} - {x['title']} ({x['status']})" for x in t)
           if isinstance(t, list) and t else "Aucun ticket ouvert.")
    await update.message.reply_text(txt)


async def create_ticket(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = " ".join(ctx.args)
    if not q:
        return await update.message.reply_text(
            "Usage : /create_ticket Voyant orange sur POMPE-01")
    await update.message.reply_text("Préparation du brouillon...")
    d, err = call("POST", "/draft",
                  data={"question": q, "tg_id": update.effective_user.id})
    if err:
        return await update.message.reply_text(f"⛔ {err}")
    if not d["pending"]:
        return await update.message.reply_text(d["message"])
    dr = d["draft"]
    await update.message.reply_text(
        f"📝 BROUILLON\nTitre : {dr['title']}\n\n{dr['description']}\n\n"
        "Envoie /approve pour créer le ticket ou /cancel pour annuler.")


async def approve(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    d, err = call("POST", "/approve", data={"tg_id": update.effective_user.id})
    await update.message.reply_text(f"⛔ {err}" if err else d["result"])


async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    d, err = call("POST", "/cancel", data={"tg_id": update.effective_user.id})
    await update.message.reply_text(f"⛔ {err}" if err else d["result"])


def main():
    app = Application.builder().token(os.environ["TELEGRAM_TOKEN"]).build()
    for name, fn in [("start", start), ("ask", ask), ("history", history),
                     ("tickets", tickets), ("create_ticket", create_ticket),
                     ("approve", approve), ("cancel", cancel)]:
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(MessageHandler(
        filters.PHOTO & filters.CaptionRegex(r"^/analyze"), analyze))
    app.run_polling()


if __name__ == "__main__":
    main()
