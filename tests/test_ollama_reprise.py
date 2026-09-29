"""Modèles locaux (taille de contexte, alerte de troncature) et reprise d'une validation interrompue."""
import json
import pathlib
import sys
import pytest
from langchain_core.messages import HumanMessage
from orchestration import run
from orchestration.faux_llm import FauxLLM
from orchestration.llm import creer_llm
from orchestration.noeuds import appeler

DRONE = "cas/definitions/drone_s2_provisoire.json"


def test_ollama_contexte_fixe(monkeypatch):
    llm = creer_llm("ollama-qwen")
    modele = llm.bound
    assert modele.num_ctx == 16384 and modele.format == "json"
    assert modele.base_url == "http://localhost:11434"   # API native, sans /v1
    assert llm.config["metadata"]["contexte"] == 16384


def test_alerte_si_prompt_trop_long_pour_le_contexte():
    llm = FauxLLM(reponses={"SA": ['{"fonctions": []}']}).with_config(metadata={"contexte": 4096})
    _, conso = appeler(llm, [HumanMessage("x" * 4 * 2000)], "SA")   # ~2000 tokens + 4000 de marge
    assert "risque de troncature" in conso["alerte"]
    _, conso = appeler(llm, [HumanMessage("court")], "SA")
    assert "alerte" not in conso


def test_alerte_journalisee_dans_le_graphe(tmp_path):
    from orchestration.faux_llm import REPONSES, depuis_fichier
    from orchestration.graphe import construire_graphe
    llm = depuis_fichier(REPONSES / "scenarios" / "s2_valide.json").with_config(metadata={"contexte": 2048})
    cas = json.loads(pathlib.Path(DRONE).read_text(encoding="utf-8"))
    res = construire_graphe(llm, tmp_path).invoke({"cas": cas}, {"configurable": {"thread_id": "t"}})
    assert any(l.startswith("SF7 : alerte") for l in res["journal"])


def lancer(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["run", *args])
    with pytest.raises(SystemExit) as fin:
        run.main()
    return fin.value.code, capsys.readouterr().out


def test_differer_puis_reprendre_sans_rappeler_les_agents(tmp_path, monkeypatch, capsys):
    code, out = lancer(monkeypatch, capsys, "--cas", DRONE, "--llm", "faux", "--differer", "--sortie", str(tmp_path))
    assert code == 0 and "Validation reportée" in out
    run_id = next((tmp_path / "reprise").glob("*.json")).stem
    assert not (tmp_path / run_id / "etat_approuve.json").exists()

    code, out = lancer(monkeypatch, capsys, "--reprendre", run_id, "--auto", "accord", "--sortie", str(tmp_path))
    assert code == 0 and "Statut : exporte" in out
    assert out.count("SF2 : agent SA") == 1   # journal repris tel quel : aucun nouvel appel à l'agent SA
    assert (tmp_path / run_id / "etat_approuve.json").is_file()

    code, out = lancer(monkeypatch, capsys, "--reprendre", run_id, "--sortie", str(tmp_path))
    assert "Rien à reprendre" in str(code)


def test_refus_puis_report_puis_accord(tmp_path, monkeypatch, capsys):
    code, _ = lancer(monkeypatch, capsys, "--cas", DRONE, "--llm", "faux", "--decisions", "refus:revoir",
                     "--differer", "--sortie", str(tmp_path))
    run_id = next((tmp_path / "reprise").glob("*.json")).stem
    code, out = lancer(monkeypatch, capsys, "--reprendre", run_id, "--auto", "accord", "--sortie", str(tmp_path))
    assert code == 0 and "SF4 : refus revoir" in out and "SF4 : accord" in out


def test_reprendre_run_inconnu(tmp_path, monkeypatch, capsys):
    code, _ = lancer(monkeypatch, capsys, "--reprendre", "inconnu", "--sortie", str(tmp_path))
    assert "aucun run" in str(code)
