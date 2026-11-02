import pytest


@pytest.fixture(autouse=True)
def sans_capella(monkeypatch):
    """Aucun test ne lance Capella : l'import automatique (sf5.import_capella) est désactivé, même si .env le
    configure sur la machine."""
    monkeypatch.delenv("CAPELLA_HOME", raising=False)
    monkeypatch.delenv("CAPELLA_WORKSPACE", raising=False)


@pytest.fixture(autouse=True)
def quota_isole(monkeypatch, tmp_path_factory):
    """SF7 : le suivi de l'offre du LLM (orchestration.quota) écrit dans un dossier temporaire, jamais dans
    sorties/quota.json du poste ; LIMITE_TOKENS_MOIS du .env local ignorée."""
    from orchestration import quota
    monkeypatch.setattr(quota, "FICHIER", tmp_path_factory.mktemp("quota") / "quota.json")
    monkeypatch.setattr(quota, "DERNIERES", {})
    monkeypatch.delenv("LIMITE_TOKENS_MOIS", raising=False)
