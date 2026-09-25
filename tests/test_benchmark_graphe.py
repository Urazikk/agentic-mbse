import pathlib
import sys
from benchmark import graphe

DRONE = pathlib.Path("cas/definitions/drone_s2_provisoire.json")


class LLMEnPanne:
    def invoke(self, messages):
        raise RuntimeError("429 Too Many Requests")


def test_executer_faux_jusqu_a_la_pause():
    l = graphe.executer(DRONE, "faux")
    assert l["statut"] == "a_valider" and l["appels"] == 3 and l["corrections"] == 1
    assert l["anomalies_nouvelles"] == 0 and l["exigences_liees"] == 1.0 and l["tokens_estimes"]


def test_executer_avec_reference():
    l = graphe.executer(pathlib.Path("cas/definitions/ife_s3.json"), "faux")
    assert l["f1_fonctions"] == 1.0 and l["anomalies_preexistantes"] > 0


def test_erreur_fournisseur_gardee():
    l = graphe.executer(DRONE, "panne", llm=LLMEnPanne())
    assert l["statut"] == "erreur" and "429" in l["erreur"]


def test_resume_et_fichiers(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["graphe", "--cas", str(DRONE), "--fournisseurs", "faux",
                                      "--runs", "2", "--sortie", str(tmp_path)])
    graphe.main()
    assert "| drone_s2_provisoire | faux | 2/2 | 3 |" in capsys.readouterr().out
    assert len(list(tmp_path.glob("*_graphe.csv"))) == 1 and len(list(tmp_path.glob("*_graphe.md"))) == 1


def test_fusion_des_csv(tmp_path, monkeypatch, capsys):
    """CI : un job par modèle, puis un tableau unique à partir de leurs CSV."""
    for nom in ("a", "b"):
        monkeypatch.setattr(sys, "argv", ["graphe", "--cas", str(DRONE), "--fournisseurs", "faux",
                                          "--pause", "0", "--sortie", str(tmp_path / nom)])
        graphe.main()
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["graphe", "--fusionner", str(tmp_path)])
    graphe.main()
    assert "| drone_s2_provisoire | faux | 2/2 | 3 |" in capsys.readouterr().out
