import pytest


@pytest.fixture(autouse=True)
def sans_capella(monkeypatch):
    """Aucun test ne lance Capella : l'import automatique (sf5.import_capella) est désactivé, même si .env le
    configure sur la machine."""
    monkeypatch.delenv("CAPELLA_HOME", raising=False)
    monkeypatch.delenv("CAPELLA_WORKSPACE", raising=False)
