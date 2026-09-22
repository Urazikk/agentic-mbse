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
