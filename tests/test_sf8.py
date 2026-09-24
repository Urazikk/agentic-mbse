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
