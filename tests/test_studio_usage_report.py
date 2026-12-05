"""Rapport d'usage de la V2 : générateur de l'équipe (sf8.rapport_usage) sur le vrai historique du moteur, mesures
seulement, commentaires sur choix explicite, téléchargement du fichier exact de l'aperçu, protections locales."""
import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from studio.service import RAPPORTS_GARDES, APIError
from tests import test_studio_api as api_tests

service, http, request, done = api_tests.service, api_tests.http, api_tests.request, api_tests.done

TITRE = "Projet confidentiel Zeta"
COMMENTAIRE = "Ajoute la surveillance de la batterie du drone Zeta"


def demo_titree(service):
    return done(service, service.create_session({"provider": "faux", "case_id": "drone_s2_provisoire", "title": TITRE}))


def refuser_puis_approuver(service, identifier, relecture=1.1):
    time.sleep(relecture)   # temps de relecture réel, mesuré par l'historique LangGraph
    first = service.detail(identifier)
    done(service, service.decide(identifier, {"verdict": "refus", "comment": COMMENTAIRE,
                                              "revision": first["revision"]}))
    second = service.detail(identifier)
    assert second["status"] == "awaiting_review"
    done(service, service.decide(identifier, {"verdict": "accord", "revision": second["revision"]}))
    assert service.detail(identifier)["status"] == "exported"


def empreintes(dossier: Path) -> dict:
    return {str(p.relative_to(dossier)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(dossier.rglob("*")) if p.is_file()}


def test_report_reflects_real_v2_history_without_content(service):
    service.configure({"provider": "gemini-lite", "api_key": "configured_secret_key_1234567890"})
    identifier = demo_titree(service)
    model = service.detail(identifier)["model"]
    refuser_puis_approuver(service, identifier)
    result = service.usage_report({})
    report = result["report"]
    assert report["application"] == "Atelier MBSE V2" and report["commentaires_inclus"] is False
    [analyse] = report["analyses"]
    # Mesures tirées du moteur réel : décisions, refus, relance des agents, temps de relecture, taille, appels.
    assert analyse["id"] == identifier and analyse["scenario"] == "S2" and analyse["llm"] == "faux"
    assert analyse["statut"] == "exporte" and analyse["decisions"] == ["refus", "accord"]
    assert analyse["refus"] == 1 and analyse["corrections_auto"] >= 1
    assert analyse["duree_relecture_s"] >= 1.0
    assert analyse["taille"]["exigences"] == len(model["exigences"])
    assert analyse["taille"]["fonctions"] == len(model["fonctions"])
    assert analyse["appels_llm"] > 0 and analyse["copie_capella"] is True
    assert analyse["validation_capella"] == "non lancée" and "commentaires_refus" not in analyse
    # Démo seulement : la synthèse (analyses à IA réelle) reste vide, comme dans l'ancienne interface.
    assert report["synthese"]["analyses"] == 1 and report["synthese"]["analyses_llm_reel"] == 0
    # Aucun contenu, chemin ni secret, dans le JSON comme dans la version lisible.
    texte = json.dumps(report, ensure_ascii=False) + result["markdown"]
    interdits = [TITRE, COMMENTAIRE, "configured_secret_key", str(service.base), str(service.base.parent),
                 str(Path.home()), "Donnees", "analyses/", "http://", "https://"]
    interdits += [e["texte"] for e in model["exigences"]] + [f["nom"] for f in model["fonctions"]]
    interdits += [c["nom"] for c in model.get("capacites", [])] + [x["nom"] for x in model.get("echanges", [])]
    for valeur in interdits:
        assert valeur not in texte, valeur


def test_comments_only_on_explicit_opt_in(service):
    identifier = demo_titree(service)
    refuser_puis_approuver(service, identifier, relecture=0)
    for data in ({}, {"include_comments": False}):
        report = service.usage_report(data)["report"]
        assert report["commentaires_inclus"] is False
        assert COMMENTAIRE not in json.dumps(report, ensure_ascii=False)
    result = service.usage_report({"include_comments": True})
    assert result["include_comments"] is True and result["report"]["commentaires_inclus"] is True
    assert result["report"]["analyses"][0]["commentaires_refus"] == [COMMENTAIRE]
    assert "commentaires des refus sont inclus" in result["markdown"]
    for data in ({"include_comments": "true"}, {"include_comments": 1}, {"comments": True}, {"path": "/tmp"}):
        with pytest.raises(APIError) as error:
            service.usage_report(data)
        assert error.value.status == 400


def test_secret_typed_in_a_comment_is_redacted_even_with_opt_in(service):
    key = "pasted_secret_key_abcdef123456"
    service.configure({"provider": "gemini-lite", "api_key": key})
    identifier = demo_titree(service)
    detail = service.detail(identifier)
    done(service, service.decide(identifier, {"verdict": "refus", "comment": f"clé {key} à retirer",
                                              "revision": detail["revision"]}))
    report = json.dumps(service.usage_report({"include_comments": True})["report"])
    assert key not in report and key[-8:] not in report and "***" in report


def test_provider_model_without_address_and_v2_capella_result(service):
    identifier = demo_titree(service)
    sidecar = service.runs / "studio" / f"{identifier}.json"
    meta = json.loads(sidecar.read_text(encoding="utf-8"))
    # Analyse dont le profil enregistré pointe vers une API d'entreprise : seuls fournisseur et modèle sont gardés.
    meta |= {"provider": "custom", "demo": False, "capella": {"status": "validated", "complete": False,
                                                              "report_path": str(service.workspace / "r.html")},
             "provider_config": {"url": "https://llm.interne.example/v1", "modele": "modele-maison",
                                 "cle": "STUDIO_CUSTOM_API_KEY"}}
    sidecar.write_text(json.dumps(meta), encoding="utf-8")
    report = service.usage_report({})["report"]
    [analyse] = report["analyses"]
    assert analyse["llm"] == "custom:modele-maison"
    assert analyse["validation_capella"] == "0 erreur, partielle"
    assert report["synthese"]["analyses_llm_reel"] == 1
    assert report["synthese"]["validation_capella"] == {"0 erreur, partielle": 1}
    texte = json.dumps(report)
    assert "llm.interne.example" not in texte and "STUDIO_CUSTOM_API_KEY" not in texte and "r.html" not in texte
    meta["capella"] = {"status": "failed"}
    sidecar.write_text(json.dumps(meta), encoding="utf-8")
    assert service.usage_report({})["report"]["analyses"][0]["validation_capella"] == "erreurs"


def test_running_or_unreadable_sessions_are_skipped(service):
    identifier = demo_titree(service)
    (service.runs / "studio" / "deadbeef.json").write_text("{}", encoding="utf-8")
    report = service.usage_report({})["report"]
    assert [a["id"] for a in report["analyses"]] == [identifier] and report["analyses_ignorees"] == 1
    service.busy.add(identifier)
    report = service.usage_report({})["report"]
    assert report["analyses"] == [] and report["analyses_ignorees"] == 2


def test_report_is_read_only_and_keeps_approval(service):
    identifier = demo_titree(service)
    refuser_puis_approuver(service, identifier, relecture=0)
    before = service.detail(identifier)
    approved = (service.runs / identifier / "etat_approuve.json").read_bytes()
    files = empreintes(service.runs)
    for include in (False, True, False):
        service.usage_report({"include_comments": include})
    after = service.detail(identifier)
    assert after["revision"] == before["revision"] and after["status"] == "exported"
    assert after["artifacts"] == before["artifacts"]
    assert (service.runs / identifier / "etat_approuve.json").read_bytes() == approved
    assert empreintes(service.runs) == files
    # Les aperçus vivent hors des analyses et seuls les derniers sont gardés.
    for _ in range(RAPPORTS_GARDES + 2):
        last = service.usage_report({})
    assert len(list((service.data / "rapports-usage").glob("*.json"))) == RAPPORTS_GARDES
    assert service.usage_report_file(last["report_id"])[0].is_file()


def telecharger(url, headers=None):
    try:
        response = urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.headers, response.read()


def test_http_usage_report_protections_and_exact_download(http, service):
    identifier = demo_titree(service)
    refuser_puis_approuver(service, identifier, relecture=0)
    token = {"X-MBSE-Token": service.token}
    assert request(http, "/api/usage-report", {})[0] == 403
    assert request(http, "/api/usage-report", {}, token | {"Origin": "https://outside.example"})[0] == 403
    assert request(http, "/api/usage-report", {}, token | {"Sec-Fetch-Site": "cross-site"})[0] == 403
    assert request(http, "/api/usage-report", {}, token | {"Host": "outside.example"})[0] == 403
    assert request(http, "/api/usage-report", headers=token, raw=b"{}")[0] == 415
    assert request(http, "/api/usage-report", {"include_comments": "yes"}, token)[0] == 400
    assert not (service.data / "rapports-usage").exists()

    status, preview = request(http, "/api/usage-report", {}, token)
    assert status == 200 and preview["include_comments"] is False
    assert preview["download_url"] == f"/api/sessions/rapport-usage/artifacts/{preview['report_id']}"
    status, headers, body = telecharger(http + preview["download_url"])
    assert status == 200
    assert headers.get_content_type() == "application/json"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Content-Disposition"] == "attachment; filename*=UTF-8''" + preview["filename"]
    assert preview["filename"].startswith("rapport_usage_atelier_mbse_") and preview["filename"].endswith(".json")
    assert json.loads(body) == preview["report"]   # le fichier exact de l'aperçu
    assert COMMENTAIRE.encode() not in body and str(service.base).encode() not in body

    # Avec les commentaires : seulement sur demande, et un autre fichier ; le premier reste inchangé.
    _, avec = request(http, "/api/usage-report", {"include_comments": True}, token)
    assert COMMENTAIRE.encode() in telecharger(http + avec["download_url"])[2]
    assert telecharger(http + preview["download_url"])[2] == body

    base = "/api/sessions/rapport-usage/artifacts/"
    assert telecharger(http + base + "0" * 32)[0] == 404
    for invalid in ("ABC", "x" * 32, preview["report_id"] + "0", "%2e%2e"):
        assert telecharger(http + base + invalid)[0] in {400, 404}
    assert telecharger(http + preview["download_url"], {"Sec-Fetch-Site": "cross-site"})[0] == 403
    assert telecharger(http + preview["download_url"], {"Origin": "https://outside.example"})[0] == 403
    assert telecharger(http + preview["download_url"], {"Host": "outside.example"})[0] == 403
    assert request(http, "/api/sessions/rapport-usage")[0] in {400, 404}
    # La pseudo-analyse ne donne accès à aucun livrable d'analyse, ni l'inverse.
    artifact = service.detail(identifier)["artifacts"][0]
    assert telecharger(http + base + artifact["id"])[0] in {400, 404}
    assert telecharger(http + f"/api/sessions/{identifier}/artifacts/{preview['report_id']}")[0] == 404


def test_interface_offers_report_with_comments_off_by_default():
    web = Path(__file__).resolve().parent.parent / "studio" / "web"
    page = (web / "index.html").read_text(encoding="utf-8")
    script = (web / "app.js").read_text(encoding="utf-8")
    assert 'href="#/rapport" data-nav="rapport"' in page
    case = script[script.index("function vueRapport()"):]
    case = case[:case.index("\n}\n")]
    assert "h('input', { type: 'checkbox', id: 'rapport-commentaires' })" in case
    assert "checked" not in case.split("rapport-commentaires", 1)[1].split(")", 1)[0]
    assert "include_comments: caseComm.checked" in case
    # Téléchargement par un lien de livrable local (fenêtres natives), jamais par un envoi.
    assert "download: nomFichier(r.filename)" in script and "fetch(" not in case
