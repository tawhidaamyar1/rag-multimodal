import psycopg2
import streamlit as st
from PIL import Image
from ingest import ingest
from agent import ask_agent_full, describe_uploaded_image
from clip_search import search_images, search_by_image

st.set_page_config(page_title="MaintiDoc", page_icon="🛠️", layout="wide")

st.markdown("""
<style>
.hero {background: linear-gradient(90deg,#0f2b46,#1f6feb); padding: 22px 28px;
       border-radius: 14px; margin-bottom: 18px;}
.hero h1 {color: white; margin: 0; font-size: 2.2rem;}
.hero p {color: #cfe3ff; margin: 4px 0 0 0;}
.src {background:#1b2430; border-left:4px solid #1f6feb; padding:10px 14px;
      border-radius:8px; margin-bottom:8px; font-size:0.9rem;}
</style>
<div class="hero"><h1>🛠️ MaintiDoc</h1>
<p>Assistant documentaire multimodal pour techniciens de maintenance - Étape 1 : RAG agentique</p></div>
""", unsafe_allow_html=True)


def db():
    return psycopg2.connect(host="localhost", port=5433, user="postgres",
                            password="postgres", dbname="ragdb")


with st.sidebar:
    st.header("📄 Document")
    up = st.file_uploader("Charger un PDF", type="pdf")
    if up and st.button("Indexer ce PDF", use_container_width=True):
        path = "data/uploaded.pdf"
        with open(path, "wb") as f:
            f.write(up.read())
        with st.spinner("Extraction, chunking, embeddings, descriptions d'images..."):
            n = ingest(path)
        st.success(f"{n} éléments indexés")
    st.divider()
    st.caption("Embeddings : BAAI/bge-m3\n\nLLM : qwen2.5:3b (Ollama)\n\n"
               "Images : CLIP + LLaVA\n\nBase : PostgreSQL + pgvector")

tab1, tab2, tab3 = st.tabs(["💬 Assistant", "📚 Base vectorielle", "⚙️ Pipeline"])

# ---------------------------------------------------------------- Assistant
with tab1:
    q = st.text_input("Pose ta question technique :",
                      placeholder="Ex : Combien de couches contient l'encodeur du Transformer ?")
    img_up = st.file_uploader("Ou envoie une image (figure, schéma, photo)",
                              type=["png", "jpg", "jpeg"], key="img_query")

    if img_up:
        pil = Image.open(img_up).convert("RGB")
        st.image(pil, caption="Image envoyée", width=300)
        with st.spinner("Analyse de l'image (LLaVA)..."):
            desc = describe_uploaded_image(pil)
        st.info(f"Description de l'image : {desc}")
        res = search_by_image(pil, k=2)
        st.subheader("Figures du document les plus proches (CLIP)")
        cols = st.columns(len(res))
        for c, (p, s) in zip(cols, res):
            c.image(p, caption=f"similarité : {s:.2f}", use_container_width=True)
        if not q:
            q = "Explique ce que montre cette image : " + desc

    if q:
        with st.spinner("Recherche dans le document..."):
            answer, nodes, figures = ask_agent_full(q)
        st.subheader("Réponse")
        st.success(answer)

        st.subheader("Sources retrouvées")
        for n in nodes:
            st.markdown(
                f"<div class='src'><b>Page {n.metadata['page']}</b> · type : "
                f"<b>{n.metadata['type']}</b> · score : {n.score:.2f}<br>"
                f"{n.text[:300].replace(chr(10), ' ')}...</div>",
                unsafe_allow_html=True)

        img_paths = list(figures)
        for n in nodes:
            p = n.metadata.get("image_path")
            if p and p not in img_paths:
                img_paths.append(p)
        if img_paths:
            st.subheader("Figures pertinentes")
            cols = st.columns(min(len(img_paths), 3))
            for i, p in enumerate(img_paths[:3]):
                cols[i].image(p, use_container_width=True)

# ------------------------------------------------------- Base vectorielle
with tab2:
    st.subheader("Contenu indexé dans PGVector")
    try:
        conn = db()
        cur = conn.cursor()
        cur.execute("SELECT metadata_->>'type', count(*) FROM data_rag_docs GROUP BY 1")
        rows = cur.fetchall()
        c = st.columns(max(len(rows), 1))
        for i, (t, k) in enumerate(rows):
            c[i].metric(f"Chunks « {t} »", k)
        st.caption("Chunks de 512 tokens, chevauchement de 50, embeddings de dimension 1024.")
        kind = st.selectbox("Voir les chunks de type :", [r[0] for r in rows])
        cur.execute("""SELECT metadata_->>'page', left(text, 400),
                       left(embedding::text, 90) FROM data_rag_docs
                       WHERE metadata_->>'type' = %s ORDER BY 1 LIMIT 8""", (kind,))
        for page, txt, emb in cur.fetchall():
            with st.expander(f"Page {page} · {txt[:60]}..."):
                st.write(txt)
                st.code(f"embedding (début) : {emb}...", language="text")
        conn.close()
    except Exception as e:
        st.error(f"Base inaccessible : {e}")

    st.subheader("Recherche CLIP d'images")
    cq = st.text_input("Requête en anglais :", "transformer architecture")
    if cq:
        for p in search_images(cq, k=2):
            st.image(p, width=350, caption=p)

# ---------------------------------------------------------------- Pipeline
with tab3:
    st.markdown("""
**Indexation :** PDF → PyMuPDF / pdfplumber (texte, tableaux, images) → LlamaIndex
(chunks 512 / overlap 50) → BGE-M3 → PGVector.
Images → description LLaVA (indexée) + vecteur CLIP.

**Question texte :** question → recherche vectorielle (top 5) → outils (texte toujours,
figures si demandées) → chaîne LangChain + Qwen2.5 → réponse avec pages.

**Question image :** image → LLaVA (description) + CLIP (figures proches) →
la description devient la question → réponse avec pages.
""")