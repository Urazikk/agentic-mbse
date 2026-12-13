"""Révision d'une analyse exportée (aller-retour demandé par le tuteur, 13/12) : on repart de la version approuvée
avec la demande de l'ingénieur, les écarts lui sont montrés, et rien n'est écrit sans un nouvel accord."""
import copy
import json
import pathlib
import pytest
from langgraph.types import Command
from interface import session
from orchestration import prompts
from orchestration.faux_llm import REPONSES, FauxLLM
from orchestration.graphe import construire_graphe
from sf3.ecarts import ecarts, resume

CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))
SA = DRONE["SA"][0]
EXIG = DRONE["EXIGENCES"][1]
CONFIG = {"configurable": {"thread_id": "t"}}
DEMANDE = "Renommer FCT-007 en « Surveiller l'énergie » et changer le texte de REQ-002."


def sa_revisee() -> dict:
    sa = copy.deepcopy(SA)
    next(f for f in sa["fonctions"] if f["id"] == "FCT-007")["nom"] = "Surveiller l'énergie"
    return sa


def exig_revisees() -> dict:
    ex = copy.deepcopy(EXIG)
    ex["exigences"][1]["texte"] = "Le système doit suivre une trajectoire planifiée sans intervention de l'opérateur."
    return ex


def approuve(tmp_path) -> dict:
    """Version approuvée et exportée de l'analyse d'origine (drone S2, faux LLM)."""
    g = construire_graphe(FauxLLM(reponses={"SA": [json.dumps(SA)], "EXIGENCES": [json.dumps(EXIG)]}),
                          tmp_path / "origine")
    g.invoke({"cas": CAS, "max_corrections": 3}, CONFIG)
    assert g.invoke(Command(resume={"verdict": "accord"}), CONFIG)["statut"] == "exporte"
    etat = json.loads((tmp_path / "origine" / "etat_approuve.json").read_text(encoding="utf-8"))
    for f in etat["fonctions"]:   # comme après une copie Capella : uuid posés par l'export
        f["uuid_capella"] = "uuid-" + f["id"]
    return etat


def reviser(tmp_path, llm, demande=DEMANDE, pas_a_pas=False):
    cas = CAS | {"revision": {"depuis": "abc", "demande": demande, "etat": approuve(tmp_path)}}
    g = construire_graphe(llm, tmp_path / "revision")
    return g, g.invoke({"cas": cas, "max_corrections": 3, "pas_a_pas": pas_a_pas}, CONFIG)


def test_ecarts_entre_deux_versions():
    avant = {"scenario": "S2", "fonctions": [{"id": "FCT-001", "nom": "A"}, {"id": "FCT-002", "nom": "B"}],
             "exigences": [{"id": "REQ-001", "nom": "r", "texte": "t"}],
             "liens": [{"exigence": "REQ-001", "fonction": "FCT-001"}]}
    apres = {"scenario": "S2", "fonctions": [{"id": "FCT-001", "nom": "A", "uuid_capella": "x", "source": "import"},
                                             {"id": "FCT-003", "nom": "C"}],
             "exigences": [{"id": "REQ-001", "nom": "r", "texte": "t"}],
             "liens": [{"exigence": "REQ-001", "fonction": "FCT-003"}]}
    e = ecarts(avant, apres)
    assert [x["id"] for x in e["ajoutes"]] == ["FCT-003"]
    assert [x["id"] for x in e["supprimes"]] == ["FCT-002"]
    assert [x["id"] for x in e["modifies"]] == ["REQ-001"]   # lien changé ; uuid et source ignorés
    assert resume(e) == "1 ajout, 1 modification, 1 suppression"
    assert resume(ecarts(avant, avant)) == "aucun ajout, aucune modification, aucune suppression"


def test_revision_repart_de_la_version_approuvee_et_montre_les_ecarts(tmp_path):
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_revisee())], "EXIGENCES": [json.dumps(exig_revisees())]})
    g, res = reviser(tmp_path, llm)
    p = res["__interrupt__"][0].value
    assert p["etape"] == "finale" and p["demande_revision"] == DEMANDE
    assert {x["id"] for x in p["modifications"]["modifies"]} == {"FCT-007", "REQ-002"}
    assert not p["modifications"]["ajoutes"] and not p["modifications"]["supprimes"]
    # l'agent SA reçoit la version approuvée, la consigne de révision et la demande
    message = llm.appels[0]["messages"][1].content
    assert "RÉVISION" in message and "Proposition précédente" in message and DEMANDE in message
    assert "Surveiller la batterie" in message
    # le texte d'une exigence fournie peut changer à la demande de l'ingénieur (pas rétabli ni signalé)
    assert not any(a["code"].startswith("EXIGENCE_FOURNIE") for a in p["anomalies"])
    assert "révision : 0 ajout" not in " ".join(res["journal"])
    assert any("SF3 : révision : aucun ajout, 2 modifications, aucune suppression" in j for j in res["journal"])
    # rien n'est écrit sans un nouvel accord, même si la version d'origine portait un accord
    assert not (tmp_path / "revision").exists() and p["etat"]["decisions"] == []
    res = g.invoke(Command(resume={"verdict": "accord"}), CONFIG)
    assert res["statut"] == "exporte"
    etat = json.loads((tmp_path / "revision" / "etat_approuve.json").read_text(encoding="utf-8"))
    assert next(f for f in etat["fonctions"] if f["id"] == "FCT-007")["nom"] == "Surveiller l'énergie"
    assert not any(f.get("uuid_capella") for f in etat["fonctions"])   # uuid de l'ancienne copie retirés
    assert [d["verdict"] for d in etat["decisions"]] == ["accord"]
    # l'agent documentaire reçoit aussi la demande (une révision peut ne viser que la rédaction)
    assert DEMANDE in next(a for a in llm.appels if a["agent"] == "DOCUMENTAIRE")["messages"][1].content


def test_revision_pas_a_pas_montre_les_ecarts_de_la_sa(tmp_path):
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_revisee())], "EXIGENCES": [json.dumps(exig_revisees())]})
    _, res = reviser(tmp_path, llm, pas_a_pas=True)
    p = res["__interrupt__"][0].value
    assert p["etape"] == "sa" and [x["id"] for x in p["modifications"]["modifies"]] == ["FCT-007"]


def test_revision_sans_demande_echoue(tmp_path):
    _, res = reviser(tmp_path, FauxLLM(reponses={}), demande="  ")
    assert res["statut"] == "echec" and "révision sans demande" in res["journal"][-1]


def test_prompts_sans_revision_inchanges():
    assert "RÉVISION" not in prompts.utilisateur_sa(CAS) + prompts.utilisateur_exigences(CAS, "{}")
    cas = CAS | {"revision": {"demande": "x"}}
    assert prompts.CONSIGNE_REVISION in prompts.utilisateur_sa(cas)
    assert prompts.CONSIGNE_REVISION_EXIGENCES in prompts.utilisateur_exigences(cas, "{}")


def test_session_reviser_une_analyse_exportee(tmp_path, monkeypatch):
    origine = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    with pytest.raises(ValueError, match="seule une analyse exportée"):
        session.reviser(origine, DEMANDE, sortie=tmp_path)
    session.decider(origine, "accord", sortie=tmp_path)
    assert session.revisable(origine, tmp_path) is None
    with pytest.raises(ValueError, match="décrivez"):
        session.reviser(origine, " ", sortie=tmp_path)
    jeu = tmp_path / "jeu.json"
    jeu.write_text(json.dumps({"SA": [sa_revisee()], "EXIGENCES": [exig_revisees()]}), encoding="utf-8")
    monkeypatch.setattr(session, "reponses_par_defaut", lambda chemin, cas: jeu)
    rev = session.reviser(origine, DEMANDE, sortie=tmp_path)
    assert rev != origine
    vue = session.lire(rev, tmp_path)
    assert vue["en_pause"] and vue["pause"]["modifications"]["modifies"]
    cas = json.loads(pathlib.Path(session._meta(tmp_path, rev)["cas"]).read_text(encoding="utf-8"))
    assert cas["revision"]["depuis"] == origine and cas["exigences_fournies"] == CAS["exigences_fournies"]
    assert cas["revision"]["etat"]["fonctions"] and "journal" not in cas["revision"]["etat"]
    # même modèle Capella que l'origine : la révision en écrit une nouvelle copie
    assert session._meta(tmp_path, rev)["modele"] == session._meta(tmp_path, origine)["modele"]
    session.decider(rev, "accord", sortie=tmp_path)
    assert session.lire(rev, tmp_path)["statut"] == "exporte"
    assert session.lire(origine, tmp_path)["statut"] == "exporte"   # l'origine n'est pas touchée
    # une révision exportée se révise à son tour
    assert session.revisable(rev, tmp_path) is None


def test_import_direct_non_revisable(tmp_path):
    origine = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    meta_path = tmp_path / "reprise" / f"{origine}.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text(json.dumps(meta | {"en_place": True}), encoding="utf-8")
    assert "importée directement" in session.revisable(origine, tmp_path)
    assert session.revisable("inconnu", tmp_path) == "analyse inconnue"


# Atelier V2 : POST /api/sessions/{id}/revise
from studio.service import APIError  # noqa: E402
from tests import test_studio_api as api_tests  # noqa: E402

service, done = api_tests.service, api_tests.done


def test_v2_revision_d_une_analyse_exportee(service, monkeypatch):
    origine = api_tests.demo(service)
    detail = service.detail(origine)
    with pytest.raises(APIError) as e:   # pas encore exportée
        service.revise(origine, {"revision": detail["revision"], "comment": "x"})
    assert e.value.code == "not_revisable"
    done(service, service.decide(origine, {"verdict": "accord", "revision": detail["revision"]}))
    detail = service.detail(origine)
    assert detail["status"] == "exported" and detail["revisable"] is False   # exemple enregistré
    with pytest.raises(APIError) as e:
        service.revise(origine, {"revision": detail["revision"], "comment": "x"})
    assert e.value.code == "demo_revision"
    # analyse produite par une IA configurée (ici simulée : le moteur garde le faux LLM)
    meta = service._sidecar(origine)
    service._save_sidecar(origine, meta | {"demo": False, "provider": "mistral"})
    monkeypatch.setattr(service, "_restore_provider", lambda run_id, meta: None)
    detail = service.detail(origine)
    assert detail["revisable"] is True
    for corps, code in (({"revision": detail["revision"], "comment": " "}, "invalid_revision_request"),
                        ({"revision": "perimee", "comment": DEMANDE}, "stale_revision"),
                        ({"revision": detail["revision"], "comment": "/sa ajoute : x"}, "command_not_allowed")):
        with pytest.raises(APIError) as e:
            service.revise(origine, corps)
        assert e.value.code == code
    rev = done(service, service.revise(origine, {"revision": detail["revision"], "comment": DEMANDE}))
    d = service.detail(rev)
    assert rev != origine and d["status"] == "awaiting_review"
    assert d["revised_from"] == origine and d["change_request"] == DEMANDE and d["changes"] is not None
    assert d["title"].startswith("Modification : ") and d["provider"] == "mistral" and not d["demo"]
    assert service.detail(origine)["status"] == "exported"   # l'origine et ses livrables ne changent pas
    done(service, service.decide(rev, {"verdict": "accord", "revision": d["revision"]}))
    d = service.detail(rev)
    assert d["status"] == "exported" and "modele-capella.zip" in {a["name"] for a in d["artifacts"]}
    assert d["changes"] is None and d["revised_from"] == origine


def test_v1_faire_evoluer_une_analyse_exportee(tmp_path, monkeypatch):
    """Interface Streamlit : sous la bulle d'export, « Faire évoluer cette analyse » lance une nouvelle analyse
    en pause qui montre la demande et les changements ; l'analyse exportée reste telle quelle."""
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    jeu = tmp_path / "jeu.json"
    jeu.write_text(json.dumps({"SA": [sa_revisee()], "EXIGENCES": [exig_revisees()]}), encoding="utf-8")
    at = AppTest.from_file("../interface/app.py", default_timeout=60).run()
    at.selectbox(key="llm").set_value("faux").run()
    at.selectbox(key="cas_pret").set_value("drone_s2_provisoire").run()
    at.button(key="lancer_cas").click().run()
    origine = at.session_state["run_id"]
    at.button(key=next(b.key for b in at.button if b.key and b.key.startswith("valider-"))).click().run()
    assert session.lire(origine)["statut"] == "exporte"
    cle = next(b.key for b in at.button if b.key and b.key.startswith("modifier-"))
    zone = cle.replace("modifier-", "modif-", 1)
    at.text_area(key=zone).set_value("court").run()
    at.button(key=cle).click().run()
    assert any("Précisez" in w.value for w in at.warning)
    monkeypatch.setattr(session, "reponses_par_defaut", lambda chemin, cas: jeu)
    at.text_area(key=zone).set_value(DEMANDE).run()
    at.button(key=cle).click().run()
    assert not at.exception
    rev = at.session_state["run_id"]
    assert rev != origine and session.lire(rev)["en_pause"]
    assert any("Modification de l'analyse exportée" in i.value for i in at.info)
    assert session.lire(origine)["statut"] == "exporte"
