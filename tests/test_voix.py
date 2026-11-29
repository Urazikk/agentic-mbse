"""Dictée vocale de l'interface (interface.voix) : Mistral simulé, aucun appel réseau."""
import io
from types import SimpleNamespace
import pytest
from interface import session, voix


class Reponse:
    def __init__(self, code, donnees=None):
        self.status_code, self._donnees, self.text = code, donnees or {}, str(donnees)

    def json(self):
        return self._donnees


def test_une_phrase_par_ligne_donne_des_exigences_s2():
    dicte = voix.en_lignes("Drone d'inspection de lignes électriques. Le système doit suivre une trajectoire. "
                           "Le système doit détecter un obstacle à plus de 20 m.")
    cas = session.cas_depuis_message(dicte)
    assert cas["scenario"] == "S2" and len(cas["exigences_fournies"]) == 2
    assert cas["besoin"] == "Drone d'inspection de lignes électriques."


def test_transcrire_appelle_voxtral(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "cle")
    appels = []

    def post(url, **kw):
        appels.append((url, kw["data"], kw["headers"]))
        return Reponse(200, {"text": "Le système doit voler. Le système doit atterrir."})
    monkeypatch.setattr(voix.requests, "post", post)
    assert voix.transcrire(b"RIFF") == "Le système doit voler.\nLe système doit atterrir."
    url, data, headers = appels[0]
    assert url.endswith("/audio/transcriptions") and data["model"] == "voxtral-mini-latest"
    assert data["language"] == "fr" and headers["Authorization"] == "Bearer cle"


def test_transcrire_reessaie_sur_429(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "cle")
    monkeypatch.setattr(voix.time, "sleep", lambda s: None)
    reponses = iter([Reponse(429), Reponse(200, {"text": "ok"})])
    monkeypatch.setattr(voix.requests, "post", lambda url, **kw: next(reponses))
    assert voix.transcrire(b"RIFF") == "ok"


@pytest.mark.parametrize("cle, reponse, attendu", [
    (None, None, "MISTRAL_API_KEY absente"),
    ("cle", Reponse(401, {"message": "Unauthorized"}), "HTTP 401"),
    ("cle", Reponse(402, {"detail": {"type": "billing_no_api_budget_configured"}}), "payante à l'usage"),
    ("cle", Reponse(200, {"text": "  "}), "rien n'a été compris"),
])
def test_transcrire_erreurs_lisibles(monkeypatch, cle, reponse, attendu):
    if cle:
        monkeypatch.setenv("MISTRAL_API_KEY", cle)
    else:
        monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.setattr(voix.requests, "post", lambda url, **kw: reponse)
    with pytest.raises(voix.DicteeImpossible, match=attendu):
        voix.transcrire(b"RIFF")


def _saisie(texte="", audio=None):
    return SimpleNamespace(text=texte, audio=io.BytesIO(audio) if audio else None)


def test_lire_saisie_ecrite_dictee_ou_les_deux():
    def dicter(audio):
        return "Le système doit voler."
    assert voix.lire("ok") == ("ok", None) and voix.lire(None) == (None, None)
    assert voix.lire(_saisie("Drone."), dicter) == ("Drone.", None)
    assert voix.lire(_saisie(audio=b"RIFF"), dicter) == ("Le système doit voler.", None)
    assert voix.lire(_saisie("Drone.", b"RIFF"), dicter) == ("Drone.\nLe système doit voler.", None)


def test_lire_saisie_dictee_en_echec_garde_le_texte():
    def echec(audio):
        raise voix.DicteeImpossible("dictée indisponible")
    assert voix.lire(_saisie("Drone.", b"RIFF"), echec) == ("Drone.", "dictée indisponible")
    assert voix.lire(_saisie(audio=b"RIFF"), echec) == (None, "dictée indisponible")


def test_transcription_cas_limites(monkeypatch):
    """429 jusqu'au dernier essai, réponse 200 qui n'est pas du JSON, texte nul : message lisible, pas d'exception
    brute."""
    import requests

    class Reponse:
        def __init__(self, code, corps):
            self.status_code, self._corps, self.text = code, corps, str(corps)

        def json(self):
            if isinstance(self._corps, Exception):
                raise self._corps
            return self._corps
    monkeypatch.setenv("MISTRAL_API_KEY", "x")
    monkeypatch.setattr(voix.time, "sleep", lambda s: None)
    for reponse, attendu in [(Reponse(429, {}), "quota"), (Reponse(200, ValueError("html")), "illisible"),
                             (Reponse(200, {"text": None}), "rien n'a été compris")]:
        monkeypatch.setattr(requests, "post", lambda *a, r=reponse, **k: r)
        with pytest.raises(voix.DicteeImpossible, match=attendu):
            voix.transcrire(b"RIFF")


def test_pas_de_coupure_apres_une_abreviation():
    assert voix.en_lignes("M. Dupont valide. Le système doit voler.") == "M. Dupont valide.\nLe système doit voler."


def test_une_dictee_n_est_jamais_envoyee_directement():
    """Le texte dicté revient dans la zone de saisie pour être relu, corrigé ou complété ; seul un message tapé
    (ou relu puis envoyé par Entrée) part tel quel. Transcription en échec : le texte tapé revient dans la zone."""
    def dicter(audio):
        return "Le système doit détecter un mouvement."

    def echec(audio):
        raise voix.DicteeImpossible("quota Mistral atteint")
    assert voix.depouiller("ok") == ("ok", None, None)
    assert voix.depouiller(_saisie("Drone.")) == ("Drone.", None, None)
    assert voix.depouiller(_saisie(audio=b"RIFF"), dicter) == (None, "Le système doit détecter un mouvement.", None)
    assert voix.depouiller(_saisie("Drone.", b"RIFF"), dicter) == (
        None, "Drone.\nLe système doit détecter un mouvement.", None)
    assert voix.depouiller(_saisie("Drone.", b"RIFF"), echec) == (None, "Drone.", "quota Mistral atteint")
    assert voix.depouiller(_saisie(audio=b"RIFF"), echec) == (None, None, "quota Mistral atteint")
    assert voix.depouiller(None) == (None, None, None)
