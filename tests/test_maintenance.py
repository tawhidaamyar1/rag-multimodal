"""Tests du serveur de maintenance (outils MCP) : rôles, jeton d'approbation, idempotence, persistance."""
import copy
import json

import pytest

import maintenance_server as ms
# État initial fixe : indépendant de data/maintenance_state.json chargé à l'import
DEPART = {"POMPE-01": [{"id": "T-100", "title": "Surchauffe moteur", "status": "ouvert"}],
          "CONV-02": []}

@pytest.fixture(autouse=True)
def etat_propre(tmp_path, monkeypatch):
    monkeypatch.setattr(ms, "STATE", str(tmp_path / "etat.json"))
    monkeypatch.setattr(ms, "TICKETS", copy.deepcopy(DEPART))
    monkeypatch.setattr(ms, "CREATED", {})


def creer(user, titre="Intervention", desc="Voyant orange", jeton=None):
    if jeton is None:
        jeton = ms.issue_approval_token("POMPE-01", titre, desc, user)
    return json.loads(ms.create_ticket("POMPE-01", titre, desc, user, jeton))


def test_utilisateur_inconnu_refuse():
    assert "error" in json.loads(ms.get_equipment_history("POMPE-01", "mallory"))
    assert "error" in json.loads(ms.get_open_tickets("POMPE-01", "mallory"))


def test_lecteur_peut_lire():
    assert len(json.loads(ms.get_equipment_history("POMPE-01", "claire"))) == 2


def test_lecteur_ne_peut_pas_creer():
    res = creer("claire")
    assert "permission refusée" in res["error"]
    assert len(ms.TICKETS["POMPE-01"]) == 1


def test_jeton_invalide():
    res = creer("bob", jeton="0000000000000000")
    assert "approbation invalide" in res["error"]


def test_contenu_modifie_apres_approbation():
    jeton = ms.issue_approval_token("POMPE-01", "Titre", "Description approuvée", "bob")
    res = creer("bob", titre="Titre", desc="Description modifiée", jeton=jeton)
    assert "approbation invalide" in res["error"]


def test_jeton_lie_a_l_utilisateur():
    jeton_alice = ms.issue_approval_token("POMPE-01", "Titre", "Desc", "alice")
    res = creer("bob", titre="Titre", desc="Desc", jeton=jeton_alice)
    assert "approbation invalide" in res["error"]


def test_creation_technicien():
    res = creer("bob")
    assert res == {"status": "créé", "id": "T-101"}
    assert [t["id"] for t in ms.TICKETS["POMPE-01"]] == ["T-100", "T-101"]


def test_idempotence():
    premier = creer("bob")
    second = creer("bob")
    assert second["status"] == "déjà créé"
    assert second["id"] == premier["id"]
    assert len(ms.TICKETS["POMPE-01"]) == 2


def test_persistance(monkeypatch):
    creer("bob")
    monkeypatch.setattr(ms, "TICKETS", copy.deepcopy(DEPART))  # simule un redémarrage
    monkeypatch.setattr(ms, "CREATED", {})
    ms._load()
    assert [t["id"] for t in ms.TICKETS["POMPE-01"]] == ["T-100", "T-101"]
