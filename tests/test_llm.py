import json
import pathlib
import httpx
import pytest
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, FauxLLM
from orchestration.graphe import construire_graphe
from orchestration.llm import creer_llm, erreur_api, extraire_json

DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))
CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))


def faux_serveur(requetes):
    """Simule l'API /chat/completions : répond selon l'agent visé par le prompt système."""
    def repondre(req):
        corps = json.loads(req.content)
        requetes.append((str(req.url), req.headers["authorization"], corps))
        agent = "EXIGENCES" if "agent Exigences" in corps["messages"][0]["content"] else "SA"
        texte = "```json\n" + json.dumps(DRONE[agent][-1]) + "\n```"
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": corps["model"],
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": texte}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    return httpx.Client(transport=httpx.MockTransport(repondre))


def test_faux_par_nom():
    assert isinstance(creer_llm("faux"), FauxLLM)


def test_fournisseur_inconnu():
    with pytest.raises(ValueError):
        creer_llm("gpt-inexistant")


def test_cle_absente(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="MISTRAL_API_KEY"):
        creer_llm("mistral-small")


@pytest.mark.parametrize("texte", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Voici :\n```\n{"a": 1}\n```'])
def test_extraire_json(texte):
    assert json.loads(extraire_json(texte)) == {"a": 1}


def test_s2_avec_mistral_simule(monkeypatch, tmp_path):
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-test")
    requetes = []
    llm = creer_llm("mistral-small", http_client=faux_serveur(requetes))
    g = construire_graphe(llm, tmp_path / "sortie")
    config = {"configurable": {"thread_id": "t"}}
    res = g.invoke({"cas": CAS}, config)
    assert res["__interrupt__"][0].value["anomalies"] == []
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte"
    url, auth, corps = requetes[0]
    assert url == "https://api.mistral.ai/v1/chat/completions" and auth == "Bearer cle-test"
    assert corps["model"] == "mistral-small-latest"
    assert corps["response_format"] == {"type": "json_object"}


def test_mistral_espace_les_appels(monkeypatch):
    """Offre gratuite Mistral : 1 requête par seconde, appels espacés et nouvelles tentatives sur 429."""
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-test")
    llm = creer_llm("mistral-small")
    assert llm.bound.rate_limiter is not None and llm.bound.max_retries == 6


def test_429_reessaye_puis_message_clair(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-test")
    appels = []

    def refuser(req):
        appels.append(req)
        return httpx.Response(429, headers={"retry-after-ms": "1"},
                              json={"message": "Rate limit exceeded", "type": "rate_limited", "code": "1300"})
    llm = creer_llm("mistral-small", http_client=httpx.Client(transport=httpx.MockTransport(refuser)),
                    rate_limiter=None)
    with pytest.raises(Exception) as e:
        llm.invoke("bonjour")
    assert len(appels) == 7   # 1 appel + 6 nouvelles tentatives
    assert "429" in erreur_api(e.value)
    assert erreur_api(ValueError("autre")) is None


def test_plateforme_modele(monkeypatch):
    """N'importe quel modèle d'une plateforme se teste sans modifier fournisseurs.py."""
    monkeypatch.setenv("GROQ_API_KEY", "cle-test")
    llm = creer_llm("groq:qwen/qwen3.8-27b")
    assert llm.bound.model_name == "qwen/qwen3.8-27b"
    assert str(llm.bound.openai_api_base).startswith("https://api.groq.com")
    with pytest.raises(ValueError, match="plateforme"):
        creer_llm("inconnue:modele")
    with pytest.raises(ValueError):
        creer_llm("groq:")


def test_groq_reponse_non_tronquee(monkeypatch):
    """Groq coupe à 3 072 tokens par défaut : la SA d'IFE (S3) était tronquée."""
    monkeypatch.setenv("GROQ_API_KEY", "cle-test")
    assert creer_llm("groq-gptoss").bound.max_tokens == 12000
    assert creer_llm("groq:openai/gpt-oss-20b").bound.max_tokens == 12000
