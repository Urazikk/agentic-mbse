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


def test_reponse_tronquee_devient_une_anomalie_corrigeable(monkeypatch, tmp_path):
    """finish_reason « length » avec JSON imposé : langchain-openai lève LengthFinishReasonError. Avant, le run
    s'arrêtait sur une trace brute ; désormais SF3 demande une réponse plus courte et les tokens sont comptés."""
    monkeypatch.setenv("MISTRAL_API_KEY", "cle-test")
    appels, prompts = [], []

    def repondre(req):
        corps = json.loads(req.content)
        agent = "EXIGENCES" if "agent Exigences" in corps["messages"][0]["content"] else "SA"
        appels.append(agent)
        prompts.append(corps["messages"][1]["content"])
        coupe = agent == "SA" and appels.count("SA") == 1
        texte = '{"capacites": [{"id": "CAP-001", "nom": "Surv' if coupe else json.dumps(DRONE[agent][-1])
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": corps["model"],
            "choices": [{"index": 0, "finish_reason": "length" if coupe else "stop",
                         "message": {"role": "assistant", "content": texte}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 4096 if coupe else 10, "total_tokens": 5096}})
    llm = creer_llm("codestral", http_client=httpx.Client(transport=httpx.MockTransport(repondre)),
                    rate_limiter=None)
    res = construire_graphe(llm, tmp_path).invoke({"cas": CAS}, {"configurable": {"thread_id": "t"}})
    assert "__interrupt__" in res and res["corrections"] == 1
    alerte = "réponse coupée par la limite de sortie du modèle : correction demandée"
    assert res["consommation"][0] == {"agent": "SA", "entree": 1000, "sortie": 4096, "estime": False, "alerte": alerte}
    # SA coupée : pas d'appel inutile à l'agent Exigences, l'agent SA est relancé avec le conseil de SF3
    assert appels == ["SA", "SA", "EXIGENCES"]
    assert "réponse coupée avant la fin" in prompts[1]


def test_contenu_en_liste_des_modeles_qui_raisonnent():
    from langchain_core.messages import AIMessage
    from orchestration.noeuds import appeler

    class Raisonneur(FauxLLM):
        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            from langchain_core.outputs import ChatGeneration, ChatResult
            contenu = [{"type": "thinking", "thinking": "..."}, {"type": "text", "text": '{"a": 1}'}]
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=contenu))])
    texte, _ = appeler(Raisonneur(reponses={}), [], "SA")
    assert json.loads(texte) == {"a": 1}


@pytest.mark.parametrize(("code", "attendu"), [(402, "Experiment"), (403, "403"), (404, "404"), (400, "400"),
                                               (422, "422")])
def test_erreur_api_codes_frequents(code, attendu):
    class ErreurHttp(Exception):
        status_code = code
    assert attendu in erreur_api(ErreurHttp())


def test_erreur_api_reseau():
    class APITimeoutError(Exception):
        pass

    class APIConnectionError(Exception):
        pass
    assert "timeout" in erreur_api(APITimeoutError())
    assert "ollama serve" in erreur_api(APIConnectionError())


def test_reglages_env_lus_a_la_resolution(monkeypatch):
    """GROQ_MODELE, OLLAMA_NUM_CTX... sont lus quand le fournisseur est résolu, donc après load_dotenv()."""
    from benchmark.fournisseurs import resoudre
    monkeypatch.setenv("GROQ_MODELE", "modele-du-env")
    monkeypatch.setenv("OLLAMA_NUM_CTX", "32768")
    assert resoudre("groq-gptoss")["modele"] == "modele-du-env"
    assert resoudre("ollama-qwen")["contexte"] == 32768
    monkeypatch.delenv("GROQ_MODELE")
    assert resoudre("groq-gptoss")["modele"] == "openai/gpt-oss-120b"
