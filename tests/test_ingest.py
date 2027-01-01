"""Indexation : noms de source et tableaux à cellules fusionnées."""
import ingest


def test_nom_de_source():
    assert ingest.safe_name("manuel_pompe_summit.pdf") == "manuel_pompe_summit"
    assert ingest.safe_name("..\\..\\Notice d'entretien (1).pdf") == "Notice_d_entretien_1"
    assert ingest.safe_name("???.pdf") == "document"


def test_cellule_fusionnee_garde_son_symptome():
    texte = ingest.table_text([
        ["", "Symptôme", "", "Cause", "Solution"],
        ["Pas de\nliquide", None, None, "\uf0b7 Non amorcée.", "Amorcer."],
        [None, None, None, "Rotation inversée.", "Intervertir les fils."],
        [None, None, None, None, None]])
    assert texte.splitlines() == ["Symptôme | Cause | Solution",
                                  "Pas de liquide | Non amorcée. | Amorcer.",
                                  "Pas de liquide | Rotation inversée. | Intervertir les fils."]
