import json
from sf3.controles import charger, controler

VALIDE = {
    "scenario": "S2",
    "capacites": [{"id": "CAP-001", "nom": "Naviguer", "fonctions": ["FCT-001", "FCT-002"]}],
    "fonctions": [{"id": "FCT-001", "nom": "Acquérir position"}, {"id": "FCT-002", "nom": "Calculer trajectoire"}],
    "echanges": [{"id": "EXC-001", "nom": "Position", "source_fct": "FCT-001", "cible_fct": "FCT-002"}],
    "exigences": [{"id": "REQ-001", "nom": "Calcul rapide", "texte": "Le système doit calculer en < 2 s."}],
    "liens": [{"exigence": "REQ-001", "fonction": "FCT-002"}],
}

def etat(**modifs):
    d = json.loads(json.dumps(VALIDE)); d.update(modifs)
    e, r = charger(json.dumps(d)); assert e, r.pour_agent(); return e

def codes(r): return {a.code for a in r.anomalies}

def test_etat_valide():
    assert controler(etat()).ok

def test_format_invalide_bloque():
    _, r = charger('{"scenario": "S2", "fonctions": [{"id": "F1", "nom": "x"}]}')
    assert r.bloquant and "FORMAT" in codes(r)

def test_json_casse_bloque():
    _, r = charger("pas du json")
    assert r.bloquant

def test_doublon():
    r = controler(etat(fonctions=VALIDE["fonctions"] + [{"id": "FCT-001", "nom": "copie"}]))
    assert r.bloquant and "DOUBLON_ID" in codes(r)

def test_mauvais_prefixe():
    r = controler(etat(fonctions=[{"id": "REQ-009", "nom": "x"}] + VALIDE["fonctions"]))
    assert "MAUVAIS_PREFIXE" in codes(r)

def test_exigence_orpheline():
    r = controler(etat(liens=[]))
    assert not r.bloquant and r.correction_demandee and "EXIGENCE_ORPHELINE" in codes(r)

def test_lien_vers_fonction_inventee():
    r = controler(etat(liens=[{"exigence": "REQ-001", "fonction": "FCT-999"}]))
    assert "REF_INCONNUE" in codes(r) and r.bloquant   # impossible à écrire dans Capella

def test_uuid_absent_du_modele():
    f = [{"id": "FCT-001", "nom": "a", "uuid_capella": "abc"}, VALIDE["fonctions"][1]]
    r = controler(etat(fonctions=f), uuids_modele={"autre"})
    assert "UUID_INCONNU" in codes(r)

def test_message_agent_lisible():
    txt = controler(etat(liens=[])).pour_agent()
    assert "REQ-001" in txt and "EXIGENCE_ORPHELINE" in txt


def test_chaine_valide_et_ref_inconnue():
    ch = [{"id": "CHN-001", "nom": "Naviguer", "fonctions": ["FCT-001", "FCT-002"], "capacite": "CAP-001"}]
    assert controler(etat(chaines=ch)).ok
    ch[0]["fonctions"].append("FCT-404")
    assert "REF_INCONNUE" in codes(controler(etat(chaines=ch)))


def test_parent_inconnu():
    f = [{"id": "FCT-001", "nom": "a", "parent": "FCT-999"}, VALIDE["fonctions"][1]]
    assert "REF_INCONNUE" in codes(controler(etat(fonctions=f)))


def test_exigence_fournie_absente():
    """Critère 2 : une exigence fournie en entrée (REQ-001...) que l'agent omet est signalée, à corriger."""
    r = controler(etat(), fournies=3)
    manquantes = {a.element for a in r.anomalies if a.code == "EXIGENCE_FOURNIE_ABSENTE"}
    presentes = {e["id"] for e in VALIDE["exigences"]}
    assert manquantes == {f"REQ-{i:03d}" for i in range(1, 4)} - presentes
    assert all(a.niveau == "tracabilite" for a in r.anomalies if a.code == "EXIGENCE_FOURNIE_ABSENTE")
