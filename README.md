# MaintiDoc : assistant de maintenance (RAG multimodal agentique)

MaintiDoc répond aux questions de maintenance à partir d'une documentation PDF
(texte et figures), consulte l'historique et les tickets des équipements, et crée
des tickets **uniquement après validation humaine**. Il s'utilise depuis un bot Telegram.

## Architecture

```
Telegram ──► bot.py ──► API FastAPI (api.py) ──┬─► agent RAG (LlamaIndex, PGVector, CLIP, Ollama)
 (utilisateur)  (aucun droit propre)    │       ├─► workflow LangGraph (brouillon ► validation ► action)
                                        │       └─► client MCP ──► serveur de maintenance (rôles, tickets)
                                        └─► audit.log (journal d'audit)
```

- **Le bot n'a aucun droit propre.** Il transmet l'identité Telegram ; l'API vérifie
  les permissions côté serveur.
- **Le serveur MCP applique les rôles** (technicien ou lecteur) et vérifie un jeton
  d'approbation lié à l'utilisateur et au contenu exact du ticket.

## Prérequis

- Python 3.12, Docker Desktop (conteneur `pgvector`), Ollama avec les modèles utilisés par l'agent
- Un bot créé avec @BotFather et votre Id Telegram (via @userinfobot)

## Installation

```powershell
cd rag-multimodal
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Créez un fichier `.env` à la racine (il est ignoré par Git, ne le publiez jamais) :

```
TELEGRAM_TOKEN=<jeton fourni par BotFather>
API_URL=http://localhost:8000
API_KEY=<secret long et aléatoire, différent du jeton Telegram>
USERS={"<votre Id Telegram>": "bob"}
```

Générer une clé d'API : `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Lancement

Terminal 1 (API) :

```powershell
docker start pgvector
$env:PYTHONPATH="app"
uvicorn app.api:app --port 8000
```

Terminal 2 (bot, un seul exemplaire) :

```powershell
python app/bot.py
```

Interface de l'API : http://localhost:8000/docs

## Commandes du bot

| Commande | Rôle |
|---|---|
| `/ask question` | Réponse documentée avec les pages sources |
| `/analyze` | Photo avec la légende `/analyze` : description, réponse, figures proches |
| `/history POMPE-01` | Historique des interventions |
| `/tickets POMPE-01` | Tickets ouverts |
| `/create_ticket demande` | Prépare un brouillon, rien n'est créé |
| `/approve` | Valide le brouillon et crée le ticket (technicien uniquement) |
| `/cancel` | Annule le brouillon |

## Sécurité

| Mesure | Fonctionnement |
|---|---|
| Clé d'API | Chaque appel du bot porte `x-api-key` ; sinon `401` |
| Liste blanche | `USERS` associe un Id Telegram à un nom applicatif ; Id inconnu : `403` |
| Rôles | `alice` et `bob` : techniciens ; `claire` : lecteur (ne peut pas créer de ticket) |
| Validation humaine | Le brouillon est à usage unique ; le ticket n'est créé qu'après `/approve` |
| Jeton d'approbation | Lié à l'utilisateur **et** au contenu exact du ticket : tout changement l'invalide |
| Idempotence | Même demande approuvée deux fois : un seul ticket (`déjà créé`) |
| Anti-injection | Les formulations d'attaque connues sont refusées (`400`) |
| Limitation de débit | 10 requêtes par minute et par compte ; au-delà `429` |
| Journal d'audit | `audit.log` (comptes refusés, questions, brouillons, validations) |
| Secrets | `.env`, `audit.log` et `data/` sont exclus de Git |

Le filtre anti-injection repose sur une liste d'expressions : il bloque les attaques
courantes mais ne remplace pas la séparation des droits décrite plus haut.

## Tests

```powershell
pip install pytest
pytest
```

Les 21 tests s'exécutent sans Ollama, sans base de données et sans réseau :
authentification, liste blanche, injection, débit, identité transmise au serveur MCP,
validation humaine, annulation, rôles, jetons d'approbation, idempotence et persistance.

## Captures

| Fonction | Capture |
|---|---|
| Démarrage | ![start](docs/18_telegram_start.png) |
| Historique et tickets | ![history](docs/19_telegram_history.png) |
| Question documentaire | ![ask](docs/20_telegram_ask.png) |
| Création avec validation | ![ticket](docs/21_telegram_ticket.png) |
| Injection refusée | ![injection](docs/22_securite_injection.png) |
| Idempotence | ![idempotence](docs/23_securite_idempotence.png) |
| Limitation de débit | ![debit](docs/24_securite_debit.png) |
| Rôle lecteur | ![lecteur](docs/25_securite_lecteur.png) |
| Analyse d'image | ![analyze](docs/27_telegram_analyze_1.png) ![analyze](docs/27_telegram_analyze_2.png) |

## Limites connues

- Les données de maintenance sont simulées (`app/maintenance_server.py`) et enregistrées
  dans `data/maintenance_state.json`.
- La description d'image est produite en anglais par le modèle de vision.
- L'analyse d'image et les questions sont lentes sur un PC sans GPU (1 à 3 minutes).
- Derrière un pare-feu qui inspecte le TLS, le bot Telegram nécessite un réseau sans
  inspection ou le certificat racine du pare-feu.

Voir aussi : [Etapes 1 a 3 (interface Streamlit, RAG)](README_etapes_1_3.md)
