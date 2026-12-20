"""Configuration des tests : aucun modèle, aucun Ollama, aucune base n'est nécessaire.

Les modules lourds (agent, clip_search, workflow, mcp_client) sont remplacés
par des doublures avant l'import de l'API.
"""
import json
import os
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

os.environ["API_KEY"] = "cle-de-test"
os.environ["USERS"] = json.dumps({"1001": "bob", "1002": "claire"})

CALLS = []  # appels MCP reçus par la doublure


class _Node:
    def __init__(self):
        self.metadata = {"page": 3, "type": "text"}
        self.score = 0.63


class _Graph:
    def invoke(self, *args, **kwargs):
        return {"final": "Aucun équipement détecté."}


def _stub(name, **attrs):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module


def _fake_call_tool(tool, **args):
    CALLS.append((tool, args))
    return [{"date": "2026-10-02", "action": "Remplacement joint", "tech": "alice"}]


_stub("agent",
      ask_agent_full=lambda q: ("L'encodeur contient 6 couches.", [_Node()], None),
      describe_uploaded_image=lambda img: "schéma")
_stub("clip_search", search_by_image=lambda pil, k=2: [])
_stub("workflow", graph=_Graph())
_stub("mcp_client", call_tool=_fake_call_tool)


@pytest.fixture
def api():
    import api as api_module
    api_module.HITS.clear()
    api_module.THREADS.clear()
    CALLS.clear()
    return api_module


@pytest.fixture
def client(api):
    from fastapi.testclient import TestClient
    return TestClient(api.app)


@pytest.fixture
def headers():
    return {"x-api-key": "cle-de-test"}


@pytest.fixture
def calls():
    return CALLS
