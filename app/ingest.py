import re
from pathlib import Path

import pymupdf, pdfplumber, ollama
from llama_index.core import Settings, VectorStoreIndex, StorageContext, Document
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore

from settings import OLLAMA_URL, PG

VISION_MODEL = "llava:7b"
MIN_IMAGE = 200            # côté minimal en pixels : ignore les logos et les pictogrammes


def describe_image(path):
    r = ollama.Client(host=OLLAMA_URL).chat(model=VISION_MODEL, messages=[{
        "role": "user",
        "content": "Décris cette figure techniquement en français.",
        "images": [path]}])
    return r["message"]["content"]


def safe_name(filename):
    """Nom de fichier simple : c'est lui qui apparaît dans les citations."""
    stem = re.sub(r"[^\w-]+", "_", Path(filename.replace("\\", "/")).stem).strip("_")
    return stem or "document"


def table_text(rows):
    """Tableau -> texte, une ligne par rangée. Une cellule fusionnée verticalement (première
    colonne vide) reprend la valeur du dessus : sinon une cause perd son symptôme."""
    lines, first = [], ""
    for row in rows:
        cells = [" ".join(re.sub(r"[\uf000-\uf8ff]", " ", c or "").split()) for c in row]
        if row and row[0] is None and first and any(cells):
            cells[0] = first
        elif cells and cells[0]:
            first = cells[0]
        cells = [c for c in cells if c]
        if cells:
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def is_indexed(pdf_path):
    import psycopg2
    conn = psycopg2.connect(**PG)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('data_rag_docs')")
            if cur.fetchone()[0] is None:
                return False
            cur.execute("SELECT EXISTS (SELECT 1 FROM data_rag_docs WHERE metadata_->>'source' = %s)",
                        (pdf_path,))
            return cur.fetchone()[0]
    finally:
        conn.close()


def extract(pdf_path, progress=lambda done, total, what: None):
    """Texte, tableaux et images décrites, avec leur page."""
    docs = []
    name = safe_name(pdf_path)
    Path("images").mkdir(exist_ok=True)
    with pymupdf.open(pdf_path) as pdf, pdfplumber.open(pdf_path) as plumber:
        for i, page in enumerate(pdf, start=1):
            progress(i, len(pdf), "lecture")
            text = page.get_text()
            if text.strip():
                docs.append(Document(text=text,
                                     metadata={"type": "text", "page": i, "source": pdf_path}))
            for t in plumber.pages[i - 1].extract_tables():
                md = table_text(t)
                if md:
                    docs.append(Document(text=md,
                                         metadata={"type": "table", "page": i, "source": pdf_path}))
            for j, img in enumerate(page.get_images(full=True)):
                if min(img[2], img[3]) < MIN_IMAGE:
                    continue
                progress(i, len(pdf), "description d'une image")
                pix = pymupdf.Pixmap(pdf, img[0])
                if pix.n > 4:
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                path = f"images/{name}_p{i}_{j}.png"
                pix.save(path)
                docs.append(Document(text=describe_image(path),
                                     metadata={"type": "image", "page": i,
                                               "image_path": path, "source": pdf_path}))
    return docs


def ingest(pdf_path, progress=lambda done, total, what: None):
    if is_indexed(pdf_path):
        raise ValueError(f"{Path(pdf_path).name} est déjà indexé")
    # Réutilise le modèle déjà chargé par l'application : deux BGE-M3 satureraient la mémoire
    if not isinstance(Settings._embed_model, HuggingFaceEmbedding):
        Settings.embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
    Settings.node_parser = SentenceSplitter(chunk_size=512, chunk_overlap=50)
    docs = extract(pdf_path, progress)
    if not docs:
        raise ValueError("aucun texte trouvé (PDF scanné ?)")
    progress(1, 1, "calcul des embeddings")
    vector_store = PGVectorStore.from_params(
        **PG, table_name="rag_docs", embed_dim=1024)
    VectorStoreIndex.from_documents(
        docs, storage_context=StorageContext.from_defaults(vector_store=vector_store))
    return len(docs)


if __name__ == "__main__":
    print("Indexation terminée :", ingest("data/attention_is_all_you_need.pdf"), "éléments")
