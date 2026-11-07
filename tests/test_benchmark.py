import json
import sys
import benchmark.run as run

BON = {"scenario": "S2", "besoin": "drone",
       "capacites": [{"id": "CAP-001", "nom": "Naviguer", "fonctions": ["FCT-001"]}],
       "fonctions": [{"id": "FCT-001", "nom": "Calculer trajectoire"}, {"id": "FCT-002", "nom": "Transmettre vidéo"}],
       "echanges": [], "chaines": [{"id": "CHN-001", "nom": "Naviguer", "fonctions": ["FCT-001", "FCT-001"],
                                    "capacite": "CAP-001"}],
       "exigences": [{"id": "REQ-001", "nom": "r", "texte": "t"},
                                      {"id": "REQ-002", "nom": "r", "texte": "t"}],
       "liens": [{"exigence": "REQ-001", "fonction": "FCT-001"}]}
CAS = {"scenario": "S2", "besoin": "drone", "exigences_fournies": ["a", "b", "c", "d"]}


def test_evaluer_valide():
    r = run.evaluer(json.dumps(BON), CAS)
    assert r["json_valide"] and r["nb_structure"] == 0
    assert r["nb_tracabilite"] == 3  # REQ-002 orpheline, FCT-002 orpheline, CHN-001 sans échange
    assert r["couverture_exigences"] == 0.5 and r["exigences_liees"] == 0.5   # REQ-001 et 002 sur 4 ; REQ-001 liée


def test_evaluer_json_casse():
    assert not run.evaluer("Voici : {oops", CAS)["json_valide"]


def test_main_bout_en_bout(tmp_path, monkeypatch, capsys):
    reponses = iter([json.dumps(BON), "{oops"])
    monkeypatch.setattr(run, "appeler",
                        lambda nom, m: (next(reponses), {"prompt_tokens": 1, "completion_tokens": 1}, 0.5))
    monkeypatch.chdir(tmp_path)
    cas = tmp_path / "cas.json"
    cas.write_text(json.dumps(CAS))
    monkeypatch.setattr(sys, "argv", ["run", "--cas", str(cas), "--runs", "2", "--pause", "0",
                                      "--fournisseurs", "ollama-qwen"])
    run.main()
    out = capsys.readouterr().out
    assert "ollama-qwen" in out and "50%" in out
    assert len(list((tmp_path / "benchmark/resultats").glob("*.csv"))) == 1


def test_evaluer_avec_reference():
    import pathlib
    from sf3.etat import EtatSRD
    p = pathlib.Path(__file__).parent.parent / "cas/references/ife_sa.json"
    ref = EtatSRD.model_validate_json(p.read_text(encoding="utf-8"))
    r = run.evaluer(p.read_text(encoding="utf-8"), {"scenario": "S3", "besoin": ""}, ref)
    assert r["f1_fonctions"] == 1.0 and r["rappel_echanges"] == 1.0


def test_prompt_s3_contient_modele():
    from benchmark.prompts import utilisateur
    assert "FCT-001" in utilisateur({"scenario": "S3", "besoin": "x"}, '{"fonctions":[{"id":"FCT-001"}]}')


def test_couverture_par_identifiant():
    """Couverture = exigences fournies retrouvées par identifiant (ou origine d'une contrainte), pas leur nombre."""
    autre = dict(BON, exigences=[{"id": "REQ-007", "nom": "r", "texte": "t"},
                                 {"id": "REQ-008", "nom": "r", "texte": "t"}],
                 liens=[], contraintes=[{"id": "CTR-001", "nom": "m", "texte": "t", "origine": "REQ-003",
                                         "elements": ["Systeme"]}])
    r = run.evaluer(json.dumps(autre), CAS)
    assert r["couverture_exigences"] == 0.25 and r["exigences_liees"] == 0.0


def test_debit_mistral_regle_dans_env(monkeypatch):
    from benchmark.fournisseurs import resoudre
    monkeypatch.delenv("MISTRAL_REQUETES_MINUTE", raising=False)
    assert resoudre("codestral")["debit"] == 0.5
    monkeypatch.setenv("MISTRAL_REQUETES_MINUTE", "2")
    assert resoudre("codestral")["debit"] == 2 / 60
    assert resoudre("mistral:magistral-small-latest")["debit"] == 2 / 60
    assert "debit" not in resoudre("groq-gptoss")   # autres fournisseurs inchangés
