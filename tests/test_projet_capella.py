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


# Vrais projets Capella (modèles de py-capellambse, tests/donnees/capella) : SA déjà remplie, diagrammes, noms avec
# espaces, projet lié à une bibliothèque. Faux agent qui garde tout l'existant et ajoute une fonction, un échange et
# une exigence, comme le ferait un LLM qui complète le modèle.
MODELES_TEST = pathlib.Path(__file__).resolve().parent / "donnees" / "capella"


def _completer(etat) -> dict:
    """Réponses du faux LLM : le modèle importé tel quel (sans uuid, que le code réinjecte), plus un ajout."""
    d = json.loads(etat.model_dump_json(exclude={"journal", "decisions", "iteration"}))
    for cle in ("capacites", "fonctions", "echanges", "chaines", "exigences", "contraintes"):
        for e in d.get(cle, []):
            e.pop("uuid_capella", None)
            e.pop("source", None)
    feuille = next(f["id"] for f in d["fonctions"] if f.get("allouee_a", "Systeme") == "Systeme"
                   and not any(g.get("parent") == f["id"] for g in d["fonctions"]))
    d["fonctions"].append({"id": "FCT-901", "nom": "Surveiller l'état du système", "allouee_a": "Systeme"})
    d["echanges"].append({"id": "EXC-901", "nom": "État surveillé", "source_fct": feuille, "cible_fct": "FCT-901"})
    sa = {k: d[k] for k in ("capacites", "fonctions", "echanges", "chaines")} | {"titre": "Essai"}
    exigences = {"exigences": d["exigences"] + [{"id": "REQ-901", "nom": "Surveillance",
                                                 "texte": "Le système doit surveiller son état."}],
                 "liens": d["liens"] + [{"exigence": "REQ-901", "fonction": "FCT-901"}],
                 "contraintes": d["contraintes"]}
    return {"SA": [sa], "EXIGENCES": [exigences]}


def _deposer_reel(tmp_path, nom: str, en_zip: bool):
    dossier = MODELES_TEST / nom
    modele = [f for f in sorted(dossier.iterdir()) if f.suffix in (".aird", ".capella", ".afm")]
    if en_zip:   # zip du dossier tel que l'ingénieur le fait, fichiers .license compris
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w") as z:
            for f in sorted(dossier.iterdir()):
                z.write(f, f"{dossier.name}/{f.name}")
        fichiers = [Fichier(f"{nom}.zip", tampon.getvalue())]
    else:        # .aird, .capella et .afm déposés un par un : aucun .project
        fichiers = [Fichier(f.name, f.read_bytes()) for f in modele]
    projet, erreur = document.lire_projet(deposer(*fichiers), session.dossier_projet(tmp_path))
    assert erreur is None
    return projet


@pytest.mark.parametrize("en_zip", [True, False], ids=["zip", "trois_fichiers"])
def test_projet_reel_complete_sans_rien_perdre(tmp_path, monkeypatch, en_zip):
    """Model Test 7.0 (SA remplie, 34 diagrammes) : l'export reprend l'existant sans doublon ni perte, garde les
    diagrammes, ajoute le nouvel élément ; la copie passe la vérification (dont un .project de nature Capella, créé
    si le projet a été déposé sans) ; le projet déposé et le modèle de test sont intacts."""
    capellambse = pytest.importorskip("capellambse")
    from orchestration.noeuds import importer_modele
    from sf5 import verification
    avant_test = _empreintes(MODELES_TEST)
    projet = _deposer_reel(tmp_path, "test7_0", en_zip)
    aird = pathlib.Path(projet["aird"])
    avant = _empreintes(aird.parent)
    reponses = tmp_path / "reponses.json"
    reponses.write_text(json.dumps(_completer(importer_modele(str(aird))), ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(session, "reponses_par_defaut", lambda *a, **k: reponses)
    run_id = session.lancer(session.cas_depuis_projet(str(aird), projet["projet"]), "faux", modele=str(aird),
                            sortie=tmp_path)
    assert session.lire(run_id, tmp_path)["en_pause"]
    session.decider(run_id, "accord", sortie=tmp_path)
    r = session.lire(run_id, tmp_path)
    assert r["statut"] == "exporte", r["journal"]
    copie = pathlib.Path(next(f for f in r["fichiers"] if f.endswith(".aird")))
    assert verification.verifier(copie, origine=aird) == []
    assert "org.polarsys.capella.project.nature" in (copie.parent / ".project").read_text(encoding="utf-8")
    origine, sortie = capellambse.MelodyModel(str(aird)), capellambse.MelodyModel(str(copie))
    avant_fct = {f.uuid for f in origine.sa.all_functions}
    apres_fct = {f.uuid: f.name for f in sortie.sa.all_functions}
    assert avant_fct <= set(apres_fct) and "Surveiller l'état du système" in apres_fct.values()
    assert len(apres_fct) == len(avant_fct) + 1   # aucun doublon de l'existant
    assert len(sortie.diagrams) == len(origine.diagrams) == 34
    assert _empreintes(aird.parent) == avant and _empreintes(MODELES_TEST) == avant_test


def test_projet_lie_a_une_bibliotheque_refuse_clairement(tmp_path):
    """Projet qui utilise une bibliothèque Capella (autre projet, non déposé) : arrêt avec une raison lisible, rien
    d'écrit."""
    pytest.importorskip("capellambse")
    projet = _deposer_reel(tmp_path, "library_project", en_zip=False)
    run_id = session.lancer(session.cas_depuis_projet(projet["aird"], projet["projet"]), "faux",
                            modele=projet["aird"], sortie=tmp_path)
    r = session.lire(run_id, tmp_path)
    assert r["statut"] == "echec" and not r["fichiers"]
    assert "utilise la bibliothèque Capella « Library Test »" in r["journal"][-1]
    assert "Error" not in r["journal"][-1]


def test_project_de_la_copie_toujours_importable(tmp_path):
    """.project créé s'il manque, nature Capella ajoutée si absente, nom échappé pour le XML."""
    from sf5.export_capella import renommer_projet
    renommer_projet(tmp_path, "Essai & co")
    texte = (tmp_path / ".project").read_text(encoding="utf-8")
    assert "<name>Essai &amp; co</name>" in texte and "org.polarsys.capella.project.nature" in texte
    (tmp_path / ".project").write_text("<projectDescription><name>x</name><natures>\n</natures></projectDescription>",
                                       encoding="utf-8")
    renommer_projet(tmp_path, "y")
    texte = (tmp_path / ".project").read_text(encoding="utf-8")
    assert "<name>y</name>" in texte and texte.count("org.polarsys.capella.project.nature") == 1
    (tmp_path / ".project").write_text("<projectDescription><name>x</name></projectDescription>", encoding="utf-8")
    renommer_projet(tmp_path, "z")
    assert "<natures>" in (tmp_path / ".project").read_text(encoding="utf-8")


def test_supprimer_efface_le_projet_depose(tmp_path):
    """Audit du 08/11 : supprimer une analyse efface aussi la copie du projet Capella déposé pour elle (modèle de
    l'ingénieur), sauf tant qu'une autre analyse s'en sert."""
    projet, _ = document.lire_projet(deposer(Fichier("vide.zip", zip_vide())), session.dossier_projet(tmp_path))
    depose = pathlib.Path(projet["aird"]).parents[1]
    cas = session.cas_depuis_projet(projet["aird"], projet["projet"])
    premier = session.lancer(cas, "faux", modele=projet["aird"], sortie=tmp_path)
    second = session.lancer(cas, "faux", modele=projet["aird"], sortie=tmp_path)
    autre = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    session.supprimer(premier, tmp_path)
    assert depose.is_dir()   # encore utilisé par la seconde analyse
    session.supprimer(second, tmp_path)
    assert not depose.exists() and (tmp_path / "projets").is_dir()
    assert session.etat_run(autre, tmp_path) == "en_pause"   # les autres analyses ne sont pas touchées
