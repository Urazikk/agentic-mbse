"""Scénarios du faux LLM, écriture Capella conditionnée à l'accord, fournisseur par défaut."""
import json
import pathlib
import pytest
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, depuis_fichier
from orchestration.graphe import construire_graphe
from orchestration.run import lire_decisions
from sf3.reparation import compter

CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))
SCENARIOS = REPONSES / "scenarios"
VIDE = pathlib.Path("cas/modeles/vide/empty.aird")


def lancer(nom, tmp_path, **kw):
    g = construire_graphe(depuis_fichier(SCENARIOS / nom), tmp_path / "sortie", **kw)
    config = {"configurable": {"thread_id": "t"}}
    return g, config, g.invoke({"cas": CAS, "max_corrections": 5}, config)


@pytest.mark.parametrize("nom, appels, corrections, repare", [
    ("s2_valide.json", 2, 0, False),
    ("s2_forme.json", 2, 0, True),
    ("s2_exigence_orpheline.json", 3, 1, False),
])
def test_scenario(nom, appels, corrections, repare, tmp_path):
    _, _, res = lancer(nom, tmp_path)
    assert res["__interrupt__"][0].value["anomalies"] == []
    assert len(res["consommation"]) == appels and res["corrections"] == corrections
    assert (res["reparations"] > 0) == repare


def test_refus_puis_correction(tmp_path):
    g, config, res = lancer("s2_refus_puis_correction.json", tmp_path)
    assert len(res["__interrupt__"][0].value["etat"]["fonctions"]) == 9
    res = g.invoke(Command(resume={"verdict": "refus", "commentaire": "ajouter l'enregistrement"}), config)
    assert len(res["__interrupt__"][0].value["etat"]["fonctions"]) == 10
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte" and res["corrections"] == 1


def _rien_ecrit(dossier: pathlib.Path) -> bool:
    return not dossier.exists() or not any(dossier.iterdir())


def test_aucune_ecriture_capella_avant_accord_malgre_corrections_et_refus(tmp_path):
    pytest.importorskip("capellambse")
    sortie = tmp_path / "sortie"
    g, config, res = lancer("s2_exigence_orpheline.json", tmp_path, modele=VIDE)
    assert res["corrections"] == 1 and "__interrupt__" in res and _rien_ecrit(sortie)
    for i in range(2):   # deux refus : les agents repassent, toujours rien d'écrit
        res = g.invoke(Command(resume={"verdict": "refus", "commentaire": f"refus {i}"}), config)
        assert "__interrupt__" in res and _rien_ecrit(sortie)
    assert res["corrections"] == 3
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte"
    assert any(sortie.glob("*/*.capella")) and (sortie / "etat_approuve.json").is_file()


def test_refus_jusqu_a_epuisement_n_ecrit_jamais(tmp_path):
    g = construire_graphe(depuis_fichier(SCENARIOS / "s2_valide.json"), tmp_path / "sortie", modele=VIDE)
    config = {"configurable": {"thread_id": "t"}}
    res = g.invoke({"cas": CAS, "max_corrections": 1}, config)
    while "__interrupt__" in res:
        res = g.invoke(Command(resume={"verdict": "refus", "commentaire": "non"}), config)
    assert res["statut"] == "refuse" and _rien_ecrit(tmp_path / "sortie")


def test_lire_decisions():
    assert lire_decisions("refus:ajouter X, accord") == [
        {"verdict": "refus", "commentaire": "ajouter X"}, {"verdict": "accord", "commentaire": ""}]
    assert lire_decisions(None) == []
    with pytest.raises(SystemExit):
        lire_decisions("peut-être")
    # une virgule dans un commentaire ne coupe pas la décision
    assert lire_decisions("refus:ajouter X, puis Y,accord") == [
        {"verdict": "refus", "commentaire": "ajouter X, puis Y"}, {"verdict": "accord", "commentaire": ""}]


def test_import_direct_jamais_avec_un_accord_donne_a_l_avance(tmp_path, monkeypatch):
    """--en-place écrit dans le projet de l'ingénieur : --auto accord ou une décision « accord » scriptée sont
    refusés avant tout appel au LLM ; la proposition est écrite dans proposition.md à la pause."""
    import sys
    from orchestration import run
    base = ["run", "--cas", "cas/definitions/drone_s2_provisoire.json", "--llm", "faux", "--sortie", str(tmp_path),
            "--modele", str(VIDE), "--en-place"]
    for options in (["--auto", "accord"], ["--decisions", "refus:x,accord"]):
        monkeypatch.setattr(sys, "argv", base + options)
        with pytest.raises(SystemExit, match="jamais à l'avance"):
            run.main()
    monkeypatch.setattr(sys, "argv", [*base, "--differer"])
    with pytest.raises(SystemExit) as fin:
        run.main()
    assert fin.value.code == 0
    proposition = next(tmp_path.glob("*/proposition.md")).read_text(encoding="utf-8")
    assert "rien n'est encore écrit" in proposition and "REQ-001" in proposition


def test_compter_reparations():
    assert compter(["sortie_sa : texte autour du JSON retiré", "19 champ(s) renommé(s)",
                    "sortie_sa : 2 virgule(s)"]) == 22


def test_fournisseur_par_defaut_gemini_lite(monkeypatch):
    """29/11 : Mistral n'a plus d'offre gratuite ; gemini-lite, mesuré au niveau de codestral, devient le défaut.
    codestral reste disponible (clé Mistral facturée)."""
    from benchmark.fournisseurs import FOURNISSEURS, PAR_DEFAUT
    from orchestration.llm import creer_llm
    assert PAR_DEFAUT == "gemini-lite" and FOURNISSEURS[PAR_DEFAUT]["modele"] == "gemini-3.5-flash-lite"
    assert FOURNISSEURS[PAR_DEFAUT]["url"].startswith("https://generativelanguage.googleapis.com/")
    monkeypatch.setenv("GEMINI_API_KEY", "cle-test")
    assert creer_llm().bound.model_name == "gemini-3.5-flash-lite"
    assert FOURNISSEURS["codestral"]["modele"] == "codestral-latest"
