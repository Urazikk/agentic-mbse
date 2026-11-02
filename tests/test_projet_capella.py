"""SF4 : projet Capella déposé dans l'interface (scénario S3) : zip ou fichiers .aird, .capella, .afm, avec le
modèle vide du dépôt (zippé dans le test) et le faux LLM. Le projet déposé n'est jamais modifié : l'export en écrit
une copie."""
import hashlib
import io
import json
import pathlib
import zipfile
from types import SimpleNamespace
import pytest
from interface import document, session

VIDE = pathlib.Path(__file__).resolve().parent.parent / "cas" / "modeles" / "vide"


class Fichier:
    """Fichier déposé, comme st.chat_input le rend (UploadedFile : name, getvalue)."""

    def __init__(self, name: str, donnees: bytes):
        self.name, self._donnees = name, donnees

    def getvalue(self) -> bytes:
        return self._donnees


def zip_vide(membres: dict[str, bytes] | None = None, sans: tuple[str, ...] = ()) -> bytes:
    """Zip du dossier du modèle vide (« vide/empty.aird »...), comme l'ingénieur zippe son projet."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(VIDE.iterdir()):
            if f.is_file() and f.name not in sans:
                z.write(f, f"vide/{f.name}")
        for nom, donnees in (membres or {}).items():
            z.writestr(nom, donnees)
    return tampon.getvalue()


def deposer(*fichiers: Fichier, texte: str = ""):
    return SimpleNamespace(text=texte, files=list(fichiers))


def test_zip_du_projet_recopie_sous_sorties(tmp_path):
    destination = session.dossier_projet(tmp_path)
    assert destination.parent == tmp_path / "projets"
    saisie = deposer(Fichier("vide.zip", zip_vide({"__MACOSX/vide/._empty.aird": b"x"})))
    assert document.est_projet(saisie) and not document.est_projet("texte")
    projet, erreur = document.lire_projet(saisie, destination)
    assert erreur is None
    aird = pathlib.Path(projet["aird"])
    assert aird == destination / "vide" / "empty.aird" and aird.with_suffix(".capella").is_file()
    assert projet["projet"] == "empty" and projet["noms"] == ["vide.zip"]   # nom lu dans le .project
    assert not (destination / "__MACOSX").exists()


def test_fichiers_deposes_ensemble(tmp_path):
    fichiers = [Fichier(f"empty{ext}", (VIDE / f"empty{ext}").read_bytes()) for ext in (".aird", ".capella", ".afm")]
    projet, erreur = document.lire_projet(deposer(*fichiers, texte="Compléter le parking"), tmp_path / "projet")
    assert erreur is None and projet["tape"] == "Compléter le parking"
    assert projet["projet"] == "empty"   # sans .project : nom du .aird
    assert pathlib.Path(projet["aird"]) == tmp_path / "projet" / "empty.aird"


@pytest.mark.parametrize("sans, manque", [(("empty.afm",), "empty.afm"), (("empty.capella",), "empty.capella"),
                                          (("empty.capella", "empty.afm"), "empty.capella et empty.afm")])
def test_projet_incomplet_refuse_clairement(tmp_path, sans, manque):
    destination = tmp_path / "projet"
    projet, erreur = document.lire_projet(deposer(Fichier("vide.zip", zip_vide(sans=sans))), destination)
    assert projet is None and f"il manque {manque} à côté de empty.aird" in erreur
    assert not destination.exists()   # dossier de travail retiré


def test_aird_seul_refuse(tmp_path):
    projet, erreur = document.lire_projet(deposer(Fichier("empty.aird", (VIDE / "empty.aird").read_bytes())),
                                          tmp_path / "projet")
    assert projet is None and "projet Capella incomplet" in erreur


@pytest.mark.parametrize("chemin", ["../evade.txt", "vide/../../evade.txt", "/tmp/evade.txt", "C:/evade.txt",
                                    "..\\evade.txt"])
def test_zip_ne_sort_jamais_du_dossier(tmp_path, chemin):
    destination = tmp_path / "travail" / "projet"
    projet, erreur = document.lire_projet(deposer(Fichier("vide.zip", zip_vide({chemin: b"pirate"}))), destination)
    assert projet is None and "sort du dossier du projet" in erreur
    assert not destination.exists() and not (tmp_path / "travail" / "evade.txt").exists()
    assert not (tmp_path / "evade.txt").exists()


def test_zip_trop_gros_refuse(tmp_path, monkeypatch):
    monkeypatch.setattr(document, "TAILLE_MAX_PROJET_MO", 1)
    gros = zip_vide({"vide/images/gros.bin": b"\0" * (2 * 1024 * 1024)})   # 2 Mo, quelques Ko une fois compressé
    projet, erreur = document.lire_projet(deposer(Fichier("vide.zip", gros)), tmp_path / "projet")
    assert projet is None and "plus de 1 Mo une fois décompressé" in erreur and not (tmp_path / "projet").exists()


@pytest.mark.parametrize("fichiers, attendu", [
    ([Fichier("vide.zip", b"pas un zip")], "zip illisible"),
    ([Fichier("vide.zip", zip_vide()), Fichier("besoin.pdf", b"%PDF")], "se dépose seul"),
    ([Fichier("vide.zip", zip_vide()), Fichier("autre.zip", zip_vide())], "zip du projet seul"),
    ([Fichier("a.zip", zip_vide({"autre/empty.aird": b"<x/>"}))], "plusieurs fichiers .aird"),
    ([Fichier("a.zip", zip_vide(sans=("empty.aird",)))], "aucun fichier .aird"),
])
def test_depots_refuses(tmp_path, fichiers, attendu):
    projet, erreur = document.lire_projet(deposer(*fichiers), tmp_path / "projet")
    assert projet is None and attendu in erreur


def test_cas_s3_depuis_le_projet():
    cas = session.cas_depuis_projet("/sorties/projets/x/empty.aird", "Parking")
    assert cas["scenario"] == "S3" and cas["modele_entree"] == "/sorties/projets/x/empty.aird"
    assert cas["besoin"].startswith("Parking : compléter l'analyse système (SA)")
    assert session.cas_depuis_projet("p.aird", "Parking", "  Ajouter la réservation  ")["besoin"] == \
        "Ajouter la réservation"
    assert session.resumer(cas) == "modèle Capella à compléter, scénario S3"


def _empreintes(dossier: pathlib.Path) -> dict[str, str]:
    return {str(f.relative_to(dossier)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(dossier.rglob("*")) if f.is_file()}


def test_s3_sur_le_projet_depose_exporte_une_copie(tmp_path):
    """Le projet déposé est l'entrée S3 et le modèle de sortie : l'export écrit une copie dans le dossier du run,
    le projet déposé reste intact (et le modèle de cas/ aussi), sans import direct."""
    pytest.importorskip("capellambse")
    avant_cas = _empreintes(VIDE)
    projet, _ = document.lire_projet(deposer(Fichier("vide.zip", zip_vide())), session.dossier_projet(tmp_path))
    depose = pathlib.Path(projet["aird"]).parent
    avant = _empreintes(depose)
    run_id = session.lancer(session.cas_depuis_projet(projet["aird"], projet["projet"]), "faux",
                            modele=projet["aird"], sortie=tmp_path)
    meta = json.loads((tmp_path / "reprise" / f"{run_id}.json").read_text(encoding="utf-8"))
    assert meta["modele"] == projet["aird"] and meta["en_place"] is False
    r = session.lire(run_id, tmp_path)
    assert r["en_pause"] and r["journal"][0].startswith("SF1 : scénario S3")
    session.decider(run_id, "accord", sortie=tmp_path)
    r = session.lire(run_id, tmp_path)
    assert r["statut"] == "exporte"
    aird = pathlib.Path(next(f for f in r["fichiers"] if f.endswith(".aird")))
    assert aird.is_relative_to(tmp_path / run_id) and aird.name.startswith("empty_")
    assert _empreintes(depose) == avant and _empreintes(VIDE) == avant_cas


def test_application_projet_depose(tmp_path, monkeypatch):
    """Dans l'application : le zip déposé lance S3 aussitôt sur ce projet, la réponse dit qu'une copie sera écrite ;
    « ok » exporte la copie. Un projet incomplet est refusé avec un message lisible, sans run."""
    pytest.importorskip("capellambse")
    from streamlit.testing.v1 import AppTest
    depots = {"<projet>": deposer(Fichier("vide.zip", zip_vide())),
              "<incomplet>": deposer(Fichier("vide.zip", zip_vide(sans=("empty.capella",))))}
    vrai_est, vrai_lire = document.est_projet, document.lire_projet
    monkeypatch.setattr(document, "est_projet", lambda s: getattr(s, "text", s) in depots or vrai_est(s))
    monkeypatch.setattr(document, "lire_projet", lambda s, d: vrai_lire(depots.get(getattr(s, "text", s), s), d))
    monkeypatch.chdir(pathlib.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(session, "SORTIE", tmp_path)
    at = AppTest.from_file("../interface/app.py", default_timeout=120).run()
    at.selectbox(key="llm").set_value("faux").run()
    at.chat_input[0].set_value("<incomplet>").run()
    assert not at.exception
    assert any("Projet non lu : projet Capella incomplet : il manque empty.capella" in e.value for e in at.error)
    assert not (tmp_path / "reprise").exists()
    at.chat_input[0].set_value("<projet>").run()
    assert not at.exception
    envoye = next(m for m in at.chat_message if m.name == "user")
    assert any("vide.zip" in c.value for c in envoye.caption)
    reponse = at.chat_message[-1].markdown[0].value
    assert "J'ai reçu le projet Capella « empty » : modèle Capella à compléter, scénario S3" in reponse
    # faux LLM : il rejoue le cas IFE, sans rapport avec le projet déposé, et le dit
    assert "Mode démonstration" in reponse and "ife_s3" in reponse
    run_id = at.session_state["run_id"]
    meta = json.loads((tmp_path / "reprise" / f"{run_id}.json").read_text(encoding="utf-8"))
    assert pathlib.Path(meta["modele"]).is_relative_to(tmp_path / "projets") and meta["en_place"] is False
    at.chat_input[0].set_value("ok").run()
    assert not at.exception
    assert session.lire(run_id, tmp_path)["statut"] == "exporte"
    # bulle d'export : phrase claire, chemin complet seulement dans un dépliant
    assert any(s.value.startswith("Modèle validé et exporté. Téléchargez la copie Capella") for s in at.success)
    assert any(e.label == "Emplacement des fichiers sur ce poste" for e in at.expander)
    assert not any(str(tmp_path) in m.value for m in at.markdown)
