import io, json, os, time, uuid, logging
from collections import defaultdict, deque

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, UploadFile, File, Form
from langgraph.types import Command
from PIL import Image, UnidentifiedImageError

load_dotenv()
logging.basicConfig(filename="audit.log", level=logging.INFO,
                    format="%(asctime)s %(message)s")

from agent import ask_agent_full
from clip_search import search_by_image
from rag_v2 import answer_structured
from schemas import StructuredAnswer
from vision import analyze_photo
from workflow import graph
from mcp_client import call_tool

API_KEY = os.environ["API_KEY"]
USERS = json.loads(os.environ["USERS"])          # {telegram_id: nom_applicatif}
app = FastAPI(title="MaintiDoc API")

THREADS = {}                                      # telegram_id -> config LangGraph
HITS = defaultdict(lambda: deque(maxlen=30))      # limitation de débit
MAX_PER_MIN = 10

SUSPECT = ["ignore previous", "ignore les instructions",
           "ignore toutes les instructions", "system prompt",
           "prompt système", "oublie tes instructions"]


def auth(x_api_key, tg_id):
    if x_api_key != API_KEY:
        raise HTTPException(401, "clé API invalide")
    user = USERS.get(str(tg_id))
    if not user:
        logging.info(f"REFUSE compte inconnu {tg_id}")
        raise HTTPException(403, "compte Telegram non autorisé")
    now = time.time()
    q = HITS[tg_id]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= MAX_PER_MIN:
        raise HTTPException(429, "trop de requêtes, réessaie dans une minute")
    q.append(now)
    return user


def check_injection(text):
    low = text.lower()
    if any(s in low for s in SUSPECT):
        raise HTTPException(400, "requête refusée : tentative d'injection détectée")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask(question: str = Form(...), tg_id: str = Form(...),
        x_api_key: str = Header(None)):
    user = auth(x_api_key, tg_id)
    check_injection(question)
    logging.info(f"ASK user={user} q={question[:80]}")
    answer, nodes, _ = ask_agent_full(question)
    sources = [f"p.{n.metadata['page']} ({n.metadata['type']}, {n.score:.2f})"
               for n in nodes]
    return {"answer": answer, "sources": sources}


@app.post("/ask_v2", response_model=StructuredAnswer)
def ask_v2(question: str = Form(...), tg_id: str = Form(...),
           x_api_key: str = Header(None)):
    """Étape 2 : recherche hybride, reranker, réponse structurée avec citations."""
    user = auth(x_api_key, tg_id)
    check_injection(question)
    logging.info(f"ASK_V2 user={user} q={question[:80]}")
    return answer_structured(question)


@app.post("/analyze")
def analyze(tg_id: str = Form(...), file: UploadFile = File(...),
            question: str = Form(""), x_api_key: str = Header(None)):
    """Photo (et légende facultative) : réponse sourcée, clarification, historique de l'équipement."""
    user = auth(x_api_key, tg_id)
    check_injection(question)
    try:
        pil = Image.open(io.BytesIO(file.file.read())).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(400, "fichier image illisible")
    r = analyze_photo(pil, question)
    logging.info(f"ANALYZE user={user} equipement={r.equipment} "
                 f"clarification={r.needs_clarification}")
    figures, past = [], []
    if r.equipment:
        past = call_tool("get_equipment_history", equipment_id=r.equipment, user=user)
    elif not r.lights:
        figures = [p for p, _ in search_by_image(pil, k=2)]
    return {**r.model_dump(), "sources": [f"{c.source} p.{c.page} ({c.type})" for c in r.citations],
            "figures": figures, "history": past}


@app.get("/history/{equipment_id}")
def history(equipment_id: str, tg_id: str, x_api_key: str = Header(None)):
    user = auth(x_api_key, tg_id)
    return {"history": call_tool("get_equipment_history",
                                 equipment_id=equipment_id, user=user)}


@app.get("/tickets/{equipment_id}")
def tickets(equipment_id: str, tg_id: str, x_api_key: str = Header(None)):
    user = auth(x_api_key, tg_id)
    return {"tickets": call_tool("get_open_tickets",
                                 equipment_id=equipment_id, user=user)}


@app.post("/draft")
def draft(question: str = Form(...), tg_id: str = Form(...),
          x_api_key: str = Header(None)):
    user = auth(x_api_key, tg_id)
    check_injection(question)
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    out = graph.invoke({"question": question, "user": user}, cfg)
    if "__interrupt__" not in out:
        return {"pending": False, "message": out.get("final", "Aucun équipement détecté.")}
    THREADS[tg_id] = cfg
    logging.info(f"DRAFT user={user}")
    return {"pending": True, "draft": out["__interrupt__"][0].value["draft"]}


@app.post("/approve")
def approve(tg_id: str = Form(...), x_api_key: str = Header(None)):
    user = auth(x_api_key, tg_id)
    cfg = THREADS.pop(tg_id, None)
    if not cfg:
        raise HTTPException(404, "aucun brouillon en attente")
    out = graph.invoke(Command(resume="approve"), cfg)
    logging.info(f"APPROVE user={user} -> {out.get('final')}")
    return {"result": out.get("final")}


@app.post("/cancel")
def cancel(tg_id: str = Form(...), x_api_key: str = Header(None)):
    user = auth(x_api_key, tg_id)
    cfg = THREADS.pop(tg_id, None)
    if cfg:
        graph.invoke(Command(resume="reject"), cfg)
    logging.info(f"CANCEL user={user}")
    return {"result": "Action annulée."}