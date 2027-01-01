# Script de la vidéo de démonstration

Texte des sous-titres de la vidéo, avec les temps de début.

| Temps | Texte |
|---|---|
| 0:00 | Bonjour. Voici MaintiDoc, un assistant qui aide les techniciens de maintenance à trouver une réponse dans la documentation, et à préparer un ticket. |
| 0:11 | La question passe par une recherche hybride, puis par un reranker que nous avons fine-tuné. Un modèle local rédige la réponse. Pour les tickets, LangGraph prépare un brouillon et attend une validation humaine. |
| 0:27 | Nous avons indexé un vrai manuel de pompe, du fabricant Summit Pump. L'application extrait le texte et les tableaux, et décrit les images. |
| 0:39 | Voici l'interface. Les modèles tournent en local. |
| 0:44 | La base vectorielle contient maintenant cent quatre-vingt-deux passages. Chacun est représenté par un vecteur. |
| 0:53 | Nous posons une question sur ce manuel : la pompe ne délivre pas de liquide. |
| 1:03 | L'assistant donne les cinq causes du manuel, avec leurs solutions, et un niveau de confiance. |
| 1:10 | La citation indique le document et la page vingt-trois. Le technicien peut ouvrir le manuel et vérifier. |
| 1:19 | Maintenant une question ambiguë : un voyant orange, sans préciser la machine. |
| 1:28 | Deux équipements ont un voyant orange. L'assistant ne devine pas : il demande lequel. |
| 1:36 | Nous précisons l'équipement. |
| 1:44 | Cette fois, il donne la conduite à tenir. |
| 1:48 | Et il cite la fiche de la pompe. |
| 1:52 | Et si l'information n'existe pas ? Nous demandons le prix d'une pièce. |
| 2:02 | L'assistant répond qu'il ne sait pas. Il n'invente pas de prix. |
| 2:08 | On peut aussi envoyer une image. Voici des captures du bot Telegram : le modèle LLaVA décrit la figure envoyée. |
| 2:18 | Passons aux tickets. Bob est technicien. Il signale le voyant orange de la pompe. |
| 2:31 | Le système consulte les tickets ouverts et prépare un brouillon. À ce stade, rien n'est créé : le workflow est en pause. |
| 2:41 | Bob approuve. |
| 2:46 | Le ticket est créé par le serveur MCP. |
| 2:50 | Claire a seulement un rôle de lecteur. Elle fait la même demande. |
| 3:05 | Elle peut voir le brouillon. |
| 3:10 | Elle approuve quand même. |
| 3:16 | Mais le serveur refuse la création : il faut le rôle de technicien. |
| 3:21 | Le bot Telegram propose aussi l'historique, les tickets, le brouillon et la validation. |
| 3:29 | Côté sécurité, les tentatives d'injection connues sont refusées, et le nombre de requêtes est limité. |
| 3:37 | Nous avons comparé quatre configurations sur le même jeu de test. Sur les questions rédigées, la version deux fait mieux que la version un, mais le modèle de base reste devant. Avec six faits de test, ces écarts ne sont pas significatifs. |
| 3:54 | Soixante-sept tests automatisés vérifient l'application. Ils passent tous. |
| 4:02 | Les principales limites sont la petite taille du corpus d'entraînement, et la lenteur sans carte graphique. Merci pour votre attention. |
