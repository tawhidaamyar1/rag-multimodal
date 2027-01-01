import hashlib, json, os
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("maintenance")

# Données simulées
HISTORY = {
    "POMPE-01": [
        {"date": "2026-10-02", "action": "Remplacement joint", "tech": "alice"},
        {"date": "2026-11-15", "action": "Voyant orange : surchauffe moteur", "tech": "bob"},
    ],
    "CONV-02": [{"date": "2026-09-20", "action": "Graissage roulements", "tech": "alice"}],
}
TICKETS = {"POMPE-01": [{"id": "T-100", "title": "Surchauffe moteur", "status": "ouvert"}], "CONV-02": []}
ROLES = {"alice": "technicien", "bob": "technicien", "claire": "lecteur"}
CREATED = {}  
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "..", "data", "maintenance_state.json")
ROLES = {"alice": "technicien", "bob": "technicien", "claire": "lecteur"}
CREATED = {}  # clé d'idempotence -> id ticket

# MAINTENANCE_STATE : autre fichier d'état, pour évaluer sans toucher aux vrais tickets
STATE = os.getenv("MAINTENANCE_STATE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "data", "maintenance_state.json")


def _load():
    """Recharge les tickets enregistrés (persistance entre deux appels MCP)."""
    global TICKETS, CREATED
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
        TICKETS, CREATED = d["tickets"], d["created"]
    except (OSError, ValueError, KeyError):
        pass


def _save():
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump({"tickets": TICKETS, "created": CREATED}, f,
                  ensure_ascii=False, indent=2)


_load()


def approval_token(user, equipment_id, title, description):
    """Jeton lié à l'utilisateur ET au contenu exact du ticket."""
    raw = f"{user}|{equipment_id}|{title}|{description}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


@mcp.tool()
def get_equipment_history(equipment_id: str, user: str) -> str:
    """Historique des interventions d'un équipement."""
    if user not in ROLES:
        return json.dumps({"error": "utilisateur non autorisé"})
    return json.dumps(HISTORY.get(equipment_id, []), ensure_ascii=False)


@mcp.tool()
def get_open_tickets(equipment_id: str, user: str) -> str:
    """Tickets ouverts d'un équipement."""
    if user not in ROLES:
        return json.dumps({"error": "utilisateur non autorisé"})
    return json.dumps(TICKETS.get(equipment_id, []), ensure_ascii=False)


@mcp.tool()
def create_ticket(equipment_id: str, title: str, description: str,
                  user: str, approval_token_value: str) -> str:
    """Crée un ticket. Exige le rôle technicien et un jeton d'approbation valide."""
    if ROLES.get(user) != "technicien":
        return json.dumps({"error": "permission refusée : rôle technicien requis"})
    expected = approval_token(user, equipment_id, title, description)
    if approval_token_value != expected:
        return json.dumps({"error": "approbation invalide ou contenu modifié"})
    key = expected  # idempotence : même contenu + même user = même ticket
    if key in CREATED:
        return json.dumps({"status": "déjà créé", "id": CREATED[key]})
    tid = f"T-{101 + len(CREATED)}"
    CREATED[key] = tid
    TICKETS.setdefault(equipment_id, []).append({"id": tid, "title": title, "status": "ouvert"})
    _save()
    return json.dumps({"status": "créé", "id": tid})


@mcp.tool()
def issue_approval_token(equipment_id: str, title: str, description: str, user: str) -> str:
    """Émet le jeton APRÈS clic d'approbation humaine dans l'interface."""
    return approval_token(user, equipment_id, title, description)


if __name__ == "__main__":
    mcp.run()