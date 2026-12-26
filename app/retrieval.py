"""Recherche hybride : vectorielle (PGVector) + lexicale (BM25), fusionnées par RRF."""
import re
import threading
import unicodedata
from dataclasses import dataclass

import psycopg2
from rank_bm25 import BM25Okapi

from settings import PG

RRF_K = 60
STOP = set("le la les l un une des de du d au aux et ou est sont que qui quoi quel quelle "
           "sur dans pour par en il elle faut faire se ce s y a on the of to in is and".split())


@dataclass
class Chunk:
    node_id: str
    text: str
    page: int
    type: str
    source: str
    cosine: float = 0.0

    @property
    def doc(self):
        return re.split(r"[\\/]", self.source)[-1].removesuffix(".pdf")

    @property
    def passage(self):
        return format_passage(self.doc, self.text)


def format_passage(doc, text):
    """Texte vu par BM25 et le reranker. Le nom du document est ajouté car les
    chunks de tableaux ne mentionnent pas l'équipement concerné."""
    return f"[{doc.replace('_', ' ')}] {text}"


def tokenize(text):
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"\b([a-z]{3,6})-(\d{2})\b", r"\1\2", text)      # POMPE-01 -> pompe01
    text = re.sub(r"\b(pompe|conv) (\d{2})\b", r"\1\2", text)      # pompe 01 -> pompe01
    return [t for t in re.findall(r"\w+", text) if t not in STOP]


def rrf(rankings, k=RRF_K):
    """Reciprocal Rank Fusion : liste de classements d'identifiants -> un classement."""
    scores = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            scores[item] = scores.get(item, 0) + 1 / (k + rank + 1)
    return sorted(scores, key=scores.get, reverse=True)


def connect():
    return psycopg2.connect(**PG)


_lock = threading.Lock()
_cache = {"sig": None, "chunks": {}, "ids": [], "bm25": None}


def load_index(conn):
    """Charge les chunks et BM25 ; reconstruit si la table a changé (nouvel upload)."""
    with conn.cursor() as cur, _lock:
        cur.execute("SELECT count(*), coalesce(max(id), 0) FROM data_rag_docs")
        sig = cur.fetchone()
        if sig != _cache["sig"]:
            cur.execute("""SELECT node_id, text, (metadata_->>'page')::int,
                           metadata_->>'type', metadata_->>'source'
                           FROM data_rag_docs ORDER BY id""")
            chunks = [Chunk(*row) for row in cur.fetchall()]
            if not chunks:
                raise RuntimeError("data_rag_docs est vide : lancer app/ingest.py d'abord")
            _cache.update(sig=sig, chunks={c.node_id: c for c in chunks},
                          ids=[c.node_id for c in chunks],
                          bm25=BM25Okapi([tokenize(c.passage) for c in chunks]))
        return dict(_cache)


def embed(question):
    from rag import Settings  # réutilise le BGE-M3 déjà chargé par l'étape 1
    return Settings.embed_model.get_query_embedding(question)


def hybrid_search(question, k=10, pool=20, vector=None):
    vector = embed(question) if vector is None else vector
    conn = connect()
    try:
        index = load_index(conn)
        with conn.cursor() as cur:
            cur.execute("""SELECT node_id, 1 - (embedding <=> %s::vector) FROM data_rag_docs
                           ORDER BY embedding <=> %s::vector""", (str(list(vector)),) * 2)
            cosine = dict(cur.fetchall())
    finally:
        conn.close()
    scores = index["bm25"].get_scores(tokenize(question))
    lexical = [i for s, i in sorted(zip(scores, index["ids"]), key=lambda p: -p[0]) if s > 0]
    fused = rrf([list(cosine)[:pool], lexical[:pool]])[:k]
    return [Chunk(**{**vars(index["chunks"][i]), "cosine": float(cosine[i])})
            for i in fused if i in index["chunks"]]
