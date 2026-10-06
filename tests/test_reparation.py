import json
import pytest
from orchestration.faux_llm import FauxLLM
from orchestration.graphe import construire_graphe
from sf3.reparation import charger_json, deduire_echanges_de_chaine, normaliser_id, reparer

CAS = {"scenario": "S2", "besoin": "drone", "exigences_fournies": ["Le système doit voler."]}
CONFIG = {"configurable": {"thread_id": "t"}}

# erreurs typiques d'un LLM gratuit, toutes sans ambiguïté
SA_MALADROIT = """Voici l'analyse demandée :
{"capacites": [{"id": "cap-1", "name": "Voler", "fonctions": ["Décoller", "FCT_2",]}],
 "fonctions": [{"id": "FCT-1", "name": "Décoller", "allouee_a": "System", "parent": ""},
               {"id": "FCT_2", "nom": "Atterrir", "allouee_a": "le système"}],
 "echanges": [{"id": "EXC1", "nom": "Ordre", "source_fct": "FCT-1", "cible_fct": "Atterrir"}],
 "chaines": [{"id": "CHN-1", "nom": "Vol", "fonctions": ["FCT-1", "FCT_2"], "capacite": "cap-1"}]}
J'espère que cela convient."""
EXIG_MALADROIT = """{"exigences": [{"id": "REQ-1", "name": "Vol", "text": "Le système doit voler.",
                   "fonctions": ["FCT-01", "FCT-2"]}]}"""


@pytest.mark.parametrize("brut, attendu", [
    ("FCT-1", "FCT-001"), ("fct_01", "FCT-001"), ("FCT001", "FCT-001"), ("FCT 12", "FCT-012"),
    ("FCT-1234", "FCT-1234"), ("REQ-1", None), ("F-1", None), (None, None),
])
def test_normaliser_id(brut, attendu):
    assert normaliser_id(brut, "FCT") == attendu


def test_charger_json_tolerant():
    d, notes = charger_json('Réponse : {"a": [1, 2,],} fin')
    assert d == {"a": [1, 2]} and len(notes) == 2


def test_json_tronque_non_repare():
    with pytest.raises(json.JSONDecodeError):
        charger_json('{"fonctions": [{"id": "FCT-001", "nom": "Déc')


def test_collision_non_reparee():
    d = {"fonctions": [{"id": "FCT-1", "nom": "a"}, {"id": "FCT-001", "nom": "b"}]}
    reparer(d)
    assert [f["id"] for f in d["fonctions"]] == ["FCT-1", "FCT-001"]   # DOUBLON laissé aux contrôles


def test_reference_par_nom_ambigue_non_reparee():
    d = {"fonctions": [{"id": "FCT-001", "nom": "Voler"}, {"id": "FCT-002", "nom": "Voler"}],
         "capacites": [{"id": "CAP-001", "nom": "c", "fonctions": ["Voler"]}]}
    reparer(d)
    assert d["capacites"][0]["fonctions"] == ["Voler"]


def test_llm_maladroit_passe_sans_correction(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_MALADROIT], "EXIGENCES": [EXIG_MALADROIT]})
    g = construire_graphe(llm, tmp_path)
    res = g.invoke({"cas": CAS}, CONFIG)
    pause = res["__interrupt__"][0].value
    assert pause["anomalies"] == [] and len(llm.appels) == 2
    etat = pause["etat"]
    assert [f["id"] for f in etat["fonctions"]] == ["FCT-001", "FCT-002"]
    assert etat["capacites"][0] == {**etat["capacites"][0], "id": "CAP-001", "fonctions": ["FCT-001", "FCT-002"]}
    assert etat["echanges"][0]["cible_fct"] == "FCT-002"
    assert {f["allouee_a"] for f in etat["fonctions"]} == {"Systeme"}
    assert etat["liens"] == [{"exigence": "REQ-001", "fonction": "FCT-001"},
                             {"exigence": "REQ-001", "fonction": "FCT-002"}]
    assert any(l.startswith("SF3 : réparé automatiquement") for l in res["journal"])


def test_json_tronque_relance_agent(tmp_path):
    bon = SA_MALADROIT
    llm = FauxLLM(reponses={"SA": ['{"fonctions": [{"id": "FCT-001", "nom": "Déc', bon],
                            "EXIGENCES": [EXIG_MALADROIT]})
    g = construire_graphe(llm, tmp_path)
    res = g.invoke({"cas": CAS}, CONFIG)
    assert res["__interrupt__"][0].value["anomalies"] == []
    # SA illisible : l'agent Exigences n'est pas appelé pour rien, l'agent SA est relancé directement
    assert [a["agent"] for a in llm.appels] == ["SA", "SA", "EXIGENCES"]


def test_contraintes_reparees():
    d = {"fonctions": [{"id": "FCT-001", "nom": "Décoller", "allouee_a": "Systeme"}],
         "capacites": [{"id": "CAP-001", "nom": "Voler", "fonctions": ["FCT-001"]}],
         "contraintes": [{"id": "CTR-1", "nom": "Masse", "texte": "Masse < 2 kg.", "origine": "REQ-3",
                          "elements": "System"},
                         {"id": "ctr_2", "nom": "Délai", "texte": "Décollage < 5 s.", "origine": "",
                          "elements": ["Décoller", "cap-1"]}]}
    notes = reparer(d)
    assert notes
    c1, c2 = d["contraintes"]
    assert c1 == {**c1, "id": "CTR-001", "origine": "REQ-003", "elements": ["Systeme"]}
    assert c2 == {**c2, "id": "CTR-002", "origine": None, "elements": ["FCT-001", "CAP-001"]}


def test_echanges_de_chaine_deduits():
    """L'agent SA ne liste pas les échanges d'une chaîne : ce sont ceux qui relient deux de ses fonctions."""
    d = {"echanges": [{"id": "EXC-001", "source_fct": "FCT-001", "cible_fct": "FCT-002"},
                      {"id": "EXC-002", "source_fct": "FCT-002", "cible_fct": "FCT-003"},
                      {"id": "EXC-003", "source_fct": "FCT-002", "cible_fct": "FCT-003"},
                      {"id": "EXC-004", "source_fct": "FCT-003", "cible_fct": "FCT-004"}],
         "chaines": [{"id": "CHN-001", "fonctions": ["FCT-002", "FCT-003", "FCT-001"]},
                     {"id": "CHN-002", "fonctions": ["FCT-001", "FCT-003"]},    # aucun échange entre elles
                     {"id": "CHN-003", "fonctions": ["FCT-001", "FCT-002"], "echanges": ["EXC-1"]}]}
    notes = reparer(d)
    deduire_echanges_de_chaine(d)
    ch = {c["id"]: c for c in d["chaines"]}
    assert ch["CHN-001"]["echanges"] == ["EXC-002", "EXC-003", "EXC-001"]   # ordre de leur source dans la chaîne
    assert "echanges" not in ch["CHN-002"]                                   # CHAINE_SANS_ECHANGE
    assert ch["CHN-003"]["echanges"] == ["EXC-001"]   # fournis par l'agent : seulement remis au format
    assert not any("chaîne" in n for n in notes)       # déduction attendue, pas une réparation


def test_fonctions_des_echanges_de_chaine_ajoutees():
    """Benchmark codestral du 06/10 : tous les échecs venaient d'une chaîne citant un échange dont une fonction
    manquait à la chaîne (CHAINE_ECHANGE_HORS)."""
    d = {"fonctions": [{"id": f"FCT-00{i}"} for i in range(1, 5)],
         "echanges": [{"id": "EXC-001", "source_fct": "FCT-001", "cible_fct": "FCT-002"},
                      {"id": "EXC-002", "source_fct": "FCT-002", "cible_fct": "FCT-003"},
                      {"id": "EXC-003", "source_fct": "FCT-004", "cible_fct": "FCT-001"}],
         "chaines": [{"id": "CHN-001", "fonctions": ["FCT-001", "FCT-003"],
                      "echanges": ["EXC-001", "EXC-002", "EXC-003", "EXC-404"]}]}
    notes = reparer(d)
    assert d["chaines"][0]["fonctions"] == ["FCT-004", "FCT-001", "FCT-002", "FCT-003"]
    assert any("2 fonction(s) reliée(s)" in n for n in notes)
