import csv
import json
import pathlib
import sys
from benchmark import graphe
from orchestration.faux_llm import REPONSES, FauxLLM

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


def test_codes_anomalies_en_echec():
    """Boucle de correction épuisée : la ligne dit pourquoi (codes restants), le tableau aussi.
    Scénario « exigence orpheline » dont un lien vise en plus une fonction inexistante (anomalie bloquante)."""
    d = json.loads((REPONSES / "scenarios" / "s2_exigence_orpheline.json").read_text(encoding="utf-8"))
    d["EXIGENCES"][0]["liens"][0]["fonction"] = "FCT-999"
    llm = FauxLLM(reponses={k: [json.dumps(r, ensure_ascii=False) for r in v] for k, v in d.items()})
    l = graphe.executer(DRONE, "faux", max_corrections=0, llm=llm) | {"run": 1}
    assert l["statut"] == "echec"
    assert l["codes_anomalies"] == "EXIGENCE_ORPHELINE x1 ; REF_INCONNUE x1"
    ok = graphe.executer(DRONE, "faux") | {"run": 2}
    assert ok["codes_anomalies"] == ""
    tableau = graphe.resume([l, ok])
    assert "| 1/2 |" in tableau and "| EXIGENCE_ORPHELINE x1, REF_INCONNUE x1 |" in tableau
    assert "- drone_s2_provisoire / faux / run 1 : EXIGENCE_ORPHELINE x1 ; REF_INCONNUE x1" in tableau


def test_codes_anomalies_tries_et_comptes():
    anomalies = [{"code": "REF_INCONNUE"}, {"code": "EXIGENCE_ORPHELINE"}, {"code": "EXIGENCE_ORPHELINE"},
                 {"code": "FONCTION_ORPHELINE", "preexistante": True}]
    assert graphe.codes_anomalies(anomalies) == "EXIGENCE_ORPHELINE x2 ; REF_INCONNUE x1"


def test_fusion_ancien_csv_sans_colonne(tmp_path, monkeypatch, capsys):
    """Un CSV écrit avant la colonne codes_anomalies se fusionne encore (valeur vide)."""
    anciens = [c for c in graphe.CHAMPS if c != "codes_anomalies"]
    with open(tmp_path / "ancien_graphe.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=anciens)
        w.writeheader()
        w.writerow(dict.fromkeys(anciens, "") | {"cas": "aida_s2", "fournisseur": "ministral-14b", "run": 1,
                                                "statut": "echec", "duree_s": 12.5, "appels": 8})
    monkeypatch.setattr(sys, "argv", ["graphe", "--fusionner", str(tmp_path)])
    graphe.main()
    sortie = capsys.readouterr().out
    assert "| aida_s2 | ministral-14b | 0/1 |" in sortie and "run 1 : -" in sortie


def test_details_du_passage_enregistres(tmp_path):
    f = tmp_path / "d" / "drone_faux_1.json"
    l = graphe.executer(DRONE, "faux", details=f)
    d = json.loads(f.read_text(encoding="utf-8"))
    assert d["statut"] == l["statut"] and d["etat"]["fonctions"] and isinstance(d["anomalies"], list)
