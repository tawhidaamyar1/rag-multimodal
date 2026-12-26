import os
import tempfile

import ollama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import ChatOllama

from rag import retriever
from clip_search import search_images
from settings import OLLAMA_URL

FIGURE_WORDS = ["figure", "schéma", "schema", "architecture", "image",
                "diagramme", "montre", "show", "diagram"]

# Score minimal pour considérer que le document contient une réponse
SCORE_MIN = 0.45


def search_text_tables(query):
    """Outil 1 : recherche texte, tableaux et descriptions d'images (PGVector)."""
    return "\n\n".join(
        f"[page {n.metadata['page']} | {n.metadata['type']}] {n.text}"
        for n in retriever.retrieve(query))


def search_figures(query):
    """Outil 2 : recherche de figures par similarité CLIP."""
    return search_images(query)


prompt = ChatPromptTemplate.from_messages([
    ("system", "Tu es un assistant documentaire. Réponds en français, en une "
               "ou deux phrases, uniquement avec le contexte, et cite la page. "
               "Réponds en texte simple, sans JSON."),
    ("user", "Contexte :\n{context}\n\nQuestion : {question}")])

chain = prompt | ChatOllama(model="qwen2.5:3b", base_url=OLLAMA_URL, temperature=0) | StrOutputParser()


def ask_agent(question):
    ctx = search_text_tables(question)
    answer = chain.invoke({"context": ctx, "question": question}).strip()
    if not answer:
        answer = "Aucune réponse générée, reformule ta question."
    if any(w in question.lower() for w in FIGURE_WORDS):
        answer += "\n\nFigures pertinentes : " + ", ".join(search_figures(question))
    return answer


def ask_agent_full(question):
    """Retourne (réponse, passages retrouvés, figures)."""
    nodes = retriever.retrieve(question)

    # Garde-fou : si rien de pertinent, on n'invente pas de réponse
    if not nodes or max((n.score or 0) for n in nodes) < SCORE_MIN:
        return ("Aucune information pertinente dans les documents indexés.",
                nodes, [])

    ctx = "\n\n".join(
        f"[page {n.metadata['page']} | {n.metadata['type']}] {n.text}"
        for n in nodes)
    answer = chain.invoke({"context": ctx, "question": question}).strip()
    if not answer:
        answer = "Aucune réponse générée, reformule ta question."
    figures = []
    if any(w in question.lower() for w in FIGURE_WORDS):
        figures = search_figures(question)
    return answer, nodes, figures


def describe_uploaded_image(pil_image):
    """Décrit une image envoyée par l'utilisateur avec LLaVA."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        pil_image.save(f.name)
        path = f.name
    try:
        r = ollama.Client(host=OLLAMA_URL).chat(model="llava:7b", messages=[{
            "role": "user",
            "content": "Décris cette image techniquement en anglais, en une ou deux phrases.",
            "images": [path]}])
    finally:
        os.remove(path)
    return r["message"]["content"]


if __name__ == "__main__":
    print(ask_agent_full("Combien de couches contient l'encodeur du Transformer ?")[0])