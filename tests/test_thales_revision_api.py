"""Révisions V2 par HTTP : portée explicite, accord humain et conservation des versions."""
import hashlib
import json
import time

from interface import session
from sf3.ecarts import ecarts
from tests import test_studio_api as api_tests

service, http = api_tests.service, api_tests.http
request, done = api_tests.request, api_tests.done


def _origine(service, monkeypatch):
    identifiant = api_tests.demo(service)
    d = service.detail(identifiant)
    done(service, service.decide(identifiant, {"verdict": "accord", "revision": d["revision"]}))
    # Le moteur reste le faux LLM ; seule l'éligibilité UI est simulée, aucune clé ni appel externe.
    meta = service._sidecar(identifiant)
    service._save_sidecar(identifiant, meta | {"demo": False, "provider": "mistral"})
    monkeypatch.setattr(service, "_restore_provider", lambda run_id, meta: None)
    return identifiant


def _empreintes(dossier):
    return {p.relative_to(dossier).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in dossier.rglob("*") if p.is_file()}


def _redacteur_valide(service, identifiant):
    modele = service.detail(identifiant)["model"]
    session._LLMS[identifiant].reponses["DOCUMENTAIRE"] = [json.dumps({
        "introduction": "Introduction révisée pour la recette.", "contexte": "Contexte révisé pour la recette.",
        "capacites": [{"id": c["id"], "description": f"Description révisée de {c['nom']}."}
                      for c in modele["capacites"]]})]


def test_redaction_par_http_ne_relance_pas_les_agents_modele(http, service, monkeypatch):
    from orchestration import noeuds
    identifiant = _origine(service, monkeypatch)
    d = service.detail(identifiant)
    avant = _empreintes(service.runs / identifiant)
    token = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}

    def interdit(*args, **kwargs):
        raise AssertionError("Une révision rédactionnelle ne doit pas appeler SA ou Exigences")

    monkeypatch.setattr(noeuds, "agent_sa", interdit)
    monkeypatch.setattr(noeuds, "agent_exigences", interdit)
    statut, job = request(http, f"/api/sessions/{identifiant}/revise",
                         {"revision": d["revision"], "comment": "Clarifier le contexte dans la spécification.",
                          "scope": "document", "step_by_step": True}, token)
    assert statut == 202
    revision = done(service, job)
    proposition = request(http, f"/api/sessions/{revision}")[1]
    assert proposition["status"] == "awaiting_review" and proposition["stage"] == "final"
    assert proposition["revision_scope"] == "document" and not proposition["step_by_step"]
    assert not proposition["artifacts"]
    assert not (service.runs / revision / "etat_approuve.json").exists()
    e = ecarts(d["model"], proposition["model"])
    assert not any(e[k] for k in ("ajoutes", "modifies", "supprimes"))
    assert d["model"]["besoin"] == proposition["model"]["besoin"]
    assert d["model"]["titre"] == proposition["model"]["titre"]
    _, job = request(http, f"/api/sessions/{revision}/decision",
                     {"revision": proposition["revision"], "verdict": "refus",
                      "comment": "Préciser aussi la description des capacités."}, token)
    done(service, job)
    p = service.detail(revision)
    assert p["status"] == "awaiting_review" and not p["artifacts"]
    _redacteur_valide(service, revision)
    _, job = request(http, f"/api/sessions/{revision}/decision",
                     {"revision": p["revision"], "verdict": "accord"}, token)
    done(service, job)
    final = service.detail(revision)
    assert final["status"] == "exported"
    assert {"word", "markdown", "capella"} <= {a["kind"] for a in final["artifacts"]}
    assert _empreintes(service.runs / identifiant) == avant


def test_revision_http_refuse_portee_invalide_et_requete_sans_jeton(http, service, monkeypatch):
    identifiant = _origine(service, monkeypatch)
    detail = service.detail(identifiant)
    corps = {"revision": detail["revision"], "comment": "Clarifier le contexte."}
    statut, erreur = request(http, f"/api/sessions/{identifiant}/revise", corps)
    assert statut == 403 and erreur["error"]["code"] == "invalid_token"
    token = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}
    for scope in ("anything", {}, None):
        statut, erreur = request(http, f"/api/sessions/{identifiant}/revise", corps | {"scope": scope}, token)
        assert statut == 400 and erreur["error"]["code"] == "invalid_revision_scope"


def test_panne_du_llm_documentaire_par_http_reprise_sans_perte(http, service, monkeypatch):
    identifiant = _origine(service, monkeypatch)
    avant = _empreintes(service.runs / identifiant)
    d = service.detail(identifiant)
    token = {"X-MBSE-Token": request(http, "/api/config")[1]["csrf_token"]}
    _, job = request(http, f"/api/sessions/{identifiant}/revise",
                     {"revision": d["revision"], "comment": "Clarifier le contexte du document.",
                      "scope": "document"}, token)
    revision = done(service, job)
    llm = session._LLMS[revision]
    original = type(llm)._generate

    def panne(*args, **kwargs):
        raise RuntimeError("Fournisseur temporairement indisponible")

    monkeypatch.setattr(type(llm), "_generate", panne)
    p = service.detail(revision)
    _, job = request(http, f"/api/sessions/{revision}/decision",
                     {"revision": p["revision"], "verdict": "accord"}, token)
    fin = time.monotonic() + 30
    while time.monotonic() < fin:
        resultat = service.job(job["job_id"])
        if resultat["state"] in {"done", "failed"}:
            break
        time.sleep(0.02)
    assert resultat["state"] == "failed"
    p = request(http, f"/api/sessions/{revision}")[1]
    assert p["status"] == "interrupted" and p["artifacts"] == []
    chemin_md = hashlib.sha256(b"specification.md").hexdigest()[:20]
    assert request(http, f"/api/sessions/{revision}/artifacts/{chemin_md}")[0] == 409
    monkeypatch.setattr(type(llm), "_generate", original)
    _redacteur_valide(service, revision)
    statut, job = request(http, f"/api/sessions/{revision}/resume", {"revision": p["revision"]}, token)
    assert statut == 202
    done(service, job)
    termine = service.detail(revision)
    assert termine["status"] == "exported"
    assert {"word", "markdown"} <= {a["kind"] for a in termine["artifacts"]}
    assert "Contexte révisé pour la recette." in (service.runs / revision / "specification.md").read_text(
        encoding="utf-8")
    assert _empreintes(service.runs / identifiant) == avant
