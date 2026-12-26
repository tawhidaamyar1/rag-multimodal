"""Schémas de la réponse structurée (étape 2)."""
from typing import Literal, Optional

from pydantic import BaseModel, Field


class LLMAnswer(BaseModel):
    """Ce que le LLM a le droit de produire : il cite des identifiants de passages (P1, P2...)."""
    answer: str
    passages: list[str] = Field(description="Identifiants des passages utilisés")


class Citation(BaseModel):
    source: str
    page: int
    type: str
    excerpt: str


class StructuredAnswer(BaseModel):
    answer: str
    confidence: Literal["haute", "moyenne", "faible"]
    score: float = Field(ge=0, le=1, description="Score du reranker pour le meilleur passage")
    citations: list[Citation] = []
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
