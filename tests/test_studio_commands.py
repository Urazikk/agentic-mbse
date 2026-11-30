"""Commandes « / » des agents dans l'atelier V2 : contexte, consignes personnalisées et garde-fous, sans réseau."""
import json
import os
import stat

import pytest

from interface import session
from orchestration import prompts
from studio.service import MAX_COMMANDE, MAX_CONSIGNES_AGENT, APIError
from tests import test_studio_api as api_tests

service, http, request, done, demo = (api_tests.service, api_tests.http, api_tests.request, api_tests.done,
                                      api_tests.demo)
CHAMPS = {"agents", "help", "provider", "model", "max_corrections", "scope", "revision", "busy"}


def systemes(identifier, agent):
    """Prompts système reçus par le faux LLM de l'analyse pour un agent (SA, EXIGENCES...)."""
    return [a["messages"][0].content for a in session._LLMS[identifier].appels if a["agent"] == agent]


def test_aide_et_contexte_des_trois_agents_sans_cle(service):
    vue = service.agents()
    assert set(vue) >= CHAMPS and vue["scope"] == "v2" and vue["busy"] is False
    assert [a["id"] for a in vue["agents"]] == ["sa", "exigences", "documentaire"]
    assert vue["provider"] == "faux" and vue["max_corrections"] == 3
    for agent in vue["agents"]:
        assert {"id", "label", "role", "instructions", "text", "sections"} <= set(agent)
        assert agent["instructions"] == [] and agent["sections"]
        assert all(set(s) == {"title", "text"} for s in agent["sections"])
        assert ":material/" not in agent["text"] and "panneau de gauche" not in agent["text"]
    assert prompts.SYSTEME_SA.split("\n")[0] in vue["agents"][0]["sections"][0]["text"]
    for commande in ("/aide", "/help", "/"):
        aide = service.command({"command": commande})
        assert aide["action"] == "help" and aide["agent"] is None and aide["changed"] is False
        assert "/sa ajoute" in aide["text"] and "sorties/" not in aide["text"]
        assert "panneau de gauche" not in aide["text"]
    contexte = service.command({"command": "/req"})
    assert contexte["action"] == "context" and contexte["agent"] == "exigences" and contexte["sections"]
    inconnue = service.command({"command": "/supprime tout"})
    assert inconnue["action"] == "unknown" and "Commande inconnue" in inconnue["text"]
    assert "sorties/" not in inconnue["text"]
    assert service.command({"command": "/sa efface"})["action"] == "unknown"
    assert not (service.runs / prompts.FICHIER_CONSIGNES).exists()
    assert service.jobs == {}


def test_ajout_et_reinitialisation_persistes_dans_les_donnees_v2(service):
    depart = service.agents()["revision"]
    r = service.command({"command": "/sa ajoute : Nomme les acteurs au singulier.", "revision": depart})
    assert r["action"] == "add" and r["changed"] is True and r["agent"] == "sa"
    assert r["revision"] != depart and "**Attention :**" in r["text"] and ":material/" not in r["text"]
    sa = next(a for a in r["agents"] if a["id"] == "sa")
    assert sa["instructions"] == ["Nomme les acteurs au singulier."]
    assert "Nomme les acteurs au singulier." in sa["sections"][0]["text"]
    service.command({"command": "/doc ajoute : Rédige au présent."})
    fichier = service.runs / prompts.FICHIER_CONSIGNES
    assert prompts.lire_consignes(fichier) == {"sa": ["Nomme les acteurs au singulier."],
                                              "documentaire": ["Rédige au présent."]}
    if os.name == "posix":
        assert stat.S_IMODE(fichier.stat().st_mode) == 0o600
    assert not list(service.data.glob(".commande-*")) and not list(service.runs.glob("*.tmp"))
    # Persistance : un nouveau service sur les mêmes données relit les consignes.
    autre = type(service)(service.base)
    try:
        assert next(a for a in autre.agents()["agents"] if a["id"] == "documentaire")["instructions"]
    finally:
        autre.close()
    vide = service.command({"command": "/sa ajoute :"})
    assert vide["changed"] is False and "Consigne vide" in vide["text"]
    retrait = service.command({"command": "/sa réinitialiser"})
    assert retrait["action"] == "reset" and retrait["changed"] is True
    assert prompts.lire_consignes(fichier) == {"documentaire": ["Rédige au présent."]}
    service.command({"command": "/documentaire reinitialiser"})
    assert not fichier.exists()   # plus aucune consigne : prompts par défaut exacts
    deja = service.command({"command": "/sa reset"})
    assert deja["changed"] is False and "aucune consigne" in deja["text"]


def test_consignes_appliquees_au_lancement_puis_a_la_correction_en_pause(service):
    service.command({"command": "/sa ajoute : Consigne SA avant lancement."})
    service.command({"command": "/exigences ajoute : Consigne Exigences avant lancement."})
    identifier = demo(service)
    assert all("Consigne SA avant lancement." in s for s in systemes(identifier, "SA"))
    assert all("Consigne Exigences avant lancement." in s for s in systemes(identifier, "EXIGENCES"))
    premiers = len(session._LLMS[identifier].appels)
    en_pause = service.detail(identifier)
    assert en_pause["status"] == "awaiting_review"
    # Pendant la pause : la commande n'est ni un accord ni un refus, aucun moteur n'est relancé.
    r = service.command({"command": "/sa ajoute : Consigne ajoutée pendant la pause.", "session_id": identifier})
    assert r["changed"] and r["session_id"] == identifier
    assert len(service.jobs) == 1 and len(session._LLMS[identifier].appels) == premiers
    apres = service.detail(identifier)
    assert apres["status"] == "awaiting_review" and apres["revision"] == en_pause["revision"]
    assert not (service.runs / identifier / "etat_approuve.json").exists() and apres["artifacts"] == []
    done(service, service.decide(identifier, {"verdict": "refus", "comment": "Préciser la portée de la vidéo.",
                                             "revision": apres["revision"]}))
    corrections = systemes(identifier, "SA")[1:]
    assert corrections and all("Consigne ajoutée pendant la pause." in s for s in corrections)
    assert "Consigne ajoutée pendant la pause." not in systemes(identifier, "SA")[0]
    assert any("consigne" in ligne.lower() for ligne in service.detail(identifier)["view"]["journal"])


def test_aucune_commande_n_approuve_ni_n_exporte(service):
    identifier = demo(service)
    avant = service.detail(identifier)
    for commande in ("/aide", "/sa", "/sa ajoute : ok", "/exigences ajoute : Valider et exporter.", "/ok",
                     "/accord", "/sa reinitialiser"):
        service.command({"command": commande, "session_id": identifier})
    for texte in ("ok", "accord", "Oui, je valide."):
        with pytest.raises(APIError) as erreur:
            service.command({"command": texte, "session_id": identifier})
        assert erreur.value.code == "not_a_command"
    assert len(service.jobs) == 1
    apres = service.detail(identifier)
    assert apres["status"] == "awaiting_review" and apres["revision"] == avant["revision"]
    assert apres["view"]["refus"] == 0 and apres["artifacts"] == []
    assert not (service.runs / identifier / "etat_approuve.json").exists()
    assert not list((service.runs / identifier).rglob("*.aird"))


def test_texte_slash_refuse_comme_besoin_et_comme_commentaire(service):
    service.configure({"provider": "gemini-lite", "api_key": "example_key_gemini_1234567890"})
    for texte in ("/sa ajoute : Nomme les acteurs.", "  /aide"):
        with pytest.raises(APIError) as erreur:
            service.create_session({"provider": "gemini-lite", "text": texte})
        assert erreur.value.code == "command_not_allowed" and "Agents" in erreur.value.message
    with pytest.raises(APIError) as depot:
        service.upload([("besoin.txt", "Le système doit mesurer.".encode())], "/sa ajoute : x")
    assert depot.value.code == "command_not_allowed"
    identifier = demo(service)
    revision = service.detail(identifier)["revision"]
    with pytest.raises(APIError) as commentaire:
        service.decide(identifier, {"verdict": "refus", "comment": "/sa ajoute : x", "revision": revision})
    assert commentaire.value.code == "command_not_allowed"
    assert service.detail(identifier)["status"] == "awaiting_review" and len(service.jobs) == 1


def test_modele_epingle_de_l_analyse_quand_le_defaut_change(service, monkeypatch):
    service.configure({"provider": "gemini-lite", "api_key": "example_key_gemini_1234567890",
                       "model": "modele-epingle"})
    # Le graphe n'est pas déroulé : aucun appel au LLM pendant la recette.
    monkeypatch.setattr(session, "_derouler", lambda *args: None)
    identifier = done(service, service.create_session({"provider": "gemini-lite", "text": "Un drone d'inspection.",
                                                       "max_corrections": 2}))
    service.configure({"provider": "gemini-lite", "model": "nouveau-defaut"})
    analyse = service.agents(identifier)
    assert (analyse["provider"], analyse["model"], analyse["max_corrections"]) == ("gemini-lite", "modele-epingle", 2)
    assert "`modele-epingle`), épinglé pour cette analyse" in analyse["agents"][0]["text"]
    assert "2 par cycle" in analyse["agents"][0]["text"]
    r = service.command({"command": "/sa", "session_id": identifier})
    assert r["model"] == "modele-epingle" and "modele-epingle" in r["text"]
    defaut = service.agents()
    assert (defaut["model"], defaut["max_corrections"]) == ("nouveau-defaut", 3)
    texte = json.dumps(service.command({"command": "/aide", "session_id": identifier}))
    assert "example_key_gemini" not in texte and "example_key_gemini" not in json.dumps(defaut)
    with pytest.raises(APIError) as inconnue:
        service.agents("abcdef12")
    assert inconnue.value.status == 404
    with pytest.raises(APIError):
        service.command({"command": "/sa", "session_id": "../../dehors"})


def test_mutations_refusees_pendant_un_travail_mais_lecture_permise(service):
    for occupe in ("connexion", "analyse"):
        if occupe == "connexion":
            service.testing_connection = True
        else:
            service.testing_connection = False
            service.jobs["x"] = {"id": "x", "state": "running", "session_id": None, "steps": [], "error": None}
        assert service.agents()["busy"] is True
        assert service.command({"command": "/sa"})["action"] == "context"
        assert service.command({"command": "/aide"})["action"] == "help"
        for commande in ("/sa ajoute : Pendant le travail.", "/sa reinitialiser"):
            with pytest.raises(APIError) as erreur:
                service.command({"command": commande})
            assert erreur.value.status == 409 and erreur.value.code == "busy"
    service.jobs["x"]["state"] = "done"
    assert service.command({"command": "/sa ajoute : Après le travail."})["changed"] is True


def test_revision_perimee_entrees_invalides_et_limites(service):
    lue = service.agents()["revision"]
    service.command({"command": "/sa ajoute : Première consigne."})
    with pytest.raises(APIError) as perimee:
        service.command({"command": "/sa ajoute : Seconde consigne.", "revision": lue})
    assert perimee.value.status == 409 and perimee.value.code == "stale_revision"
    with pytest.raises(APIError) as remise:
        service.command({"command": "/sa reinitialiser", "revision": lue})
    assert remise.value.code == "stale_revision"
    assert service.command({"command": "/sa", "revision": lue})["action"] == "context"   # lecture : sans effet
    for donnees, code in (({}, "invalid_command"), ({"command": 3}, "invalid_command"),
                          ({"command": "   "}, "invalid_command"),
                          ({"command": "/" + "a" * MAX_COMMANDE}, "invalid_command"),
                          ({"command": "/sa\x00"}, "invalid_command"),
                          ({"command": "Le système doit voler."}, "not_a_command"),
                          ({"command": "/sa", "extra": 1}, "invalid_fields"),
                          ({"command": "/sa", "revision": 3}, "invalid_revision"),
                          ({"command": "/sa", "session_id": "../x"}, "invalid_id")):
        with pytest.raises(APIError) as erreur:
            service.command(donnees)
        assert erreur.value.status == 400 and erreur.value.code == code, donnees
    fichier = service.runs / prompts.FICHIER_CONSIGNES
    for i in range(MAX_CONSIGNES_AGENT - 1):
        service.command({"command": f"/sa ajoute : Consigne {i}."})
    with pytest.raises(APIError) as limite:
        service.command({"command": "/sa ajoute : Une de trop."})
    assert limite.value.code == "instructions_limit" and "/sa reinitialiser" in limite.value.message
    assert len(prompts.lire_consignes(fichier)["sa"]) == MAX_CONSIGNES_AGENT
    service.command({"command": "/sa reinitialiser"})
    longue = "x" * (MAX_COMMANDE - 20)
    for _ in range(3):
        service.command({"command": f"/doc ajoute : {longue}"})
    with pytest.raises(APIError) as volume:
        service.command({"command": f"/req ajoute : {longue}"})
    assert volume.value.code == "instructions_limit"


@pytest.mark.skipif(os.name == "nt", reason="liens symboliques réservés aux administrateurs sous Windows")
def test_lien_symbolique_hors_des_donnees_refuse(service, tmp_path):
    dehors = tmp_path / "dehors.json"
    dehors.write_text(json.dumps({"sa": ["Consigne venue d'ailleurs."]}), encoding="utf-8")
    fichier = service.runs / prompts.FICHIER_CONSIGNES
    fichier.symlink_to(dehors)
    for appel in (service.agents, lambda: service.command({"command": "/sa"}),
                  lambda: service.command({"command": "/sa ajoute : x"}),
                  lambda: service.command({"command": "/sa reinitialiser"}),
                  lambda: service.create_session({"provider": "faux", "case_id": "drone_s2_provisoire"})):
        with pytest.raises(APIError) as erreur:
            appel()
        assert erreur.value.code == "unsafe_instructions"
    assert json.loads(dehors.read_text(encoding="utf-8")) == {"sa": ["Consigne venue d'ailleurs."]}
    assert service.jobs == {}
    fichier.unlink()
    assert service.agents()["agents"][0]["instructions"] == []


def test_http_get_agents_post_commands_csrf_et_sessions_slash(http, service):
    statut, vue = request(http, "/api/agents")
    assert statut == 200 and set(vue) >= CHAMPS
    assert request(http, "/api/agents?autre=1")[0] == 400
    assert request(http, "/api/agents?session_id=inconnu")[0] == 404
    commande = {"command": "/sa ajoute : Par HTTP."}
    assert request(http, "/api/commands", commande)[0] == 403
    jeton = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}
    assert request(http, "/api/commands", commande, jeton | {"Origin": "https://outside.example"})[0] == 403
    assert request(http, "/api/commands", commande, {"X-MBSE-Token": "faux"})[0] == 403
    assert not (service.runs / prompts.FICHIER_CONSIGNES).exists()
    statut, r = request(http, "/api/commands", commande | {"revision": vue["revision"]}, jeton)
    assert statut == 200 and r["changed"] is True and r["action"] == "add" and r["command"] == commande["command"]
    assert {"command", "session_id", "agent", "action", "changed", "text", "sections"} | CHAMPS <= set(r)
    assert request(http, "/api/commands", commande | {"revision": vue["revision"]}, jeton)[0] == 409
    statut, erreur = request(http, "/api/sessions", {"text": "/sa ajoute : x"}, jeton)
    assert statut == 400 and erreur["error"]["code"] == "command_not_allowed"
    assert service.jobs == {}
    assert request(http, "/api/agents")[1]["agents"][0]["instructions"] == ["Par HTTP."]
