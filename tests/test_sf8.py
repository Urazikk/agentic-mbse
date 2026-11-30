import httpx
import pytest
from sf8 import diagnostic


def test_python_et_paquets():
    assert diagnostic.verifier_python()[0]
    assert all(ok for ok, _ in diagnostic.verifier_paquets())


def test_sans_cle_avertit_sans_bloquer(monkeypatch, tmp_path, capsys):
    for cle in ("MISTRAL_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(cle, raising=False)
    monkeypatch.setattr(diagnostic, "RACINE", tmp_path)
    monkeypatch.setattr("sys.argv", ["diagnostic"])
    with pytest.raises(SystemExit) as fin:
        diagnostic.main()
    assert fin.value.code == 0 and "[!!] aucune clé API" in capsys.readouterr().out


def test_cle_trouvee(monkeypatch, tmp_path):
    monkeypatch.setattr(diagnostic, "RACINE", tmp_path)
    monkeypatch.setenv("MISTRAL_API_KEY", "x")
    ok, msg = diagnostic.verifier_cles()
    assert ok and "mistral-small" in msg


def test_resume_ci(tmp_path, monkeypatch):
    from sf8.resume_ci import resume
    run = tmp_path / "sorties" / "abc"
    run.mkdir(parents=True)
    (run / "specification.md").write_text("# Spécification système\n", encoding="utf-8")
    (run / "evaluation.json").write_text('{"fonctions": {"rappel": 1.0, "precision": 0.5, "f1": 0.67}}',
                                         encoding="utf-8")
    journal = tmp_path / "journal.txt"
    journal.write_text("SF1 : scénario S2\nStatut : exporte\n", encoding="utf-8")
    monkeypatch.setenv("CAS", "drone_s2_provisoire")
    texte = resume(tmp_path / "sorties", journal)
    assert "**Statut : exporte**" in texte and "| fonctions | 1.0 | 0.5 | 0.67 |" in texte
    assert "# Spécification système" in texte


def test_lister_modeles(monkeypatch):
    """--modeles : signale si le modèle configuré a disparu chez le fournisseur."""
    class Reponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"id": "models/gemini-3.8-flash"}, {"id": "gemini-autre"}]}
    monkeypatch.setenv("GEMINI_API_KEY", "cle-test")
    monkeypatch.setattr("requests.get", lambda *a, **k: Reponse())
    ok, msg = diagnostic.lister_modeles("gemini-flash")
    assert ok and "gemini-autre" in msg
    from benchmark.fournisseurs import FOURNISSEURS
    monkeypatch.setitem(FOURNISSEURS, "gemini-flash",
                        {"url": "u", "cle": "GEMINI_API_KEY", "modele": "gemini-2.5-flash"})
    ok, msg = diagnostic.lister_modeles("gemini-flash")
    assert not ok and "ABSENT" in msg


def test_lister_modeles_plateforme_seule(monkeypatch):
    class Reponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"id": "openai/gpt-oss-20b"}, {"id": "qwen/qwen3.8-27b"}]}
    monkeypatch.setenv("GROQ_API_KEY", "cle-test")
    monkeypatch.setattr("requests.get", lambda *a, **k: Reponse())
    ok, msg = diagnostic.lister_modeles("groq")
    assert ok and "2 modèles" in msg and "qwen/qwen3.8-27b" in msg


def test_lister_modeles_catalogue_github(monkeypatch):
    """Le catalogue GitHub Models renvoie une liste directe, pas {"data": [...]}."""
    class Reponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"id": "openai/gpt-4.1-mini"}, {"id": "mistral-ai/mistral-small"}]
    urls = []
    monkeypatch.setenv("GITHUB_TOKEN", "jeton-test")
    monkeypatch.setattr("requests.get", lambda url, **k: urls.append(url) or Reponse())
    ok, msg = diagnostic.lister_modeles("github")
    assert ok and "openai/gpt-4.1-mini" in msg and urls == ["https://models.github.ai/catalog/models"]


def _capella(tmp_path, version="7.0.1", plugins=600, jre=True, addon=True, sources=False):
    home = tmp_path / "capella"
    (home / "plugins").mkdir(parents=True)
    (home / "capellac.exe").touch()
    (home / "capella").touch()
    if jre:
        (home / "jre").mkdir()
    for i in range(plugins):
        (home / "plugins" / f"p{i}_1.0.jar").touch()
    (home / "plugins" / f"org.polarsys.capella.core.data.gen_{version}.1.jar").touch()
    if addon:
        d = home / "dropins" / "Requirements" / "eclipse" / "plugins"
        d.mkdir(parents=True)
        (d / "org.polarsys.capella.vp.requirements_0.14.0.1.jar").touch()
    if sources:
        (home / "dropins" / "capella-requirements-vp-0.14.0").mkdir(parents=True)
        (home / "dropins" / "capella-requirements-vp-0.14.0" / "pom.xml").touch()
    return home


def _configurer(monkeypatch, tmp_path, home):
    monkeypatch.setenv("CAPELLA_HOME", str(home))
    monkeypatch.setenv("CAPELLA_WORKSPACE", str(tmp_path / "ws"))


def test_capella_non_configure_avertit():
    (ok, msg), = diagnostic.verifier_capella()
    assert not ok and msg.startswith(diagnostic.AVERTISSEMENTS)


def test_capella_pret(monkeypatch, tmp_path):
    _configurer(monkeypatch, tmp_path, _capella(tmp_path))
    res = diagnostic.verifier_capella()
    assert all(ok for ok, _ in res) and "Capella 7.0.1" in res[0][1], res


@pytest.mark.parametrize("options, attendu", [
    ({"plugins": 3, "jre": False}, "installation incomplète"),
    ({"version": "7.1.0"}, "7.1.0 au lieu de 7.0"),
    ({"addon": False, "sources": True}, "sources de l'add-on"),
    ({"addon": False}, "Requirements Viewpoint absent"),
])
def test_capella_problemes_signales_sans_bloquer(monkeypatch, tmp_path, options, attendu):
    _configurer(monkeypatch, tmp_path, _capella(tmp_path, **options))
    problemes = [msg for ok, msg in diagnostic.verifier_capella() if not ok]
    assert any(attendu in m for m in problemes), problemes
    assert all(m.startswith(diagnostic.AVERTISSEMENTS) for m in problemes)


class _CorpsLent(httpx.SyncByteStream):
    """Corps qui n'arrive pas : en-têtes 200 reçus, puis délai dépassé (Gemini gratuit, 29/11)."""
    def __iter__(self):
        raise httpx.ReadTimeout("corps non reçu")


def test_appel_test_une_seule_tentative_et_reponse_lente_expliquee(monkeypatch):
    """29/11 : « gemini-flash : Request timed out » sans dire que Gemini avait répondu 200, après jusqu'à 7
    tentatives comptées dans le quota du jour. Un seul appel, et le message distingue un modèle lent d'un réseau."""
    from sf8 import diagnostic
    monkeypatch.setenv("GEMINI_API_KEY", "cle-test")
    requetes = []

    def lent(req):
        requetes.append(req)
        return httpx.Response(200, headers={"content-type": "application/json"}, stream=_CorpsLent())
    ok, message = diagnostic.appel_test("gemini-flash", http_client=httpx.Client(transport=httpx.MockTransport(lent)))
    assert not ok and len(requetes) == 1
    assert "réponse HTTP 200" in message and "modèle lent" in message

    def muet(req):
        raise httpx.ConnectTimeout("injoignable")
    ok, message = diagnostic.appel_test("gemini-flash", http_client=httpx.Client(transport=httpx.MockTransport(muet)))
    assert not ok and "aucune réponse du fournisseur" in message


def test_cle_acceptee_mais_modele_lent_enregistree(tmp_path, monkeypatch):
    from interface import cle_api
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.delenv("GEMINI_API_KEY")   # rétablie à la fin du test (enregistrer() la définit)
    lent = "gemini-flash : APITimeoutError : Request timed out. (après 120 s ; réponse HTTP 200 reçue en 0.9 s : ...)"
    ok, message = cle_api.enregistrer("AbCdEfGh0123456789IjKl", "gemini", env=tmp_path / ".env",
                                      appel=lambda m: (False, lent))
    assert ok and "modèle lent" in message
    assert "GEMINI_API_KEY=AbCdEfGh0123456789IjKl" in (tmp_path / ".env").read_text(encoding="utf-8")
