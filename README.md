## Captures d'écran

### Interface MaintiDoc
![Interface](docs/01_interface.png)

### Base vectorielle (PGVector) : 25 textes, 1 tableau, 4 images
![Base vectorielle](docs/02_base_vectorielle.png)

### Chunks et embeddings
![Chunks](docs/03_chunks_embeddings.png)

### Question : nombre de couches de l'encodeur
![Question texte](docs/04_question_texte.png)

### Question : score BLEU
![Question BLEU](docs/05_question_bleu.png)

### Recherche de figures (CLIP)
![Figures CLIP](docs/06_figures_clip.png)

### Question avec une image (LLaVA + CLIP)
![Image envoyée et description](docs/09_question_image.png)
![Figures proches](docs/10_figures_image.png)
![Réponse et sources](docs/11_reponse_image.png)

## Étape 3 : orchestration agentique et MCP

Graphe LangGraph : détection de l'équipement → RAG → historique (serveur MCP) → brouillon de ticket → **pause d'approbation humaine** → création.

- Serveur MCP (`app/maintenance_server.py`) : `get_equipment_history`, `get_open_tickets`, `create_ticket`.
- Contrôles côté serveur : rôle « technicien » requis, jeton d'approbation lié à l'utilisateur et au contenu exact du ticket.
- Interface : onglet « Tickets » de Streamlit (boutons Approuver / Annuler).

### Brouillon en pause (approbation humaine requise)
![Brouillon](docs/12_ticket_brouillon.png)

### Ticket créé après approbation
![Ticket créé](docs/13_ticket_cree.png)

### Annulation : aucun ticket créé
![Annulé](docs/14_ticket_annule.png)

### Permission refusée (utilisateur lecteur)
![Permission refusée](docs/15_permission_refusee.png)

### Limites
- Le serveur MCP est relancé à chaque appel : l'état (idempotence) n'est pas persistant.
- `issue_approval_token` est exposé pour la démo ; en production, le jeton viendrait d'une API d'authentification.
- Le modèle 3b gère mal l'appel d'outils : le routage est fait par les nœuds du graphe.
- Sans fiche de maintenance indexée, la réponse documentaire indique « Aucune information pertinente ».