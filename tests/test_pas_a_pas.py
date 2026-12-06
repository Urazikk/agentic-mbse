"""Génération pas à pas (demande d'Oscar, 05/12) : une pause après l'agent SA, avant l'agent Exigences."""
import json
import pathlib
import sys
import pytest
from langgraph.types import Command
from orchestration import noeuds, run
from orchestration.faux_llm import REPONSES, FauxLLM, depuis_fichier
from orchestration.graphe import construire_graphe

CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))
SA_OK = json.dumps(DRONE["SA"][0])
EXIG_OK = json.dumps(DRONE["EXIGENCES"][1])
CONFIG = {"configurable": {"thread_id": "t"}}


def lancer(llm, tmp_path, cas=CAS, max_corrections=3, pas_a_pas=True):
    g = construire_graphe(llm, tmp_path / "sortie")
    return g, g.invoke({"cas": cas, "max_corrections": max_corrections, "pas_a_pas": pas_a_pas}, CONFIG)


def reprendre(g, verdict, commentaire=""):
    return g.invoke(Command(resume={"verdict": verdict, "commentaire": commentaire}), CONFIG)


def pause(res):
    return res["__interrupt__"][0].value


def appels(llm, agent):
    return [a["messages"][1].content for a in llm.appels if a["agent"] == agent]


def test_pause_apres_l_agent_sa_puis_validation_finale(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    g, res = lancer(llm, tmp_path)
    p = pause(res)
    assert p["etape"] == "sa" and "analyse système" in p["question"]
    # l'agent Exigences n'a pas encore tourné : la SA est montrée seule, sans anomalie d'exigence (S2 : les
    # exigences fournies ne sont pas encore reprises, ce n'est pas un défaut à cette étape)
    assert not appels(llm, "EXIGENCES") and p["etat"]["fonctions"] and not p["etat"]["exigences"]
    assert p["anomalies"] == []
    assert not (tmp_path / "sortie").exists()
    res = reprendre(g, "accord")
    p = pause(res)
    assert p["etape"] == "finale" and p["etat"]["exigences"] and len(appels(llm, "EXIGENCES")) == 1
    assert len(appels(llm, "SA")) == 1   # la SA validée n'est pas refaite
    res = reprendre(g, "accord")
    assert res["statut"] == "exporte"
    etat = json.loads((tmp_path / "sortie" / "etat_approuve.json").read_text(encoding="utf-8"))
    # seule la validation finale est une décision de l'état approuvé ; celle de la SA est au journal
    assert [d["verdict"] for d in etat["decisions"]] == ["accord"]
    assert "SF4 : analyse système : accord" in res["journal"]


def test_sans_pas_a_pas_une_seule_pause(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    g, res = lancer(llm, tmp_path, pas_a_pas=False)
    assert pause(res)["etape"] == "finale" and len(appels(llm, "EXIGENCES")) == 1
    assert reprendre(g, "accord")["statut"] == "exporte"


def test_refus_de_la_sa_relance_seulement_l_agent_sa(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    g, _ = lancer(llm, tmp_path)
    res = reprendre(g, "refus", "ajoute une fonction de communication avec la station sol")
    assert pause(res)["etape"] == "sa"
    sa = appels(llm, "SA")
    assert len(sa) == 2 and "ajoute une fonction de communication avec la station sol" in sa[1]
    assert not appels(llm, "EXIGENCES")


def test_anomalie_de_la_sa_corrigee_avant_la_pause(tmp_path):
    sa_vide = json.loads(SA_OK)
    sa_vide["capacites"][1]["fonctions"] = []           # CAP-002 vide
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_vide), SA_OK], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path)
    assert pause(res)["etape"] == "sa" and pause(res)["anomalies"] == []
    assert len(appels(llm, "SA")) == 2 and "CAPACITE_VIDE" in appels(llm, "SA")[1]
    assert not appels(llm, "EXIGENCES")


def test_refus_final_ramene_a_la_validation_de_la_sa(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    g, _ = lancer(llm, tmp_path)
    reprendre(g, "accord")                               # SA
    res = reprendre(g, "refus", "relie REQ-003 au suivi de trajectoire")
    assert pause(res)["etape"] == "sa" and len(appels(llm, "SA")) == 2
    res = reprendre(g, "accord")                         # nouvelle SA
    assert pause(res)["etape"] == "finale"
    # la demande de l'ingénieur est transmise à l'agent Exigences, qui refait ses exigences sur la nouvelle SA
    assert "relie REQ-003 au suivi de trajectoire" in appels(llm, "EXIGENCES")[-1]
    assert reprendre(g, "accord")["statut"] == "exporte"



def test_sa_validee_n_est_plus_corrigee_automatiquement(tmp_path):
    """Relecture de Simon (PR #64) : une anomalie de traçabilité de la SA, acceptée à l'étape de la SA, revenait au
    contrôle final et relançait l'agent SA, qui changeait la SA validée. Elle est désormais remontrée à la
    validation finale, sans nouvel appel à l'agent SA ; les anomalies d'exigences restent corrigées."""
    sa_vide = json.loads(SA_OK)
    sa_vide["capacites"][1]["fonctions"] = []           # CAP-002 vide : traçabilité, que l'agent SA ne corrige pas
    exig_orpheline = json.dumps(DRONE["EXIGENCES"][0])  # REQ-005 orpheline : corrigée par l'agent Exigences
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_vide)], "EXIGENCES": [exig_orpheline, EXIG_OK]})
    g, res = lancer(llm, tmp_path, max_corrections=1)
    assert pause(res)["etape"] == "sa" and [a["code"] for a in pause(res)["anomalies"]] == ["CAPACITE_VIDE"]
    appels_sa = len(appels(llm, "SA"))
    res = reprendre(g, "accord", "CAP-002 vide accepté")
    p = pause(res)
    assert p["etape"] == "finale" and len(appels(llm, "SA")) == appels_sa   # SA validée inchangée
    assert len(appels(llm, "EXIGENCES")) == 2                               # REQ-005 corrigée
    assert [(a["code"], a.get("sa_validee")) for a in p["anomalies"]] == [("CAPACITE_VIDE", True)]
    assert not any("déjà validée" in ligne for ligne in res["journal"])
    assert "SF3 : 0 anomalie(s), 1 de l'analyse système validée, laissée(s) à l'ingénieur" in res["journal"]
    assert reprendre(g, "accord")["statut"] == "exporte"   # l'ingénieur tranche, comme pour toute traçabilité

def test_refus_de_la_sa_au_dela_de_la_borne(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    g, _ = lancer(llm, tmp_path, max_corrections=1)
    reprendre(g, "refus", "non")
    res = reprendre(g, "refus", "toujours non")
    assert res["statut"] == "refuse" and "__interrupt__" not in res and not (tmp_path / "sortie").exists()


def test_bout_en_bout_avec_le_jeu_drone(tmp_path):
    """Jeu enregistré : la 1re réponse Exigences a une exigence orpheline, corrigée après la validation de la SA."""
    llm = depuis_fichier(REPONSES / "drone_s2.json")
    g, res = lancer(llm, tmp_path)
    assert pause(res)["etape"] == "sa"
    res = reprendre(g, "accord")
    assert pause(res)["etape"] == "finale" and pause(res)["anomalies"] == []
    assert len(appels(llm, "EXIGENCES")) == 2 and len(appels(llm, "SA")) == 1
    assert reprendre(g, "accord")["statut"] == "exporte"


def test_s3_etape_sa_montre_les_exigences_importees(tmp_path):
    cas = json.loads(pathlib.Path("cas/definitions/ife_s3.json").read_text(encoding="utf-8"))
    llm = depuis_fichier(REPONSES / "ife_s3.json")
    g, res = lancer(llm, tmp_path, cas=cas)
    p = pause(res)
    importe = json.loads(pathlib.Path(cas["modele_entree"]).read_text(encoding="utf-8"))
    assert p["etape"] == "sa" and not appels(llm, "EXIGENCES")
    assert {r["id"] for r in p["etat"]["exigences"]} == {r["id"] for r in importe["exigences"]}
    assert not any(a["code"] in ("LIEN_IMPORTE_SUPPRIME", "FONCTION_ORPHELINE") for a in p["anomalies"])
    res = reprendre(g, "accord")
    assert pause(res)["etape"] == "finale"


def test_controle_de_la_sa_seule_ignore_les_exigences():
    """Fonction qu'aucune capacité ni chaîne n'utilise : une exigence pourra la référencer, elle n'est pas
    signalée avant l'agent Exigences ; exigences fournies pas encore reprises : pas d'anomalie non plus."""
    sa = json.loads(SA_OK)
    sa["fonctions"].append({"id": "FCT-099", "nom": "Journaliser le vol", "allouee_a": "Systeme"})
    etat = {"cas": CAS, "etat": None, "importe": None, "sortie_sa": json.dumps(sa), "corrections": 0}
    codes = {a["code"] for a in noeuds.controle(etat, sa_seule=True)["anomalies"]}
    assert not codes & {"FONCTION_ORPHELINE", "EXIGENCE_FOURNIE_ABSENTE", "EXIGENCE_ORPHELINE"}
    complet = noeuds.controle(etat | {"sortie_exigences": EXIG_OK})
    assert "FONCTION_ORPHELINE" in {a["code"] for a in complet["anomalies"]}


def test_cli_pas_a_pas_differer_puis_reprendre(tmp_path, monkeypatch, capsys):
    """run.py --pas-a-pas : arrêt à l'étape de l'analyse système, reprise plus tard, puis validation finale."""
    def lancer_cli(*args):
        monkeypatch.setattr(sys, "argv", ["run", *args])
        with pytest.raises(SystemExit) as fin:
            run.main()
        return fin.value.code, capsys.readouterr().out

    code, out = lancer_cli("--cas", "cas/definitions/drone_s2_provisoire.json", "--llm", "faux", "--pas-a-pas",
                           "--differer", "--sortie", str(tmp_path))
    assert code == 0 and "Étape 1 sur 2 : analyse système à valider" in out and "Validation reportée" in out
    run_id = next((tmp_path / "reprise").glob("*.json")).stem
    proposition = (tmp_path / run_id / "proposition.md").read_text(encoding="utf-8")
    assert proposition.startswith("# Analyse système à valider") and "REQ-" not in proposition
    assert json.loads((tmp_path / "reprise" / f"{run_id}.json").read_text(encoding="utf-8"))["pas_a_pas"] is True

    code, out = lancer_cli("--reprendre", run_id, "--auto", "accord", "--sortie", str(tmp_path))
    assert code == 0 and "Statut : exporte" in out
    assert "SF4 : analyse système : accord" in out and "SF4 : accord" in out


def test_session_pas_a_pas(tmp_path):
    """Module partagé par la V1 et la V2 : étape de la pause, option gardée avec le run, suivi lisible."""
    from interface import session
    etapes = []
    run_id = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path, pas_a_pas=True, suivi=etapes.append)
    r = session.lire(run_id, tmp_path)
    assert r["en_pause"] and r["etape"] == "sa" and r["pas_a_pas"] and not r["pause"]["etat"]["exigences"]
    assert "Contrôles SF3 de l'analyse système : aucune anomalie" in etapes
    assert json.loads((tmp_path / "reprise" / f"{run_id}.json").read_text(encoding="utf-8"))["pas_a_pas"] is True
    etapes.clear()
    session.decider(run_id, "accord", sortie=tmp_path, suivi=etapes.append)
    assert etapes[0] == "Analyse système validée par l'ingénieur"
    r = session.lire(run_id, tmp_path)
    assert r["etape"] == "finale" and r["pause"]["etat"]["exigences"]
    session.decider(run_id, "accord", sortie=tmp_path)
    assert session.lire(run_id, tmp_path)["statut"] == "exporte"
    sans = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    assert session.lire(sans, tmp_path)["etape"] == "finale"


def test_application_v1_pas_a_pas(tmp_path, monkeypatch):
    """V1 (Streamlit) : réglage de la barre latérale, étape de l'analyse système, puis proposition complète."""
    from streamlit.testing.v1 import AppTest
    from interface import session
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value("faux").run()
    at.toggle(key="pas_a_pas").set_value(True).run()
    assert session.preference("pas_a_pas", tmp_path)   # gardé pour les prochains lancements
    at.selectbox(key="cas_pret").set_value("drone_s2_provisoire").run()
    at.button(key="lancer_cas").click().run()
    assert not at.exception
    run_id = at.session_state["run_id"]
    assert session.lire(run_id)["etape"] == "sa"
    textes = " ".join(m.value for m in at.markdown)
    assert "Analyse système à valider" in textes
    valider = [b for b in at.button if b.key and b.key.startswith("valider-")]
    assert len(valider) == 1 and valider[0].label == "Valider l'analyse système"
    valider[0].click().run()
    assert not at.exception
    r = session.lire(run_id)
    assert r["en_pause"] and r["etape"] == "finale" and not (tmp_path / run_id).exists()   # rien d'exporté
    assert any("Analyse système validée" in m.markdown[0].value for m in at.chat_message if m.markdown)
    valider = [b for b in at.button if b.key and b.key.startswith("valider-")]
    assert len(valider) == 1 and valider[0].label == "Valider et exporter"
    valider[0].click().run()
    assert not at.exception and session.lire(run_id)["statut"] == "exporte"


def test_rapport_d_usage_compte_l_etape_de_l_analyse_systeme(tmp_path):
    from interface import session
    from sf8 import rapport_usage
    run_id = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path, pas_a_pas=True)
    session.decider(run_id, "refus", "ajoute une fonction de communication", sortie=tmp_path)
    session.decider(run_id, "accord", sortie=tmp_path)
    session.decider(run_id, "accord", sortie=tmp_path)
    r = rapport_usage.resumer(run_id, tmp_path)
    assert r["pas_a_pas"] and r["validations_analyse_systeme"] == 2 and r["statut"] == "exporte"
    assert r["decisions"] == ["accord"]   # décisions de l'état approuvé : la validation finale
    assert r["anomalies_par_controle"][:2] == [0, 0]   # contrôles de la SA seule comptés aussi
