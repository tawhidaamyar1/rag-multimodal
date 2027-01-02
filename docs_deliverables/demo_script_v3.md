# Script de la vidéo de démonstration : manuel Summit, reranker v3

Texte des sous-titres de la vidéo, avec les temps de début.

| Temps | Texte |
|---|---|
| 0:00 | Voici MaintiDoc, un assistant pour les techniciens de maintenance. Cette démonstration porte sur un vrai manuel de pompe, du fabricant Summit. |
| 0:10 | La question passe par une recherche hybride, puis par le reranker v3, entraîné aussi sur une partie de ce manuel. Un modèle local rédige la réponse. |
| 0:21 | Voici l'interface. Les modèles tournent en local. |
| 0:26 | La base vectorielle contient 182 passages, dont 140 viennent du manuel Summit. |
| 0:33 | Première question : la température maximale des roulements. |
| 0:42 | La réponse est 79 °C, avec une confiance haute. |
| 0:46 | La citation donne le document et la page 14. Le technicien peut vérifier. |
| 0:52 | Le technicien peut poser la même question depuis son téléphone. Le bot donne la même réponse, avec la source. |
| 1:00 | Pour afficher des figures, nous désactivons la réponse structurée. |
| 1:06 | Nous demandons un schéma de la pompe. |
| 1:13 | CLIP retrouve des schémas du manuel proches de la demande. |
| 1:18 | Nous pouvons aussi envoyer une image, avec une question sur une pièce du schéma. |
| 1:30 | Le port d'expulsion doit être à six heures, donc vers le bas. La réponse vient du texte du manuel, page 42, celle du schéma. |
| 1:39 | CLIP retrouve le même schéma dans le manuel, avec une similarité de 1,00, puis un schéma proche, à 0,89. |
| 1:47 | Passons aux tickets. Le technicien signale que l'huile de la pompe est trouble. |
| 1:59 | Un brouillon est prêt, avec la réponse du manuel. À ce stade, rien n'est créé : le système attend une validation. |
| 2:07 | Le technicien approuve. |
| 2:13 | Le ticket est créé par le serveur MCP. |
| 2:16 | Sur des pages jamais vues, la v3 obtient 0,832 contre 0,826 pour la v2. L'écart est trop faible pour conclure à un gain. La v2 reste la version par défaut. |
| 2:28 | Les principales limites sont le petit nombre de documents et la lenteur sans carte graphique. Merci pour votre attention. |
