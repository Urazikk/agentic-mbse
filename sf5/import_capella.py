"""SF5 : import automatique de la copie exportée dans le workspace Capella de l'ingénieur (consigne du tuteur du 28/09).

Capella n'a pas d'API REST : on passe par sa ligne de commande (capellac.exe, application
org.polarsys.capella.core.commandline.core), sans ouvrir de fenêtre :
  1. la copie (déjà écrite par sf5.export_capella, jamais le modèle d'origine) est déplacée dans le workspace
     et devient un projet Eclipse (.project, nature Capella) ;
  2. import dans le workspace (-import), migration si la version de Capella diffère de celle du modèle ;
  3. validation Capella du modèle (règles de Capella) : rapport HTML, erreurs et avertissements comptés.
L'ingénieur ouvre ensuite Capella sur ce workspace : le projet est déjà dans l'explorateur.
Capella doit être fermé pendant l'import (le workspace est verrouillé par une instance ouverte).
La sortie de chaque commande Capella est gardée dans le dossier du run (capella_migration.log,
capella_validation.log). Si l'import n'a pas eu lieu (migration en échec, workspace verrouillé), la copie est
retirée du workspace : l'import peut être relancé (interface : « Réessayer l'import dans Capella »).
Configuration (.env) : CAPELLA_HOME (dossier de capellac.exe) et CAPELLA_WORKSPACE.
Usage : python -m sf5.import_capella dossier_copie nom_projet
"""
from __future__ import annotations
import collections
import hashlib
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

APPLICATION = "org.polarsys.capella.core.commandline.core"
MIGRATION = "org.polarsys.capella.migration"
VALIDATION = "org.polarsys.capella.core.validation.commandline"
PLUGIN_VERSION = "org.polarsys.capella.core.data.gen"
PLUGIN_EXIGENCES = "org.polarsys.capella.vp.requirements"
DUREE_MAX = 600   # secondes par commande Capella
PROJET = """<?xml version="1.0" encoding="UTF-8"?>
<projectDescription>
	<name>{nom}</name>
	<comment>Exporté par Agentic MBSE</comment>
	<projects>
	</projects>
	<buildSpec>
	</buildSpec>
	<natures>
		<nature>org.polarsys.capella.project.nature</nature>
	</natures>
</projectDescription>
"""


PREFIXE_VALIDATION = "validation Capella : "


@dataclass
class RapportImport:
    projet: str                                          # dossier du projet dans le workspace
    erreurs: list[str] = field(default_factory=list)     # import impossible ou erreurs de validation Capella
                                                         # (sans celles déjà présentes dans le modèle d'origine)
    avertissements: int = 0                              # avertissements de la validation Capella
    notes: list[str] = field(default_factory=list)       # migration
    rapport_validation: str | None = None
    regles_ignorees: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.erreurs


def configuration() -> tuple[pathlib.Path, pathlib.Path] | None:
    """(CAPELLA_HOME, CAPELLA_WORKSPACE) si les deux sont définis, sinon None (import automatique désactivé)."""
    home, ws = os.getenv("CAPELLA_HOME"), os.getenv("CAPELLA_WORKSPACE")
    return (pathlib.Path(home), pathlib.Path(ws)) if home and ws else None


def dossier_eclipse(home: pathlib.Path) -> pathlib.Path:
    """Accepte une installation classique ou le bundle officiel macOS."""
    home = pathlib.Path(home)
    if (home / "Contents" / "Eclipse").is_dir():
        return home / "Contents" / "Eclipse"
    if home.name == "MacOS" and (home.parent / "Eclipse").is_dir():
        return home.parent / "Eclipse"
    return home


def executable(home: pathlib.Path, console: bool = True) -> pathlib.Path:
    """Le binaire Mac et les plugins se trouvent dans deux dossiers distincts."""
    eclipse = dossier_eclipse(home)
    mac = eclipse.parent / "MacOS" / "capella"
    if eclipse.name == "Eclipse" and mac.is_file():
        return mac
    return eclipse / (("capellac.exe" if console else "capella.exe") if os.name == "nt" else "capella")


def java_embarque(home: pathlib.Path) -> pathlib.Path:
    eclipse = dossier_eclipse(home)
    if eclipse.name == "Eclipse" and (eclipse.parent / "jre").is_dir():
        return eclipse.parent / "jre"
    return eclipse / "jre"


def plugins(home: pathlib.Path) -> set[str]:
    """Identifiants des plugins installés (nom de fichier ou dossier sans « _version »), add-ons des dropins compris
    (dropins/<add-on>/plugins, dropins/<add-on>/eclipse/plugins, ou les jars posés directement dans dropins)."""
    home = dossier_eclipse(home)
    if not (home / "plugins").is_dir():
        return set()
    dropins = home / "dropins"
    dossiers = [home / "plugins", *([dropins] if dropins.is_dir() else []), *dropins.glob("*/plugins"),
                *dropins.glob("*/eclipse/plugins")]
    return {p.name.split("_", 1)[0] for d in dossiers for p in d.iterdir()}


def version_capella(home: pathlib.Path) -> str | None:
    home = dossier_eclipse(home)
    for p in (home / "plugins").glob(f"{PLUGIN_VERSION}_*"):
        m = re.match(rf"{re.escape(PLUGIN_VERSION)}_(\d+\.\d+\.\d+)", p.name)
        if m:
            return m.group(1)
    return None


def version_modele(aird: pathlib.Path) -> str | None:
    m = re.search(r"Capella_Version_(\d+\.\d+\.\d+)", aird.with_suffix(".capella").read_text(encoding="utf-8")[:500])
    return m.group(1) if m else None


def workspace_verrouille(workspace: pathlib.Path) -> bool:
    """Vrai si un Capella ouvert tient le verrou du workspace (.metadata/.lock)."""
    verrou = workspace / ".metadata" / ".lock"
    if not verrou.is_file():
        return False
    try:
        with open(verrou, "r+b") as f:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.lockf(f, fcntl.LOCK_UN)
    except OSError:
        return True
    return False


def preparer_projet(copie: pathlib.Path, workspace: pathlib.Path, nom: str) -> pathlib.Path:
    """Déplace la copie exportée dans le workspace sous le nom du projet et y écrit le .project."""
    cible = workspace / nom
    if cible.exists():
        raise FileExistsError(f"le projet {cible} existe déjà dans le workspace : il a peut-être déjà été importé "
                              "(ouvrir Capella sur ce workspace) ; sinon, supprimer ce dossier puis réessayer")
    workspace.mkdir(parents=True, exist_ok=True)
    shutil.copytree(copie, cible)
    (cible / ".project").write_text(PROJET.format(nom=html.escape(nom)), encoding="utf-8")
    return cible


def lancer(home: pathlib.Path, workspace: pathlib.Path, appid: str, *args: str) -> subprocess.CompletedProcess:
    """Une commande Capella sans fenêtre. Chemins du workspace en « /projet/... » (relatifs au workspace)."""
    cmd = [str(executable(home)), "-nosplash", "-consolelog",
           "-application", APPLICATION, "-appid", appid, "-data", str(workspace), *args]
    sans_fenetre = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}   # pas de console
    # check=False : le code de retour et la sortie sont analysés par _echec, avec un message lisible
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **sans_fenetre,
                          timeout=DUREE_MAX, check=False)


VERROU = ("workspace utilisé par un autre Capella (fenêtre ouverte, ou import précédent pas terminé : processus "
          "capella.exe ou capellac.exe dans le gestionnaire des tâches) : le fermer puis réessayer l'import")
# Tournures d'Eclipse quand un autre Capella tient le workspace, sur la même ligne que « workspace ». Avant, il
# suffisait que la sortie contienne « workspace » (presque toujours : c'est dans le chemin du workspace) et
# « locked » ou « in use » n'importe où (« unlocked », « in user » comptaient aussi), même pour une commande réussie.
_VERROU = re.compile(r"workspace.{0,120}\b(?:in use|locked|already being used|cannot be locked)\b"
                     r"|\b(?:in use|locked)\b.{0,120}workspace", re.IGNORECASE)


def _echec(res: subprocess.CompletedProcess) -> str | None:
    """Message d'erreur lisible d'une commande Capella, None si elle a réussi (code 0 et aucune ligne ERROR)."""
    sortie = res.stdout + res.stderr
    erreurs = [l.split("ERROR", 1)[1].strip() for l in sortie.splitlines() if " ERROR " in f" {l} "]
    if res.returncode == 0 and not erreurs:
        return None
    if any(_VERROU.search(l) for l in sortie.splitlines()):
        return VERROU
    return "; ".join(erreurs) or f"code retour {res.returncode}"


def journaliser(dossier: pathlib.Path, etape: str, res: subprocess.CompletedProcess) -> pathlib.Path:
    """Sortie complète d'une commande Capella, gardée pour comprendre un échec (dossier du run, hors workspace)."""
    chemin = dossier / f"capella_{etape}.log"
    commande = " ".join(map(str, res.args)) if isinstance(res.args, list | tuple) else str(res.args)
    chemin.write_text(f"$ {commande}\ncode retour : {res.returncode}\n\n--- sortie ---\n{res.stdout}\n"
                      f"--- erreurs ---\n{res.stderr}\n", encoding="utf-8")
    return chemin


def lire_validation(rapport: pathlib.Path) -> tuple[list[str], int]:
    """Erreurs (messages) et nombre d'avertissements du rapport HTML de la validation Capella."""
    brut = rapport.read_bytes()
    try:
        texte = brut.decode("utf-8")
    except UnicodeDecodeError:   # Capella 7.0.1 écrit le rapport dans l'encodage Windows
        texte = brut.decode("cp1252", errors="replace")
    lignes = re.findall(r"<tr[^>]*>(.*?)</tr>", texte, re.S)
    erreurs, avert = [], 0
    for l in lignes:
        cellules = [html.unescape(re.sub(r"<[^>]+>", " ", c)).split()
                    for c in re.findall(r"<td[^>]*>(.*?)</td>", l, re.S)]
        cellules = [" ".join(c) for c in cellules]
        if len(cellules) < 3:
            continue
        niveau = cellules[1].lower()
        if niveau in ("error", "erreur", "fatal"):
            erreurs.append(f"{cellules[2]} : {cellules[0]}")
        elif niveau in ("warning", "avertissement"):
            avert += 1
    return erreurs, avert


def regles_non_evaluees(sortie: str) -> list[str]:
    """Eclipse peut produire un rapport malgré la désactivation d'une règle d'add-on."""
    return sorted(set(re.findall(r'The constraint "([^"]+)" is disabled', sortie)))


def importer(copie_aird: str | pathlib.Path, nom: str, home: pathlib.Path, workspace: pathlib.Path,
             origine: pathlib.Path | None = None, journaux: pathlib.Path | None = None) -> RapportImport:
    """origine : .aird dont la copie est issue ; ses propres erreurs de validation (128 sur le modèle IFE officiel,
    07/10) ne sont pas comptées : seules celles que l'export ajoute font échouer l'import. journaux : dossier des
    sorties de Capella (défaut : dossier du run, parent du dossier de la copie)."""
    copie_aird = pathlib.Path(copie_aird)
    installes = plugins(home)
    if not installes:
        return RapportImport(projet="", erreurs=[f"Capella introuvable dans {home} (dossier plugins absent : "
                                                 "extraction du zip incomplète ?)"])
    if workspace_verrouille(workspace):
        return RapportImport(projet="", erreurs=[f"workspace {workspace} utilisé par un Capella ouvert : fermer "
                                                 "Capella puis réessayer l'import (la copie reste dans les sorties)"])
    # add-on vérifié sur la copie, avant de la placer dans le workspace : sinon, une fois l'add-on installé,
    # la nouvelle tentative échouait sur un projet « existe déjà »
    afm = copie_aird.with_suffix(".afm").read_text(encoding="utf-8")
    if PLUGIN_EXIGENCES in afm and PLUGIN_EXIGENCES not in installes:
        return RapportImport(projet="", erreurs=["le modèle contient des exigences : installer l'add-on Requirements "
                                                 f"Viewpoint dans Capella ({home / 'dropins'})"])
    projet = preparer_projet(copie_aird.parent, workspace, nom)
    rap = RapportImport(projet=str(projet))
    aird = projet / copie_aird.name
    journaux = journaux or copie_aird.parent.parent   # dossier du run (sorties/<run>)

    def retirer() -> str:
        """Import pas fait : la copie placée dans le workspace est retirée, pour qu'une relance ne bute pas sur
        « existe déjà ». Seul ce dossier, créé par cet appel, est supprimé ; la copie reste dans les sorties."""
        shutil.rmtree(projet, ignore_errors=True)
        rap.projet = ""
        return "copie retirée du workspace, l'import peut être relancé"

    capella, modele = version_capella(home), version_modele(aird)
    if capella and modele and capella != modele:
        res = lancer(home, workspace, MIGRATION, "-import", str(projet), "-input", f"/{nom}")
        journal = journaliser(journaux, "migration", res)
        if (e := _echec(res)) or "has been successful" not in res.stdout + res.stderr:
            rap.erreurs.append(f"migration {modele} -> {capella} : {e or 'non confirmée'} ({retirer()} ; "
                               f"détail : {journal})")
            return rap
        rap.notes.append(f"modèle migré de Capella {modele} vers {capella}")
        importe = []
    else:
        importe = ["-import", str(projet)]

    (projet / "validation").mkdir(exist_ok=True)
    res = lancer(home, workspace, VALIDATION, *importe, "-input", f"/{nom}/{aird.name}",
                 "-outputfolder", f"/{nom}/validation")
    journal = journaliser(journaux, "validation", res)
    rap.regles_ignorees = regles_non_evaluees(res.stdout + res.stderr)
    if rap.regles_ignorees:
        noms = ", ".join(r.rsplit(".", 1)[-1] for r in rap.regles_ignorees)
        rap.notes.append(f"Validation partielle : règle(s) non évaluée(s) par Capella : {noms}. "
                         "Une revue dans Capella reste nécessaire.")
    if e := _echec(res):
        retrait = f"{retirer()} ; " if importe and e == VERROU else ""   # import fait dans cette même commande
        rap.erreurs.append(f"validation Capella : {e} ({retrait}détail : {journal})")
        return rap
    rapports = list((projet / "validation").rglob("validation-results.html"))
    if not rapports:
        rap.erreurs.append("validation Capella : rapport introuvable")
        return rap
    rap.rapport_validation = str(rapports[0])
    erreurs, rap.avertissements = lire_validation(rapports[0])
    if origine is not None and erreurs:
        deja = erreurs_origine(origine, home, journaux)
        if deja is None:
            rap.notes.append("erreurs du modèle d'origine inconnues (sa validation a échoué) : toutes comptées")
        else:
            restantes = collections.Counter(erreurs) - deja
            if n := len(erreurs) - sum(restantes.values()):
                rap.notes.append(f"{n} erreur(s) de validation Capella déjà présente(s) dans le modèle d'origine, "
                                 "non comptée(s)")
            gardees = []
            for e in erreurs:   # ordre du rapport, chaque erreur gardée autant de fois qu'elle est nouvelle
                if restantes[e] > 0:
                    gardees.append(e)
                    restantes[e] -= 1
            erreurs = gardees
    rap.erreurs += [PREFIXE_VALIDATION + e for e in erreurs]
    return rap


def erreurs_origine(origine: pathlib.Path, home: pathlib.Path,
                    journaux: pathlib.Path) -> collections.Counter | None:
    """Erreurs de validation Capella du modèle d'origine, tel quel : une copie intacte est validée dans un workspace
    temporaire, supprimé ensuite (l'origine n'est jamais modifiée ; le workspace de l'ingénieur n'en garde aucune
    trace). Résultat gardé dans journaux/../validation_origine/<empreinte du .capella>.json : environ 40 s la
    première fois seulement.
    None si cette validation échoue. Comparaison par message : une erreur qui cite un élément renommé par l'export
    (racine du modèle en S1 ou S2) compte comme nouvelle."""
    capella = origine.with_suffix(".capella")
    empreinte = hashlib.sha256(capella.read_bytes()).hexdigest()[:16]
    cache = journaux.parent / "validation_origine" / f"{empreinte}.json"
    if cache.exists():
        return collections.Counter(json.loads(cache.read_text(encoding="utf-8")))
    temporaire = cache.parent / "ws"   # chemin court : capellac échoue dans un workspace au chemin très long
    shutil.rmtree(temporaire, ignore_errors=True)   # reste d'une tentative interrompue
    sorties = journaux / "capella_origine"   # sans écraser les sorties de Capella pour la copie
    sorties.mkdir(parents=True, exist_ok=True)
    rap = importer(origine, "origine", home, temporaire, journaux=sorties)
    shutil.rmtree(temporaire, ignore_errors=True)
    if rap.rapport_validation is None:
        return None
    erreurs = [e.removeprefix(PREFIXE_VALIDATION) for e in rap.erreurs]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(erreurs, ensure_ascii=False, indent=1), encoding="utf-8")
    return collections.Counter(erreurs)


def ouvrir_capella(home: pathlib.Path, workspace: pathlib.Path) -> None:
    """Ouvre Capella (fenêtre) sur le workspace, sans attendre sa fermeture : le projet importé est dans
    l'explorateur. Désactivable avec CAPELLA_OUVRIR=0 dans .env."""
    exe = executable(home, console=False)
    options = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} \
        if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([str(exe), "-data", str(workspace)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     **options)


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    conf = configuration()
    if conf is None:
        sys.exit("définir CAPELLA_HOME et CAPELLA_WORKSPACE dans .env")
    aird = next(pathlib.Path(sys.argv[1]).glob("*.aird"))
    r = importer(aird, sys.argv[2], *conf)
    print(f"Projet : {r.projet}\n" + "\n".join(r.notes))
    print("\n".join(r.erreurs) or f"Validation Capella : 0 erreur, {r.avertissements} avertissement(s)")
    sys.exit(0 if r.ok else 1)
