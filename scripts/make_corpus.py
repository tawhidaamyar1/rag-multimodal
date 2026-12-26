import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table

OUT = "data/maintenance"
os.makedirs(OUT, exist_ok=True)
S = getSampleStyleSheet()

DOCS = {
 "fiche_pompe01": ("Fiche technique POMPE-01 (pompe centrifuge)", [
  ("Voyants", [
   ("Voyant orange", "Surchauffe moteur. Couper l'alimentation, attendre 15 minutes, vérifier le niveau de liquide de refroidissement, puis signaler si le voyant persiste."),
   ("Voyant rouge", "Défaut critique : pression d'huile basse ou court-circuit. Arrêt immédiat, appeler un technicien habilité."),
   ("Voyant vert clignotant", "Démarrage en cours, aucune action requise."),
  ]),
  ("Maintenance préventive", [
   ("Joint d'arbre", "Remplacer tous les 6 mois ou après 4000 heures de fonctionnement."),
   ("Roulements", "Graisser tous les 3 mois avec une graisse lithium NLGI 2."),
   ("Filtre d'aspiration", "Nettoyer chaque mois, remplacer chaque année."),
  ]),
  ("Pannes courantes", [
   ("Vibrations anormales", "Vérifier l'alignement de l'arbre et l'état des roulements. Resserrer les fixations."),
   ("Débit insuffisant", "Contrôler le filtre d'aspiration et la présence d'air dans le circuit (amorçage)."),
   ("Fuite au joint", "Remplacer le joint d'arbre. Ne jamais serrer à chaud."),
  ])]),
 "fiche_conv02": ("Fiche technique CONV-02 (convoyeur à bande)", [
  ("Voyants", [
   ("Voyant orange", "Surcharge de bande. Réduire la charge, vérifier la tension de la bande."),
   ("Voyant rouge", "Arrêt d'urgence activé. Libérer le bouton d'arrêt après contrôle visuel de la zone."),
  ]),
  ("Maintenance préventive", [
   ("Roulements des rouleaux", "Graisser toutes les 500 heures."),
   ("Tension de la bande", "Contrôler chaque semaine, ajuster au tendeur à vis."),
   ("Moteur d'entraînement", "Vérifier les connexions électriques tous les 6 mois."),
  ]),
  ("Pannes courantes", [
   ("Bande qui dévie", "Réaligner les rouleaux de guidage et recentrer la charge."),
   ("Patinage de la bande", "Augmenter la tension et nettoyer le tambour moteur."),
   ("Bruit de grincement", "Graisser les roulements, vérifier l'usure des rouleaux."),
  ])]),
 "procedure_securite": ("Procédure de sécurité et consignation", [
  ("Consignation", [
   ("Étape 1", "Informer le responsable et arrêter l'équipement par la procédure normale."),
   ("Étape 2", "Couper l'alimentation électrique et verrouiller avec un cadenas personnel."),
   ("Étape 3", "Vérifier l'absence de tension avant toute intervention."),
  ]),
  ("Équipements de protection", [
   ("Gants", "Obligatoires pour toute manipulation de graisse ou de pièces chaudes."),
   ("Lunettes", "Obligatoires lors du nettoyage et du remplacement de joints."),
  ]),
  ("Signalement", [
   ("Ticket", "Toute anomalie persistante doit faire l'objet d'un ticket de maintenance validé par un humain."),
  ])]),
}

for name, (title, sections) in DOCS.items():
    doc = SimpleDocTemplate(f"{OUT}/{name}.pdf", pagesize=A4)
    el = [Paragraph(title, S["Title"]), Spacer(1, 12)]
    for sec, rows in sections:
        el.append(Paragraph(sec, S["Heading2"]))
        t = Table([[Paragraph(a, S["Normal"]), Paragraph(b, S["Normal"])] for a, b in rows],
                  colWidths=[110, 370])
        t.setStyle([("GRID", (0, 0), (-1, -1), 0.5, "grey"), ("VALIGN", (0, 0), (-1, -1), "TOP")])
        el += [t, Spacer(1, 12)]
    doc.build(el)
    print("créé", f"{OUT}/{name}.pdf")