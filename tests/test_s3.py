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
    llm, _ = lancer_s3(tmp_path)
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


EXIGENCES_IMPORTEES = {
    "exigences": [{"id": "REQ-001", "nom": "Position", "texte": "Le système doit déterminer sa position.",
                   "source": "import", "uuid_capella": "u-req-1"}],
    "liens": [{"exigence": "REQ-001", "fonction": IMPORTE.fonctions[0].id}],
    "contraintes": [{"id": "CTR-001", "nom": "Masse", "texte": "Masse < 2 kg.", "elements": ["Systeme"],
                     "source": "import", "uuid_capella": "u-ctr-1"}]}


def importe_avec_exigences() -> EtatSRD:
    return EtatSRD.model_validate(IMPORTE.model_dump(mode="json") | EXIGENCES_IMPORTEES)


def test_conservation_exigences_liens_et_contraintes():
    """Un identifiant importé réutilisé pour une autre exigence garderait l'uuid de l'exigence existante : SF3 le
    signale, comme un lien ou une contrainte importés perdus."""
    importe = importe_avec_exigences()
    assert controler_conservation(importe, importe) == []
    propose = importe.model_copy(update={
        "exigences": [importe.exigences[0].model_copy(update={"texte": "Le système doit décoller."})],
        "liens": [], "contraintes": []})
    assert {(a.code, a.element) for a in controler_conservation(propose, importe)} == {
        ("ELEMENT_IMPORTE_MODIFIE", "REQ-001"), ("LIEN_IMPORTE_SUPPRIME", "REQ-001"),
        ("ELEMENT_IMPORTE_SUPPRIME", "CTR-001")}
    espaces = importe.model_copy(update={
        "exigences": [importe.exigences[0].model_copy(update={"texte": " Le système  doit déterminer sa position. "})]})
    assert controler_conservation(espaces, importe) == []   # espaces seuls : pas une modification


def test_s3_exigences_importees_donnees_a_l_agent_exigences(tmp_path):
    entree = tmp_path / "entree.json"
    entree.write_text(importe_avec_exigences().model_dump_json(), encoding="utf-8")
    llm = depuis_fichier(REPONSES / "ife_s3.json")
    g = construire_graphe(llm, tmp_path / "sortie")
    g.invoke({"cas": CAS | {"modele_entree": str(entree)}}, CONFIG)
    exig = [a["messages"][1].content for a in llm.appels if a["agent"] == "EXIGENCES"]
    assert exig and all("Le système doit déterminer sa position." in p and "CTR-001" in p for p in exig)


def test_s3_modele_xml_casse(tmp_path):
    """Un .aird au XML cassé lève une SyntaxError de lxml (ni OSError ni ValueError) : échec lisible en SF1."""
    pytest.importorskip("capellambse")
    import shutil
    dossier = tmp_path / "casse"
    shutil.copytree("cas/modeles/vide", dossier)
    (dossier / "empty.capella").write_text("<pas du xml", encoding="utf-8")
    llm = depuis_fichier(REPONSES / "ife_s3.json")
    res = construire_graphe(llm, tmp_path / "sortie").invoke(
        {"cas": {"scenario": "S3", "besoin": "x", "modele_entree": str(dossier / "empty.aird")}}, CONFIG)
    assert res["statut"] == "echec" and llm.appels == []
    assert any("illisible" in l for l in res["journal"])


def test_trouer_nettoie_les_contraintes():
    from cas.trouer import trouer
    ref = IMPORTE.model_copy(update={"contraintes": []})
    feuille = next(f.id for f in ref.fonctions if f.allouee_a == "Systeme"
                   and not any(g.parent == f.id for g in ref.fonctions))
    ref = EtatSRD.model_validate(ref.model_dump() | {"contraintes": [
        {"id": "CTR-001", "nom": "c", "texte": "t", "elements": ["Systeme", feuille]}]})
    troue = trouer(ref, 1.0, 1)
    assert troue.contraintes[0].elements == ["Systeme"]


def test_s3_prompts_sans_uuid(tmp_path):
    """Les uuid Capella (réinjectés par le code) ne sont pas envoyés au LLM : près de la moitié des tokens en S3."""
    llm, _ = lancer_s3(tmp_path)
    assert IMPORTE.fonctions[0].uuid_capella
    assert all("uuid_capella" not in a["messages"][1].content for a in llm.appels)


def test_cas_pret_lance_hors_de_la_racine(tmp_path, monkeypatch):
    """Le modèle d'entrée d'un cas prêt (chemin relatif au dépôt) se trouve même si la commande est lancée
    ailleurs (audit du 08/11 : « fichier introuvable » hors de la racine)."""
    from orchestration.noeuds import importer_modele
    monkeypatch.chdir(tmp_path)
    assert importer_modele("cas/entrees/ife_s3_troue.json").fonctions
