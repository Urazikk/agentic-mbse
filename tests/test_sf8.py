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
