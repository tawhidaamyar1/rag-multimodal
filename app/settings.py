"""Paramètres de connexion : valeurs locales par défaut, surchargées par Docker Compose."""
import os

PG = dict(host=os.getenv("PG_HOST", "localhost"),
          port=int(os.getenv("PG_PORT", "5433")),
          user=os.getenv("PG_USER", "postgres"),
          password=os.getenv("PG_PASSWORD", "postgres"),
          database=os.getenv("PG_DATABASE", "ragdb"))
OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
