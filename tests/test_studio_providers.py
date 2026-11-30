"""Réglages de l'atelier : secrets, destinataire de la clé et reprise sans réseau."""
import json
import os
import threading

import httpx
import pytest

from benchmark.fournisseurs import FOURNISSEURS, resoudre
from studio import providers
from studio.service import APIError, StudioService
from tests import test_studio_api as api_tests

service, http, request = api_tests.service, api_tests.http, api_tests.request


def test_profiles_persist_without_returning_or_inheriting_keys(service, monkeypatch):
    key = "example_key_gemini_1234567890"
    service.configure({"provider": "gemini-lite", "api_key": key, "model": "gemini-test-model"})
    service.configure({"provider": "openrouter", "api_key": "example_key_router_1234567890"})
    result = service.configure({"provider": "gemini-lite", "api_key": ""})
    assert result["default_provider"] == "gemini-lite"
    p = next(p for p in result["providers"] if p["id"] == "gemini-lite")
    assert p["key_saved"] and p["configured"] and p["model"] == "gemini-test-model"
    assert key not in json.dumps(result)
    # La configuration persiste ; aucun héritage de la clé du terminal n'est utilisé.
    monkeypatch.setenv("GEMINI_API_KEY", "different_inherited_secret")
    reopened = StudioService(service.base)
    try:
        assert os.getenv("GEMINI_API_KEY") == key
        assert reopened.config()["default_provider"] == "gemini-lite"
        assert reopened._provider_config("gemini-lite")["modele"] == "gemini-test-model"
    finally:
        reopened.close()


def test_remove_key_clears_environment_and_every_profile_of_same_provider(service):
    service.configure({"provider": "codestral", "api_key": "example_key_mistral_1234567890"})
    assert next(p for p in service.config()["providers"] if p["id"] == "mistral-large")["configured"]
    result = service.configure({"provider": "codestral", "remove_key": True})
    assert not os.getenv("MISTRAL_API_KEY")
    assert "MISTRAL_API_KEY" not in service.config_file.read_text()
    for p in result["providers"]:
        if p["id"] in {"codestral", "mistral-large", "mistral-small", "ministral-14b", "ministral-8b"}:
            assert p["configured"] is False
    with pytest.raises(APIError, match="Configurez la clé"):
        service._effective_provider("codestral")


def test_remove_other_provider_key_keeps_current_default(service):
    service.configure({"provider": "codestral", "api_key": "mistral_test_key_1234567890"})
    service.configure({"provider": "gemini-lite", "api_key": "gemini_test_key_1234567890"})
    result = service.configure({"provider": "codestral", "remove_key": True})
    assert result["default_provider"] == "gemini-lite"
    assert "STUDIO_PROVIDER=gemini-lite" in service.config_file.read_text()
    assert os.getenv("GEMINI_API_KEY") == "gemini_test_key_1234567890"
    assert not os.getenv("MISTRAL_API_KEY")


@pytest.mark.parametrize("url", [
    "http://example.org/v1", "https://user:secret@example.org/v1", "https://example.org/v1?key=secret",
    "https://example.org/#fragment", "file:///etc/passwd", "https://example.org:invalid/v1",
    "https://example.org/\nextra", "https://example.org/\\other",
])
def test_unsafe_custom_urls_are_rejected_before_persistence(service, url):
    with pytest.raises(APIError):
        service.configure({"provider": "custom", "base_url": url, "model": "model-a"})
    assert not service.config_file.exists()


def test_custom_endpoint_change_cannot_reuse_saved_secret(service):
    original = {"provider": "custom", "base_url": "https://first.example/v1",
                "model": "model-a", "api_key": "first_key_1234567890123456"}
    service.configure(original)
    before = service.config_file.read_bytes()
    for action in (service.configure, service.test_connection):
        with pytest.raises(APIError) as error:
            action({"provider": "custom", "base_url": "https://second.example/v1", "api_key": ""})
        assert error.value.code == "key_for_new_url"
        assert service.config_file.read_bytes() == before
    result = service.configure({"provider": "custom", "base_url": "https://second.example/v1",
                                "api_key": "second_key_1234567890123456"})
    assert next(p for p in result["providers"] if p["id"] == "custom")["base_url"] == "https://second.example/v1"
    assert "first_key" not in service.config_file.read_text()


def test_local_custom_endpoint_and_ollama_model_can_be_configured(service):
    service.configure({"provider": "custom", "base_url": "http://127.0.0.1:1234/v1", "model": "local-model"})
    config = resoudre(service._effective_provider("custom"))
    assert config["cle"] is None and config["modele"] == "local-model"
    assert next(p for p in service.config()["providers"] if p["id"] == "custom")["local"]
    service.configure({"provider": "ollama-qwen", "model": "qwen3:8b",
                       "base_url": "http://localhost:11435/v1"})
    config = resoudre(service._effective_provider("ollama-qwen"))
    assert config["modele"] == "qwen3:8b" and config["type"] == "ollama"
    assert config["url"] == "http://localhost:11435/v1"
    with pytest.raises(APIError):
        service.configure({"provider": "ollama-qwen", "base_url": "https://remote.example/v1"})


def test_connection_uses_unsaved_values_and_never_changes_configuration(service, monkeypatch):
    service.configure({"provider": "gemini-lite", "api_key": "saved_secret_1234567890"})
    original = service.config_file.read_bytes()
    requests = []
    def connection(config, key):
        requests.append((config, key))
        return {"ok": True, "message": "Connexion réussie."}
    monkeypatch.setattr(providers, "connection", connection)
    result = service.test_connection({"provider": "gemini-lite", "api_key": "temporary_secret_1234567890",
                                      "model": "another-model"})
    assert result["ok"] and result["model"] == "another-model"
    assert requests[0][0]["modele"] == "another-model"
    assert requests[0][1] == "temporary_secret_1234567890"
    assert "temporary_secret" not in json.dumps(result)
    assert service.config_file.read_bytes() == original
    assert os.getenv("GEMINI_API_KEY") == "saved_secret_1234567890"


@pytest.mark.parametrize("status", [200, 302, 401, 402, 429, 500])
def test_connection_one_request_no_redirect_no_secret_response(monkeypatch, status):
    calls = []
    actual_client = httpx.Client
    def handler(request):
        calls.append(request)
        return httpx.Response(status, headers={"Location": "https://another.example"},
                              json={"choices": [{"message": {"content": '{"ok":true}'}}],
                                    "error": "provider echoes secret_key_123456789012"})
    def client(**kwargs):
        assert kwargs["follow_redirects"] is False and kwargs["timeout"] == 30
        return actual_client(**kwargs, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(providers.httpx, "Client", client)
    result = providers.connection(providers.settings("gemini-lite", {}), "secret_key_123456789012")
    assert len(calls) == 1
    assert result["ok"] == (status == 200)
    assert "secret_key" not in json.dumps(result)
    body = json.loads(calls[0].content)
    assert len(body["messages"]) == 1 and body["max_tokens"] == 1024
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"][0]["content"] == providers.TEST_PROMPT


@pytest.mark.parametrize("provider, model, tokens, delay", [
    ("gemini-lite", None, 1024, 30), ("gemini-flash", None, 4096, 90), ("groq-gptoss", None, 4096, 90),
    ("openai", None, 1024, 30), ("openai", "o4-mini", 4096, 90), ("openrouter", "qwen/qwen3-32b", 4096, 90),
    ("ollama-qwen", None, 256, 60), ("codestral", None, 1024, 30)])
def test_connection_budget_depends_on_provider_and_model(provider, model, tokens, delay):
    config = providers.settings(provider, {"STUDIO_MODEL_" + provider: model} if model else {})
    assert providers.budget_test(config) == (tokens, delay)
    # Délai toujours borné, sous celui du navigateur (100 s, app.js) ; plafond du profil respecté.
    assert delay <= 90
    assert providers.budget_test(config | {"sortie_max": 500})[0] == min(tokens, 500)


def mocked_connection(monkeypatch, provider, response, model=None):
    calls, timeouts = [], []
    actual_client = httpx.Client
    def client(**kwargs):
        timeouts.append(kwargs["timeout"])
        return actual_client(**kwargs, transport=httpx.MockTransport(lambda request: calls.append(request)
                                                                     or response(request)))
    monkeypatch.setattr(providers.httpx, "Client", client)
    config = providers.settings(provider, {"STUDIO_MODEL_" + provider: model} if model else {})
    return providers.connection(config, "secret_key_123456789012"), calls, timeouts


def test_gemini_flash_test_has_room_to_reason_and_succeeds(monkeypatch):
    # gemini-3.8-flash raisonne avant de répondre : avec 64 tokens, la réponse revenait vide ou coupée.
    def response(request):
        budget = json.loads(request.content)["max_tokens"]
        if budget < 1000:
            return httpx.Response(200, json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'},
                                                      "finish_reason": "stop"}]})
    result, calls, timeouts = mocked_connection(monkeypatch, "gemini-flash", response)
    assert result["ok"] and len(calls) == 1 and timeouts == [90]
    assert "ne garantit ni le quota, ni le coût, ni la qualité" in result["message"]


@pytest.mark.parametrize("choice", [{"message": {"content": '{"ok"'}, "finish_reason": "length"},
                                    {"message": {"content": None}, "finish_reason": "stop"},
                                    {"message": {"content": ""}, "finish_reason": "stop"}])
def test_cut_or_empty_answer_has_explicit_message(monkeypatch, choice):
    result, calls, _ = mocked_connection(monkeypatch, "gemini-lite",
                                         lambda request: httpx.Response(200, json={"choices": [choice]}))
    assert not result["ok"] and len(calls) == 1
    assert "1024 tokens" in result["message"] and "pas rendu de réponse complète" in result["message"]


def test_timeout_message_names_the_bounded_delay(monkeypatch):
    def response(request):
        raise httpx.ReadTimeout("lent", request=request)
    result, calls, timeouts = mocked_connection(monkeypatch, "gemini-flash", response)
    assert not result["ok"] and len(calls) == 1 and timeouts == [90]
    assert "90 secondes" in result["message"] and "raisonne longtemps" in result["message"]
    assert "secret_key" not in json.dumps(result)


def test_ollama_budget_is_sent_as_num_predict(monkeypatch):
    def response(request):
        assert json.loads(request.content)["options"] == {"num_predict": 256}
        return httpx.Response(200, json={"message": {"content": '{"ok": true}'}, "done_reason": "stop"})
    result, calls, timeouts = mocked_connection(monkeypatch, "ollama-qwen", response)
    assert result["ok"] and timeouts == [60] and "authorization" not in calls[0].headers


def test_connection_sends_no_business_content_and_saves_nothing(service, monkeypatch):
    # Une analyse existe : le test n'en envoie rien et n'enregistre ni clé ni réglage.
    identifier = api_tests.demo(service)
    business = service.detail(identifier)["model"]
    seen = []
    def response(request):
        seen.append(request.content.decode())
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})
    actual_client = httpx.Client
    monkeypatch.setattr(providers.httpx, "Client",
                        lambda **kwargs: actual_client(**kwargs, transport=httpx.MockTransport(response)))
    result = service.test_connection({"provider": "gemini-flash", "api_key": "transient_secret_1234567890"})
    assert result["ok"] and len(seen) == 1
    assert json.loads(seen[0])["messages"] == [{"role": "user", "content": providers.TEST_PROMPT}]
    assert all(e["texte"] not in seen[0] for e in business["exigences"])
    assert all(f["nom"] not in seen[0] for f in business["fonctions"])
    assert not service.config_file.exists()
    assert os.getenv("GEMINI_API_KEY", "") != "transient_secret_1234567890"


def test_test_endpoint_has_csrf_and_keeps_secret_out_of_response(http, service, monkeypatch):
    monkeypatch.setattr(providers, "connection", lambda config, key: {"ok": True, "message": "OK"})
    data = {"provider": "gemini-lite", "api_key": "transient_secret_1234567890"}
    assert request(http, "/api/config/test", data)[0] == 403
    status, result = request(http, "/api/config/test", data, {"X-MBSE-Token": service.token})
    assert status == 200 and result["ok"]
    assert "transient_secret" not in json.dumps(result)
    assert not service.config_file.exists()


def test_saved_profile_keeps_model_and_refuses_new_destination_on_resume(service, monkeypatch):
    service.configure({"provider": "custom", "base_url": "https://first.example/v1", "model": "old-model",
                       "api_key": "original_key_1234567890"})
    old = service._provider_config("custom")
    name = providers.register(old)
    # Simulation du point de reprise sauvegardé, sans lancer une IA distante.
    monkeypatch.setattr("studio.service.session._meta", lambda *args: {"llm": name})
    meta = {"provider": "custom", "provider_config": old}
    service.configure({"provider": "custom", "model": "new-model"})
    FOURNISSEURS.pop(name)
    service._restore_provider("example", meta)
    assert resoudre(name)["modele"] == "old-model"
    service.configure({"provider": "custom", "base_url": "https://second.example/v1",
                       "api_key": "new_destination_key_1234567890"})
    with pytest.raises(APIError) as error:
        service._restore_provider("example", meta)
    assert error.value.code == "provider_changed"


def test_busy_test_and_invalid_key_are_rejected(service):
    service.jobs["busy"] = {"state": "running"}
    with pytest.raises(APIError) as error:
        service.test_connection({"provider": "faux"})
    assert error.value.status == 409
    service.jobs.clear()
    with pytest.raises(APIError):
        service.configure({"provider": "openai", "api_key": "abc\nINJECT=value"})
    assert not service.config_file.exists()


def test_runtime_clients_reject_redirects(service):
    from orchestration.llm import creer_llm
    service.configure({"provider": "gemini-lite", "api_key": "runtime_key_123456789012"})
    llm = creer_llm(service._effective_provider("gemini-lite"), max_retries=0)
    assert llm.bound.max_retries == 0
    assert llm.bound.http_client.follow_redirects is False
    llm.bound.http_client.close()


def test_connection_lock_prevents_other_tab_from_changing_destination_or_starting_run(service, monkeypatch):
    started, release = threading.Event(), threading.Event()
    results = []
    def blocked(config, key):
        started.set()
        assert release.wait(5)
        return {"ok": True, "message": "OK"}
    monkeypatch.setattr(providers, "connection", blocked)
    thread = threading.Thread(target=lambda: results.append(service.test_connection({
        "provider": "gemini-lite", "api_key": "test_only_key_1234567890"})))
    thread.start()
    assert started.wait(3)
    try:
        assert service.config()["providers"]  # la consultation reste disponible pendant le test
        for action, data in [(service.configure, {"provider": "faux"}),
                             (service.test_connection, {"provider": "faux"}),
                             (service.create_session, {"provider": "faux", "case_id": "drone_s2_provisoire"})]:
            with pytest.raises(APIError) as error:
                action(data)
            assert error.value.status == 409
    finally:
        release.set()
        thread.join(5)
    assert results[0]["ok"] and not service.testing_connection
    assert service.configure({"provider": "faux"})["default_provider"] == "faux"


def test_ollama_unavailable_on_fresh_install_and_probe_is_cached(service, monkeypatch):
    calls = []
    def probe(config):
        calls.append(config["modele"])
        return {"available": False, "availability_message": "Modèle absent."}
    monkeypatch.setattr(providers, "ollama_availability", probe)
    first = next(p for p in service.config()["providers"] if p["id"] == "ollama-qwen")
    assert not first["configured"] and not first["available"]
    assert first["model"] == "qwen2.5:7b" and first["custom_url"]
    service.config()
    assert calls == ["qwen2.5:7b"]
    service.configure({"provider": "ollama-qwen", "model": "new-model"})
    assert calls == ["qwen2.5:7b", "new-model"]


@pytest.mark.parametrize(("status", "models", "available"), [
    (200, [{"name": "qwen2.5:7b"}], True), (200, [{"name": "different:latest"}], False), (503, [], False),
])
def test_ollama_probe_checks_installed_model_without_generating(monkeypatch, status, models, available):
    calls = []
    actual_client = httpx.Client
    def handler(request):
        calls.append(request)
        return httpx.Response(status, json={"models": models})
    def client(**kwargs):
        assert kwargs == {"timeout": 0.5, "follow_redirects": False, "trust_env": False}
        return actual_client(**kwargs, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(providers.httpx, "Client", client)
    result = providers.ollama_availability(providers.settings("ollama-qwen", {}))
    assert result["available"] is available
    assert len(calls) == 1 and calls[0].method == "GET" and calls[0].url.path == "/api/tags"


def test_gemini_lite_single_definition_shared_with_engine():
    """Fusion du 30/11 : gemini-lite vient du moteur de l'équipe, le Studio n'y ajoute que son affichage."""
    profile = providers.CATALOGUE["gemini-lite"]
    assert list(providers.CATALOGUE).count("gemini-lite") == 1
    assert {k: profile[k] for k in FOURNISSEURS["gemini-lite"]} == FOURNISSEURS["gemini-lite"]
    assert profile["label"] == "Google Gemini · Flash-Lite" and profile["console_url"]
    assert providers.settings("gemini-lite", {})["studio_no_redirect"] is True
