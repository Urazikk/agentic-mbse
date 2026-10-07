"""Import automatique dans Capella (SF5) : Capella est simulé (dossier plugins factice, subprocess.run remplacé)."""
import pathlib
import shutil
import subprocess
import pytest
from sf5 import import_capella as ic

VIDE = pathlib.Path("cas/modeles/vide")
EXEMPLE = pathlib.Path("tests/validation_capella_exemple.html")   # rapport réel de Capella 7.1 (28/09)
PLUGINS = ["org.polarsys.capella.core.data.gen_7.1.0.202606231255.jar",
           "org.polarsys.capella.core.sirius.analysis_7.1.0.202606231255.jar",
           "org.polarsys.kitalpha.ad.integration.sirius_7.0.1.202501061415.jar"]


@pytest.fixture
def capella(tmp_path):
    home = tmp_path / "capella"
    (home / "plugins").mkdir(parents=True)
    for p in PLUGINS:
        (home / "plugins" / p).touch()
    return home


@pytest.fixture
def copie(tmp_path):
    dst = tmp_path / "sorties" / "vide"
    shutil.copytree(VIDE, dst)
    return dst / "empty.aird"


def faux_capella(appels, rapport=EXEMPLE, sortie=""):
    """subprocess.run simulé : note la commande et, pour la validation, dépose le rapport HTML."""
    def run(cmd, **kw):
        appels.append(cmd)
        if ic.VALIDATION in cmd:
            ws, sortie_rel = pathlib.Path(cmd[cmd.index("-data") + 1]), cmd[cmd.index("-outputfolder") + 1]
            dossier = ws / sortie_rel.strip("/") / "p" / "empty.aird"
            dossier.mkdir(parents=True)
            shutil.copy(rapport, dossier / "validation-results.html")
        texte = "Migration of 'x' has been successful." if ic.MIGRATION in cmd else sortie
        return subprocess.CompletedProcess(cmd, 0, texte, "")
    return run


def test_lire_validation_rapport_reel():
    erreurs, avert = ic.lire_validation(EXEMPLE)
    assert erreurs == [] and avert == 7


def test_versions(capella, copie):
    assert ic.version_capella(capella) == "7.1.0" and ic.version_modele(copie) == "7.0.0"


def test_import_complet(capella, copie, tmp_path, monkeypatch):
    appels = []
    monkeypatch.setattr(ic.subprocess, "run", faux_capella(appels))
    ws = tmp_path / "ws"
    r = ic.importer(copie, "vide_run1", capella, ws)
    assert r.ok, r.erreurs
    assert r.avertissements == 7
    assert (ws / "vide_run1" / ".project").read_text(encoding="utf-8").count("<name>vide_run1</name>") == 1
    assert "modèle migré de Capella 7.0.0 vers 7.1.0" in r.notes
    assert [c[c.index("-appid") + 1] for c in appels] == [ic.MIGRATION, ic.VALIDATION]   # 7.0 -> 7.1
    assert appels[1][appels[1].index("-input") + 1] == "/vide_run1/empty.aird"


def test_sans_migration_si_meme_version(capella, copie, tmp_path, monkeypatch):
    (capella / "plugins" / PLUGINS[0]).rename(capella / "plugins" / "org.polarsys.capella.core.data.gen_7.0.0.1.jar")
    appels = []
    monkeypatch.setattr(ic.subprocess, "run", faux_capella(appels))
    assert ic.importer(copie, "p", capella, tmp_path / "ws").ok
    assert len(appels) == 1 and "-import" in appels[0]


def test_exigences_sans_addon_requirements(capella, copie, tmp_path, monkeypatch):
    from sf5.export_capella import activer_viewpoints_exigences
    activer_viewpoints_exigences(copie)
    monkeypatch.setattr(ic.subprocess, "run", lambda *a, **k: pytest.fail("Capella ne doit pas être lancé"))
    r = ic.importer(copie, "p", capella, tmp_path / "ws")
    assert not r.ok and "Requirements Viewpoint" in r.erreurs[0]
    addon = capella / "dropins" / "capella-requirements-vp-0.14.0" / "plugins"   # add-on installé en dropins
    addon.mkdir(parents=True)
    (addon / "org.polarsys.capella.vp.requirements_0.14.0.jar").touch()
    monkeypatch.setattr(ic.subprocess, "run", faux_capella([]))
    assert ic.importer(copie, "p2", capella, tmp_path / "ws").ok


def test_erreur_de_validation_remontee(capella, copie, tmp_path, monkeypatch):
    rapport = tmp_path / "r.html"
    rapport.write_text("<table><tr><td>Élément invalide</td><td>Error</td><td>DWF_X</td></tr></table>",
                       encoding="utf-8")
    monkeypatch.setattr(ic.subprocess, "run", faux_capella([], rapport))
    r = ic.importer(copie, "p", capella, tmp_path / "ws")
    assert r.erreurs == ["validation Capella : DWF_X : Élément invalide"]


def test_capella_incomplet(tmp_path, copie):
    r = ic.importer(copie, "p", tmp_path / "capella_vide", tmp_path / "ws")
    assert not r.ok and "extraction du zip incomplète" in r.erreurs[0]


def test_export_du_graphe_importe_si_configure(capella, copie, tmp_path, monkeypatch):
    from orchestration.noeuds import importer_dans_capella
    monkeypatch.setattr(ic.subprocess, "run", faux_capella([]))
    assert importer_dans_capella(copie) == ([], True)   # non configuré : rien
    monkeypatch.setenv("CAPELLA_HOME", str(capella))
    monkeypatch.setenv("CAPELLA_WORKSPACE", str(tmp_path / "ws"))
    ouverts = []
    monkeypatch.setattr(ic, "ouvrir_capella", lambda home, ws: ouverts.append(ws))
    journal, ok = importer_dans_capella(copie)
    assert ok and (tmp_path / "ws" / "vide").is_dir()   # nom du dossier de la copie, unique par run
    assert journal[-2].startswith("SF5 : importé dans Capella") and "0 erreur, 7 avertissement(s)" in journal[-2]
    assert ouverts == [tmp_path / "ws"] and journal[-1].startswith("SF5 : Capella ouvert")
    monkeypatch.setenv("CAPELLA_OUVRIR", "0")
    shutil.rmtree(tmp_path / "ws" / "vide")
    assert importer_dans_capella(copie)[0][-1].startswith("SF5 : importé dans Capella")
    assert len(ouverts) == 1


def test_workspace_verrouille_par_capella_ouvert(capella, copie, tmp_path, monkeypatch):
    monkeypatch.setattr(ic, "workspace_verrouille", lambda ws: True)
    monkeypatch.setattr(ic.subprocess, "run", lambda *a, **k: pytest.fail("Capella ne doit pas être lancé"))
    r = ic.importer(copie, "p", capella, tmp_path / "ws")
    assert not r.ok and "fermer Capella" in r.erreurs[0] and not (tmp_path / "ws" / "p").exists()


def test_workspace_libre(tmp_path):
    (tmp_path / ".metadata").mkdir()
    (tmp_path / ".metadata" / ".lock").touch()
    assert not ic.workspace_verrouille(tmp_path) and not ic.workspace_verrouille(tmp_path / "absent")


def test_relance_apres_installation_de_l_addon(capella, copie, tmp_path, monkeypatch):
    """L'add-on manquant est détecté avant de placer la copie dans le workspace : une fois installé (ici, jar posé
    directement dans dropins, disposition acceptée par Eclipse), la relance sous le même nom aboutit."""
    from sf5.export_capella import activer_viewpoints_exigences
    activer_viewpoints_exigences(copie)
    monkeypatch.setattr(ic.subprocess, "run", lambda *a, **k: pytest.fail("Capella ne doit pas être lancé"))
    assert not ic.importer(copie, "p", capella, tmp_path / "ws").ok
    assert not (tmp_path / "ws" / "p").exists()
    (capella / "dropins").mkdir()
    (capella / "dropins" / "org.polarsys.capella.vp.requirements_0.14.0.jar").touch()
    monkeypatch.setattr(ic.subprocess, "run", faux_capella([]))
    assert ic.importer(copie, "p", capella, tmp_path / "ws").ok


def test_migration_reussie_malgre_une_sortie_bruyante(capella, copie, tmp_path, monkeypatch):
    """Cas réel du 29/09 (Capella fermé) : « workspace utilisé par un Capella ouvert » alors que rien ne tenait le
    workspace. Il suffisait que la sortie contienne « workspace » (le chemin du workspace) et « locked » ou
    « in use » n'importe où, même pour une migration réussie. Une commande réussie n'est plus lue comme un verrou,
    et sa sortie est gardée dans le dossier du run."""
    bruit = ("!MESSAGE Workspace C:\\Users\\oscar\\capella-workspace-70 unlocked after save\n"
             "Preferences stored in user settings\n")
    faux = faux_capella([])

    def run(cmd, **kw):
        res = faux(cmd, **kw)
        return subprocess.CompletedProcess(cmd, 0, bruit + res.stdout, "")
    monkeypatch.setattr(ic.subprocess, "run", run)
    r = ic.importer(copie, "vide_run2", capella, tmp_path / "ws")
    assert r.ok, r.erreurs
    journal = (copie.parent.parent / "capella_migration.log").read_text(encoding="utf-8")
    assert "has been successful" in journal and "code retour : 0" in journal


def test_vrai_verrou_copie_retiree_puis_relance(capella, copie, tmp_path, monkeypatch):
    """Workspace réellement tenu par un autre Capella (non vu par la vérification préalable) : message clair,
    détail enregistré, copie retirée du workspace ; une fois Capella fermé, la relance sous le même nom aboutit."""
    def verrouille(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 13, "Workspace in use or cannot be created, choose a different one.\n",
                                           "")
    monkeypatch.setattr(ic.subprocess, "run", verrouille)
    ws = tmp_path / "ws"
    r = ic.importer(copie, "vide_run3", capella, ws)
    assert not r.ok and ic.VERROU in r.erreurs[0] and "capella_migration.log" in r.erreurs[0]
    assert "copie retirée du workspace" in r.erreurs[0] and not (ws / "vide_run3").exists()
    monkeypatch.setattr(ic.subprocess, "run", faux_capella([]))
    assert ic.importer(copie, "vide_run3", capella, ws).ok


def test_echec_sans_verrou_reste_lisible():
    res = subprocess.CompletedProcess([], 1, "12:00 ERROR Resource not found: /p/p.aird\n", "")
    assert ic._echec(res) == "Resource not found: /p/p.aird"
    assert ic._echec(subprocess.CompletedProcess([], 0, "Workspace locked? no: unlocked\n", "")) is None


def _rapport(tmp_path, nom, erreurs):
    """Rapport de validation Capella minimal : une ligne par erreur (message, niveau, règle)."""
    lignes = "".join(f"<tr><td>{m}</td><td>Error</td><td>{r}</td></tr>" for r, m in erreurs)
    chemin = tmp_path / f"{nom}.html"
    chemin.write_text(f"<table>{lignes}<tr><td>x</td><td>Warning</td><td>W_01</td></tr></table>", encoding="utf-8")
    return chemin


def test_erreurs_du_modele_d_origine_non_comptees(capella, copie, tmp_path, monkeypatch):
    """IFE officiel : 128 erreurs de validation avant tout export (07/10) ; seules celles ajoutées par l'export
    comptent, la validation de l'origine se fait dans un workspace temporaire et n'est faite qu'une fois."""
    origine = _rapport(tmp_path, "origine", [("I_23", "lien mort"), ("I_19", "noms en double")])
    exporte = _rapport(tmp_path, "copie", [("I_23", "lien mort"), ("I_19", "noms en double"),
                                           ("I_19", "noms en double"), ("DWF_DF_03", "chaîne mal formée")])
    appels = []

    def run(cmd, **kw):
        ws = pathlib.Path(cmd[cmd.index("-data") + 1])
        rapport = origine if "validation_origine" in str(ws) else exporte
        return faux_capella(appels, rapport)(cmd, **kw)
    monkeypatch.setattr(ic.subprocess, "run", run)
    ws = tmp_path / "ws"
    modele = VIDE / "empty.aird"
    r = ic.importer(copie, "p", capella, ws, origine=modele)
    assert r.erreurs == ["validation Capella : I_19 : noms en double",
                         "validation Capella : DWF_DF_03 : chaîne mal formée"]
    assert any("2 erreur(s) de validation Capella déjà présente(s)" in n for n in r.notes)
    assert sorted(p.name for p in ws.iterdir()) == ["p"]   # le workspace de l'ingénieur ne garde que la copie
    assert not (tmp_path / "validation_origine" / "ws").exists()   # copie fixture : sorties/vide, run = sorties
    assert (tmp_path / "sorties" / "capella_origine" / "capella_validation.log").exists()
    assert (tmp_path / "sorties" / "capella_validation.log").exists()   # sorties de la copie, non écrasées
    n = len(appels)
    shutil.rmtree(ws / "p")
    assert ic.importer(copie, "p", capella, ws, origine=modele).erreurs == r.erreurs
    assert len(appels) - n == 2   # origine en cache : migration et validation de la copie seulement


def test_sans_erreur_l_origine_n_est_pas_validee(capella, copie, tmp_path, monkeypatch):
    appels = []
    monkeypatch.setattr(ic.subprocess, "run", faux_capella(appels))
    assert ic.importer(copie, "p", capella, tmp_path / "ws", origine=VIDE / "empty.aird").ok
    assert len(appels) == 2 and not (tmp_path / "validation_origine").exists()
