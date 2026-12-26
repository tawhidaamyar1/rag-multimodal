"""Génère docs_deliverables/qa_maintenance.pdf à partir de data/qa/qa_maintenance.json.

Ce PDF ne doit PAS être indexé dans PGVector : il contient les questions de test et leurs
réponses, ce qui fausserait l'évaluation du reranker.
"""
import re
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from build_dataset import QA_FILE, ROOT, load_facts, load_qa

OUT = ROOT / "docs_deliverables" / "qa_maintenance.pdf"
TITLES = {"fiche_pompe01": "Fiche technique POMPE-01 (pompe centrifuge)",
          "fiche_conv02": "Fiche technique CONV-02 (convoyeur à bande)",
          "procedure_securite": "Procédure de sécurité et consignation"}

base = getSampleStyleSheet()
TITLE = ParagraphStyle("t", parent=base["Title"], fontSize=18, spaceAfter=6)
SUB = ParagraphStyle("s", parent=base["Normal"], alignment=TA_CENTER, textColor=colors.grey)
H2 = ParagraphStyle("h", parent=base["Heading2"], textColor=colors.HexColor("#0f2b46"),
                    spaceBefore=14, spaceAfter=6)
Q = ParagraphStyle("q", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10.5, leading=14)
A = ParagraphStyle("a", parent=base["Normal"], fontSize=10.5, leading=14, leftIndent=14)
SRC = ParagraphStyle("src", parent=base["Normal"], fontSize=8.5, leading=11, leftIndent=14,
                     textColor=colors.HexColor("#555555"))


def escape(text):
    """Échappe le XML et colle la ponctuation double française au mot précédent."""
    return re.sub(r" (?=[?!:;»])", "\u00a0", xml_escape(text))


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(2 * cm, 1.2 * cm, "MaintiDoc - Questions/réponses de maintenance")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
    canvas.restoreState()


def main():
    facts = load_facts()
    qa = load_qa(QA_FILE, facts)
    story = [Paragraph("Questions/réponses de maintenance", TITLE),
             Paragraph(f"{len(qa)} paires couvrant les {len(facts)} faits des 3 documents de "
                       "maintenance MaintiDoc. Données de fine-tuning du reranker.", SUB),
             Spacer(1, 8)]
    number = 0
    for doc, title in TITLES.items():
        story.append(Paragraph(escape(title), H2))
        for item in (i for i in qa if i["doc"] == doc):
            number += 1
            story.append(KeepTogether([
                Paragraph(f"Q{number}. {escape(item['question'])}", Q),
                Paragraph(f"<b>Réponse :</b> {escape(item['answer'])}", A),
                Paragraph(f"Source : {escape(doc)}, section « {escape(item['section'])} », "
                          f"{escape(item['label'])}", SRC),
                Spacer(1, 8)]))
    OUT.parent.mkdir(exist_ok=True)
    SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                      topMargin=1.8 * cm, bottomMargin=2 * cm, title="Questions/réponses de maintenance",
                      author="MaintiDoc").build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"{number} paires -> {OUT}")


if __name__ == "__main__":
    main()
