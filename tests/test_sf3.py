import json
from sf3.controles import charger, controler

VALIDE = {
    "scenario": "S2",
    "capacites": [{"id": "CAP-001", "nom": "Naviguer", "fonctions": ["FCT-001", "FCT-002"]}],
    "fonctions": [{"id": "FCT-001", "nom": "Acquérir position"}, {"id": "FCT-002", "nom": "Calculer trajectoire"}],
    "echanges": [{"id": "EXC-001", "nom": "Position", "source_fct": "FCT-001", "cible_fct": "FCT-002"}],
    "chaines": [{"id": "CHN-001", "nom": "Naviguer", "fonctions": ["FCT-001", "FCT-002"], "echanges": ["EXC-001"],
                 "capacite": "CAP-001"}],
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
    ch = [{"id": "CHN-001", "nom": "Naviguer", "fonctions": ["FCT-001", "FCT-002"], "echanges": ["EXC-001"],
           "capacite": "CAP-001"}]
    assert controler(etat(chaines=ch)).ok
    ch[0]["fonctions"].append("FCT-404")
    assert "REF_INCONNUE" in codes(controler(etat(chaines=ch)))


def test_chaine_sans_echange_signalee():
    ch = [{"id": "CHN-001", "nom": "Naviguer", "fonctions": ["FCT-001", "FCT-002"], "capacite": "CAP-001"}]
    r = controler(etat(chaines=ch))
    assert not r.bloquant and r.correction_demandee and "CHAINE_SANS_ECHANGE" in codes(r)


def test_chaine_echange_inconnu_ou_hors_chaine_bloque():
    r = controler(etat(chaines=[dict(VALIDE["chaines"][0], echanges=["EXC-404"])]))
    assert r.bloquant and "REF_INCONNUE" in codes(r)
    fct = VALIDE["fonctions"] + [{"id": "FCT-003", "nom": "Afficher trajectoire"}]
    exc = VALIDE["echanges"] + [{"id": "EXC-002", "nom": "Trajectoire", "source_fct": "FCT-002",
                                 "cible_fct": "FCT-003"}]
    r = controler(etat(fonctions=fct, echanges=exc,
                       chaines=[dict(VALIDE["chaines"][0], echanges=["EXC-001", "EXC-002"])]))
    assert r.bloquant and "CHAINE_ECHANGE_HORS" in codes(r)   # FCT-003 hors de la chaîne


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


def test_fiche_de_relecture_des_liens():
    """Niveau 3 : la fiche met côte à côte liens proposés et liens de référence, par exigence notée."""
    import pathlib
    from sf3.etat import EtatSRD
    from sf3.relecture import fiche
    ref = EtatSRD.model_validate_json(pathlib.Path("cas/references/aida_s2_liens.json").read_text(encoding="utf-8"))
    assert "17 exigence(s) sur 17 jugée(s) justes" in fiche(ref, ref)
    faux = ref.model_copy(deep=True)
    faux.liens = [l.model_copy(update={"fonction": "FCT-001"}) for l in faux.liens]
    texte = fiche(faux, ref)
    assert "| juste |" in texte and "| faux |" in texte and "Avis" in texte


def test_relecture_sans_liens_de_reference(capsys, monkeypatch):
    import sys
    import pytest
    from sf3 import relecture
    monkeypatch.setattr(sys, "argv", ["relecture", "--cas", "cas/definitions/ife_s3.json",
                                      "--etat", "cas/references/ife_sa.json"])
    with pytest.raises(SystemExit):
        relecture.main()


def test_fonction_echange_refusee():
    """ARCADIA : « Échanger le rapport de mission » est une interface, à remplacer par un échange fonctionnel ;
    une fonction d'acteur ou « Transmettre la vidéo » (vraie fonction du Système) ne sont pas visées."""
    fonctions = VALIDE["fonctions"] + [{"id": "FCT-003", "nom": "Échanger le rapport de mission"},
                                       {"id": "FCT-004", "nom": "Echanger les commandes"},
                                       {"id": "FCT-005", "nom": "Transmettre la vidéo"},
                                       {"id": "FCT-006", "nom": "Échanger avec AIDA", "allouee_a": "Télépilote"}]
    r = controler(etat(fonctions=fonctions))
    visees = {a.element for a in r.anomalies if a.code == "FONCTION_ECHANGE"}
    assert visees == {"FCT-003", "FCT-004"}
    assert not r.bloquant   # correction demandée, pas de blocage


def test_s1_sur_un_seul_niveau_signale():
    """Recette Windows du 24/11 : en S1, la SA n'avait qu'un niveau (la consigne ne demandait des sous-fonctions que
    pour le détail d'une exigence, et il n'y en a pas en S1). Correction demandée à l'agent SA, sans blocage ; S2
    n'est pas concerné (mesures du benchmark inchangées)."""
    s1 = {k: v for k, v in VALIDE.items() if k not in ("exigences", "liens")} | {"scenario": "S1"}
    r = controler(etat(**s1))
    anos = [a for a in r.anomalies if a.code == "DECOMPOSITION_ABSENTE"]
    assert len(anos) == 1 and "2 à 5 sous-fonctions" in anos[0].message and not r.bloquant
    deux_niveaux = s1["fonctions"] + [{"id": "FCT-003", "nom": "Lire le GNSS", "parent": "FCT-001"}]
    assert "DECOMPOSITION_ABSENTE" not in codes(controler(etat(**(s1 | {"fonctions": deux_niveaux}))))
    assert "DECOMPOSITION_ABSENTE" not in codes(controler(etat()))   # S2 sur un niveau : rien


# Cadrage tuteur du 28/09 : exigences non fonctionnelles = contraintes ; capacités décrites par des chaînes
CONTRAINTE = {"id": "CTR-001", "nom": "Fiabilité", "texte": "Taux de panne < 1e-5 /h.", "origine": "REQ-002",
              "elements": ["Systeme", "CAP-001"]}


def test_contrainte_valide_et_origine_couvre_exigence_fournie():
    r = controler(etat(contraintes=[CONTRAINTE]), fournies=2)
    assert r.ok, r.pour_agent()


def test_contrainte_non_allouee_ou_cible_inconnue():
    assert "CONTRAINTE_NON_ALLOUEE" in codes(controler(etat(contraintes=[{**CONTRAINTE, "elements": []}])))
    r = controler(etat(contraintes=[{**CONTRAINTE, "elements": ["CHN-009"]}]))
    assert r.bloquant and "REF_INCONNUE" in codes(r)


def test_capacite_sans_chaine():
    assert "CAPACITE_SANS_CHAINE" in codes(controler(etat(chaines=[])))


def test_fonction_seulement_contrainte_non_orpheline():
    d = etat(fonctions=VALIDE["fonctions"] + [{"id": "FCT-003", "nom": "Surveiller batterie"}],
             contraintes=[{**CONTRAINTE, "elements": ["FCT-003"]}])
    assert "FONCTION_ORPHELINE" not in codes(controler(d))


def test_decomposition_cyclique_bloque():
    """Parent en boucle (ou fonction mère d'elle-même) : l'export ne pourrait pas créer les fonctions."""
    f = [{"id": "FCT-001", "nom": "a", "parent": "FCT-002"}, {"id": "FCT-002", "nom": "b", "parent": "FCT-001"},
         {"id": "FCT-003", "nom": "c", "parent": "FCT-003"}]
    r = controler(etat(fonctions=f))
    cycliques = {a.element for a in r.anomalies if a.code == "DECOMPOSITION_CYCLIQUE"}
    assert r.bloquant and cycliques == {"FCT-001", "FCT-002", "FCT-003"}
    assert "DECOMPOSITION_CYCLIQUE" not in codes(controler(etat()))


def test_boucle_dit_quoi_changer():
    """29/11 : « source et cible identiques » restait sans correction sur 4 tours (gemini-lite, AIDA S2), puis Capella
    refusait l'export (DCOM_23). Le message nomme la fonction, la règle et le champ à changer."""
    exc = VALIDE["echanges"] + [{"id": "EXC-002", "nom": "Rapport", "source_fct": "FCT-002", "cible_fct": "FCT-002"}]
    r = controler(etat(echanges=exc))
    boucle = next(a for a in r.anomalies if a.code == "BOUCLE")
    assert boucle.element == "EXC-002" and boucle.niveau == "tracabilite"
    assert "FCT-002 « Calculer trajectoire »" in boucle.message and "DCOM_23" in boucle.message
    assert "source_fct ou cible_fct" in boucle.message
