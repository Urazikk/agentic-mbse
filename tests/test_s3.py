import json
import pathlib
import sys
import pytest
from orchestration import run
from orchestration.faux_llm import REPONSES, depuis_fichier
from orchestration.graphe import construire_graphe
from sf3.controles import controler_conservation
from sf3.etat import EtatSRD

CAS = json.loads(pathlib.Path("cas/definitions/ife_s3.json").read_text(encoding="utf-8"))
IMPORTE = EtatSRD.model_validate_json(pathlib.Path(CAS["modele_entree"]).read_text(encoding="utf-8"))
CONFIG = {"configurable": {"thread_id": "t"}}


def lancer_s3(tmp_path):
    llm = depuis_fichier(REPONSES / "ife_s3.json")   # 1re réponse SA : FCT-003 importée supprimée
    g = construire_graphe(llm, tmp_path / "sortie")
    return llm, g.invoke({"cas": CAS}, CONFIG)


def test_conservation():
    etat = IMPORTE.model_copy(update={"fonctions": [f for f in IMPORTE.fonctions if f.id != "FCT-003"]})
    anos = controler_conservation(etat, IMPORTE)
    assert [(a.code, a.element) for a in anos] == [("ELEMENT_IMPORTE_SUPPRIME", "FCT-003")]


def test_s3_prompt_contient_le_modele_existant(tmp_path):
    llm, _ = lancer_s3(tmp_path)
    premier = llm.appels[0]["messages"][1].content
    assert "Scénario S3" in premier and "COMPLÉTER" in premier and IMPORTE.fonctions[0].nom in premier


def test_s3_suppression_relance_agent_sa(tmp_path):
    llm, res = lancer_s3(tmp_path)
    sa = [a["messages"][1].content for a in llm.appels if a["agent"] == "SA"]
    assert len(sa) == 2 and "ELEMENT_IMPORTE_SUPPRIME" in sa[1]


def test_s3_defauts_preexistants_sans_boucle(tmp_path):
    _, res = lancer_s3(tmp_path)
    anomalies = res["__interrupt__"][0].value["anomalies"]
    assert anomalies and all(a["preexistante"] for a in anomalies)
    assert res["corrections"] == 1


def test_s3_uuid_reinjectes(tmp_path):
    _, res = lancer_s3(tmp_path)   # le faux LLM ne renvoie aucun uuid_capella
    fct = {f["id"]: f for f in res["__interrupt__"][0].value["etat"]["fonctions"]}
    assert fct["FCT-001"]["uuid_capella"] == IMPORTE.fonctions[0].uuid_capella
    assert fct["FCT-101"]["uuid_capella"] is None and fct["FCT-101"]["source"] == "agent"


def test_s3_sans_modele_entree(tmp_path):
    llm = depuis_fichier(REPONSES / "ife_s3.json")
    g = construire_graphe(llm, tmp_path)
    res = g.invoke({"cas": {"scenario": "S3", "besoin": "x"}}, CONFIG)
    assert res["statut"] == "echec" and llm.appels == []


def test_cli_s3_evaluation(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run", "--cas", "cas/definitions/ife_s3.json", "--llm", "faux",
                                      "--auto", "accord", "--sortie", str(tmp_path)])
    with pytest.raises(SystemExit) as fin:
        run.main()
    assert fin.value.code == 0
    scores = json.loads(next(tmp_path.glob("*/evaluation.json")).read_text(encoding="utf-8"))
    assert scores["fonctions"]["f1"] == 1.0


def test_s3_export_vers_mauvais_modele(tmp_path):
    pytest.importorskip("capellambse")
    from langgraph.types import Command
    g = construire_graphe(depuis_fichier(REPONSES / "ife_s3.json"), tmp_path / "sortie",
                          modele="cas/modeles/vide/empty.aird")
    g.invoke({"cas": CAS}, CONFIG)
    res = g.invoke(Command(resume={"verdict": "accord"}), CONFIG)
    assert res["statut"] == "export_incomplet"
    assert any("absent du modèle cible" in l for l in res["journal"])
    assert (tmp_path / "sortie" / "etat_approuve.json").is_file()
