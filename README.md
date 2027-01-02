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
| `/ask question` | Réponse structurée : confiance, documents et pages cités |
| `/analyze question` | Photo avec cette légende : description, puis réponse sourcée ou demande de précision |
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

## Étape 2 : recherche hybride, reranker fine-tuné et réponse structurée

```
question ─► PGVector (BGE-M3) + BM25 ─► fusion RRF ─► reranker ─► Qwen2.5 (sortie JSON) ─► validation Pydantic
```

| Rôle | Modèle |
|---|---|
| Embeddings | `BAAI/bge-m3` |
| Reranker de base | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (multilingue) |
| Reranker fine-tuné | `models/reranker-v1` : même modèle, embeddings gelés, 2 époques sur 1200 paires |
| Génération | `qwen2.5:3b` (Ollama) |

La réponse contient un niveau de confiance (tiré du score du reranker), des citations prises
dans les passages réellement retrouvés, et une question de clarification quand plusieurs
équipements correspondent (exemple : « voyant orange » sans préciser la machine).
Elle est disponible dans `POST /ask_v2` et dans l'onglet Assistant de Streamlit.

### Commandes

```powershell
python scripts/make_corpus.py                       # génère les 3 fiches PDF
$env:PYTHONPATH="app"
python -c "from ingest import ingest; ingest('data/maintenance/fiche_pompe01.pdf')"  # une fois par PDF
python scripts/build_dataset.py --n 1200
python scripts/train_reranker.py --version v1       # environ 4 minutes sur CPU
python scripts/eval_reranker.py                     # écrit results/reranker_report.md
```

`models/` et `data/rerank/` ne sont pas versionnés. Sans modèle fine-tuné, l'application
utilise le reranker de base et le signale dans `audit.log`.

### Résultats de la version 1

60 questions sur 6 faits de test, absents de l'entraînement
([rapport complet](results/reranker_report.md)) :

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Hybride (vectoriel + BM25), sans reranker | 0.993 | 0.992 |
| Hybride + reranker de base | 0.990 | 1.000 |
| Hybride + reranker fine-tuné (v1) | 0.997 | 1.000 |

**Le gain du fine-tuning n'est pas démontré.** Les trois configurations sont presque au maximum
et les écarts sont trop faibles pour être significatifs sur 6 faits. Le corpus est trop petit
et trop facile pour les départager.

### Version 2 : ajout de questions/réponses rédigées

`data/qa/qa_maintenance.json` contient 69 questions/réponses en langage naturel (dont quelques-unes
en anglais), 3 par fait. Elles ont été rédigées avec l'aide d'une IA à partir des fiches et n'ont
pas été relues par un technicien. Version lisible :
[docs_deliverables/qa_maintenance.pdf](docs_deliverables/qa_maintenance.pdf).
**Ne pas indexer ce PDF** : il contient les questions de test et leurs réponses.

```powershell
python scripts/make_qa_pdf.py
python scripts/build_dataset.py --n 1200 --qa data/qa/qa_maintenance.json   # écrit data/rerank/qa/
python scripts/train_reranker.py --version v2 --data data/rerank/qa          # environ 6 minutes sur CPU
python scripts/eval_reranker.py --versions v1 v2 --data data/rerank/qa --out results/reranker_report_v2.md
```

La séparation par fait est la même que pour la v1 : 42 questions pour l'entraînement, 9 pour la
validation, 18 pour le test. Les passages positifs sont les noeuds PGVector qui contiennent le fait.
Comme un noeud contient souvent plusieurs faits, le texte des faits de test et de validation est
retiré des passages d'entraînement. Le reranker apprend sur les questions et les passages ; les
réponses rédigées servent de référence mais ne sont pas utilisées par l'entraînement.

Même test pour toutes les configurations ([rapport complet](results/reranker_report_v2.md)) :

| Configuration | Rédigées (18) nDCG@5 | Rédigées (18) MRR@10 | Gabarits (60) nDCG@5 | Gabarits (60) MRR@10 | Ensemble (78) nDCG@5 | Ensemble (78) MRR@10 |
|---|---|---|---|---|---|---|
| Hybride (vectoriel + BM25), sans reranker | 0.833 | 0.840 | 0.993 | 0.992 | 0.956 | 0.957 |
| Hybride + reranker de base | 0.966 | 0.944 | 0.990 | 1.000 | 0.984 | 0.987 |
| Hybride + reranker fine-tuné (v1) | 0.897 | 0.944 | 0.997 | 1.000 | 0.974 | 0.987 |
| Hybride + reranker fine-tuné (v2) | 0.933 | 0.944 | 0.999 | 1.000 | 0.984 | 0.987 |

- **Le reranking aide sur les questions naturelles** : toutes les versions du reranker y dépassent
  la recherche hybride seule.
- **La v2 fait mieux que la v1** sur les questions rédigées (nDCG@5 meilleur sur 5 questions, moins
  bon sur 1, égal sur 12).
- **Aucune version fine-tunée ne dépasse le modèle de base** sur ces questions. La v1, entraînée
  uniquement sur des gabarits, a perdu en généralisation ; la v2 n'en récupère qu'une partie.
- Avec 18 questions sur 6 faits, ces écarts sont indicatifs et non significatifs.

### Choix du reranker

L'application (`/ask_v2` et Streamlit) utilise la **v2** par défaut. La variable d'environnement
`RERANKER_VERSION` accepte `base`, `v1` ou `v2` ; toute autre valeur provoque une erreur :

```powershell
$env:RERANKER_VERSION="base"     # avant de lancer uvicorn, streamlit ou docker compose
```

La v2 est la meilleure des versions fine-tunées, mais le modèle de base obtient un meilleur nDCG@5
sur les questions rédigées (tableau ci-dessus). La version chargée est inscrite dans `audit.log`.

### Expérience v3 : un vrai manuel constructeur

La v3 ajoute à l'entraînement 495 paires tirées du manuel d'une pompe Summit (59 pages). Test sur
48 questions portant sur des pages jamais vues, avec 182 passages dans la base
([rapport complet](results/reranker_report_v3.md)) :

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Sans reranker | 0.739 | 0.750 |
| Reranker de base | 0.815 | 0.852 |
| v1 | 0.827 | 0.850 |
| v2 | 0.826 | 0.859 |
| v3 | 0.832 | 0.843 |

L'écart entre v3 et v2 (+0.006, intervalle à 95 % [-0.039 ; +0.072]) est trop faible pour conclure à
un gain : la **v2 reste la version par défaut**. Ces chiffres ne se comparent pas aux tableaux
précédents, mesurés avec 42 passages. Les questions ont été rédigées avec l'aide d'une IA et n'ont
pas été relues par un technicien.

Le manuel et le modèle ne sont pas versionnés. Une fois le manuel indexé et la v3 entraînée
(commandes dans `scripts/exp_v3.py`) :

```powershell
streamlit run scripts/streamlit_v3.py --server.port 8503     # interface avec la v3
python scripts/api_v3.py                                     # API avec la v3, pour le bot Telegram
```

### Limites de l'étape 2

- Corpus très petit : 23 faits (14 entraînement, 3 validation, 6 test).
- Questions générées par gabarits, non vérifiées par un humain. Un échantillon à relire est
  produit dans `data/rerank/review_sample.csv`.
- L'intitulé du fait figure dans chaque question générée par gabarit, ce qui avantage la recherche lexicale.
- Perte d'entraînement presque nulle : le modèle a probablement mémorisé les faits vus.
- Le LLM choisit les passages cités : le texte cité est toujours réel, mais ce n'est pas toujours
  le passage le plus utile.
- Les seuils de confiance (0,7 et 0,4) sont fixés à la main et ne sont pas calibrés.

## Déploiement (Docker Compose)

`docker-compose.yml` lance `pgvector`, `api` et `bot`. Ollama reste sur l'hôte et est joint par
`host.docker.internal:11434`. Les secrets viennent de `.env` (`env_file`) ; `.dockerignore`
n'autorise que `app/` et `requirements.txt`, donc aucun secret n'entre dans les images.

```powershell
docker compose build                # prévoir plusieurs Go libres (PyTorch CPU)
docker compose up -d --wait pgvector
```

La base Compose est nouvelle et vide (port hôte 5434, pour ne pas gêner l'ancien conteneur
`pgvector` sur 5433). Copier l'index existant :

```powershell
docker exec pgvector pg_dump -U postgres --clean --if-exists -f /tmp/ragdb.sql ragdb
docker cp pgvector:/tmp/ragdb.sql "$env:TEMP\ragdb.sql"
docker compose cp "$env:TEMP\ragdb.sql" pgvector:/tmp/ragdb.sql
docker compose exec pgvector psql -q -U postgres -d ragdb -f /tmp/ragdb.sql
```

Arrêter ensuite l'API et le bot lancés à la main (port 8000, un seul bot par jeton), puis :

```powershell
docker compose up -d
docker compose ps
docker compose logs -f api
```

- Les modèles déjà téléchargés sur l'hôte (BGE-M3, CLIP, reranker) sont montés en lecture seule et
  le conteneur ne télécharge rien : lancer l'API une fois sur l'hôte avant d'utiliser Compose.
- `models/`, `images/` et `data/` sont montés aussi.
- `docker compose config` affiche les valeurs de `.env` : utiliser `docker compose config --quiet`.
- `audit.log` est écrit dans le conteneur et disparaît quand celui-ci est recréé.

## Tests

```powershell
pip install pytest
pytest
```

Les 67 tests s'exécutent sans Ollama, sans base de données et sans réseau :
authentification, liste blanche, injection, débit, identité transmise au serveur MCP,
validation humaine, annulation, rôles, jetons d'approbation, idempotence, persistance,
`/ask_v2`, métriques, séparation entraînement/test, clarification et citations.

## Démonstration

Vidéos sous-titrées, sans son :

- [demo_maintidoc_v3_summit.mp4](docs_deliverables/demo_maintidoc_v3_summit.mp4) : manuel Summit, reranker v3, image, ticket
- [demo_maintidoc_v2_sans_voix.mp4](docs_deliverables/demo_maintidoc_v2_sans_voix.mp4) : présentation générale, reranker v2

Les PDF chargés dans
Streamlit sont copiés dans `data/manuels/`, non versionné (documents de fabricants).

## Captures

| Fonction | Capture |
|---|---|
| Démarrage | ![start](docs/18_telegram_start.png) |
| Historique et tickets | ![history](docs/19_telegram_history.png) |
| Création avec validation | ![ticket](docs/21_telegram_ticket.png) |
| Injection refusée | ![injection](docs/22_securite_injection.png) |
| Idempotence | ![idempotence](docs/23_securite_idempotence.png) |
| Limitation de débit | ![debit](docs/24_securite_debit.png) |
| Rôle lecteur | ![lecteur](docs/25_securite_lecteur.png) |
| Analyse d'image | ![analyze](docs/27_telegram_analyze_1.png) ![analyze](docs/27_telegram_analyze_2.png) |

## Limites connues

- Les données de maintenance sont simulées (`app/maintenance_server.py`) et enregistrées
  dans `data/maintenance_state.json`.
- L'historique et les rôles MCP sont codés en dur. Seuls les tickets créés sont enregistrés ;
  les brouillons en attente (LangGraph) sont en mémoire et perdus au redémarrage de l'API.
- Faute de GPU, les modèles de vision sont petits : `llava:7b` décrit les figures à l'indexation,
  `qwen2.5vl:3b` lit les images envoyées (`ollama pull qwen2.5vl:3b`).
- Le modèle de vision ne dit pas de façon fiable quel voyant est allumé : l'application le demande.
- La description d'image est parfois produite en anglais par le modèle de vision.
- L'idempotence porte sur le contenu exact du ticket : si le modèle reformule sa réponse, une même
  demande peut créer un second ticket.
- L'analyse d'image et les questions sont lentes sur un PC sans GPU (1 à 3 minutes).
- Derrière un pare-feu qui inspecte le TLS, le bot Telegram nécessite un réseau sans
  inspection ou le certificat racine du pare-feu.

Voir aussi : [Etapes 1 a 3 (interface Streamlit, RAG)](README_etapes_1_3.md)
