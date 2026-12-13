"""SF4 : logique de l'interface de validation, sans Streamlit (testable sans navigateur).

Un run = un thread LangGraph conservé dans sorties/reprise.sqlite, avec ses paramètres dans
sorties/reprise/<id>.json : le même mécanisme que `run.py --reprendre`, donc un run lancé depuis
l'interface peut être repris en ligne de commande, et inversement. Le graphe est reconstruit à chaque
appel (Streamlit réexécute le script à chaque clic) ; l'état, lui, vit dans le checkpointer.
"""
from __future__ import annotations
import datetime
import io
import json
import pathlib
import re
import shutil
import threading
import unicodedata
import uuid
import zipfile
from collections.abc import Callable
from langgraph.types import Command
from benchmark.fournisseurs import resoudre
from orchestration import prompts, quota
from orchestration.faux_llm import FauxLLM
from orchestration.graphe import construire_graphe
from orchestration.llm import creer_llm
from orchestration.run import avis_demonstration as avis_demonstration_cas
from orchestration.run import points_de_reprise, reponses_par_defaut
from orchestration.revision import cas_de_revision

# chemins absolus : l'interface fonctionne aussi lancée depuis un autre dossier que la racine du dépôt
RACINE = pathlib.Path(__file__).resolve().parent.parent
DEFINITIONS = RACINE / "cas" / "definitions"
MODELES = {"aucun": None, "modèle Capella vide": str(RACINE / "cas" / "modeles" / "vide" / "empty.aird")}
SORTIE = RACINE / "sorties"   # runs, reprise et exports (même dossier que run.py lancé depuis la racine)


def etape_lisible(noeud: str, maj: dict) -> str:
    """Ligne de suivi d'une étape du graphe, pour l'ingénieur."""
    journal = maj.get("journal") or [""]
    if maj.get("statut") == "echec" or noeud == "echec":
        return f"Arrêt : {journal[-1]}"
    tokens = sum(c.get("entree", 0) + c.get("sortie", 0) for c in maj.get("consommation", []))
    if noeud == "controle":
        n = len([a for a in maj.get("anomalies", []) if not a.get("preexistante")])
        suite = "correction automatique demandée" if "corrections" in maj else "proposition prête"
        return f"Contrôles SF3 : {accord(n, 'anomalie')}, {suite}" if n else "Contrôles SF3 : aucune anomalie"
    if noeud == "controle_sa":   # génération pas à pas : contrôles de l'analyse système seule
        n = len([a for a in maj.get("anomalies", []) if not a.get("preexistante")])
        suite = "correction automatique demandée" if "corrections" in maj else "analyse système prête"
        return (f"Contrôles SF3 de l'analyse système : {accord(n, 'anomalie')}, {suite}" if n
                else "Contrôles SF3 de l'analyse système : aucune anomalie")
    if noeud == "validation_sa":
        return ("Analyse système validée par l'ingénieur" if maj.get("sa_validee")
                else "Refus de l'analyse système transmis à l'agent SA")
    if noeud == "validation_humaine":
        return "Accord de l'ingénieur" if maj.get("statut") == "approuve" else "Refus transmis aux agents"
    if noeud == "export":
        return "Export : " + ", ".join(pathlib.Path(f).name for f in maj.get("fichiers", []))
    libelles = {"qualifier": "Entrées qualifiées",
                "agent_sa": "Agent SA : analyse système proposée",
                "agent_exigences": "Agent Exigences : exigences, liens et contraintes proposés",
                "agent_documentaire": "Agent documentaire : Spécification Système rédigée"}
    return libelles.get(noeud, noeud) + (f" ({tokens} tokens)" if tokens else "")


# Runs dont les agents travaillent dans ce processus. Page rechargée pendant un appel au LLM : Streamlit n'arrête
# l'ancienne exécution qu'au prochain affichage, après la fin de l'appel ; la nouvelle page voyait le run
# « interrompu » et le poursuivait aussitôt : deux exécutions du même run (agent SA appelé deux fois, historique du
# graphe scindé en deux branches ; audit du 25/11). Même cas avec deux onglets ouverts sur la même analyse.
_ACTIFS: set[str] = set()
_VERROU_ACTIFS = threading.Lock()


class RunEnCours(RuntimeError):
    """Un déroulé du run tourne déjà (autre onglet, ou page rechargée pendant le travail des agents)."""


def _derouler(g, entree, config: dict, suivi: Callable[[str], None] | None) -> None:
    """Exécute le graphe jusqu'à la pause ou la fin, en signalant chaque étape terminée. Un seul déroulé par run."""
    run_id = config["configurable"]["thread_id"]
    with _VERROU_ACTIFS:
        if run_id in _ACTIFS:
            raise RunEnCours("les agents travaillent déjà sur cette analyse (autre onglet, ou page rechargée "
                             "pendant leur travail) : attendez la fin de leur étape en cours")
        _ACTIFS.add(run_id)
    try:
        for maj in g.stream(entree, config, stream_mode="updates"):
            for noeud, valeurs in maj.items():
                if suivi and noeud != "__interrupt__" and isinstance(valeurs, dict):
                    suivi(etape_lisible(noeud, valeurs))
    finally:   # y compris l'arrêt de Streamlit (StopException, une BaseException) après un rechargement
        with _VERROU_ACTIFS:
            _ACTIFS.discard(run_id)


SEUIL_DETAIL = 15   # au-delà, le schéma montre par défaut les seules fonctions principales


def replier(etat: dict) -> dict:
    """Vue des fonctions principales : chaque sous-fonction est remplacée par son ancêtre ; les échanges
    entre deux mêmes fonctions principales sont regroupés, ceux internes à une fonction disparaissent."""
    fonctions = etat.get("fonctions", [])
    parents = {f["id"]: f.get("parent") for f in fonctions}

    def racine(fid: str) -> str:
        vus = set()
        while parents.get(fid) in parents and fid not in vus:
            vus.add(fid)
            fid = parents[fid]
        return fid

    sous = {}
    for f in fonctions:
        if racine(f["id"]) != f["id"]:
            sous[racine(f["id"])] = sous.get(racine(f["id"]), 0) + 1
    def nom_replie(f: dict) -> str:
        n = sous.get(f["id"], 0)
        return f["nom"] + (f" (+{n} sous-fonction{'s' if n > 1 else ''})" if n else "")
    racines = [{**f, "parent": None, "nom": nom_replie(f)}
               for f in fonctions if racine(f["id"]) == f["id"]]
    groupes: dict[tuple[str, str], list[str]] = {}
    for x in etat.get("echanges", []):
        if x["source_fct"] in parents and x["cible_fct"] in parents:
            cle = (racine(x["source_fct"]), racine(x["cible_fct"]))
            if cle[0] != cle[1]:
                groupes.setdefault(cle, []).append(x["nom"])
    echanges = [{"id": f"EXC-{i:03d}", "nom": noms[0] if len(noms) == 1 else f"{len(noms)} échanges",
                 "source_fct": a, "cible_fct": b} for i, ((a, b), noms) in enumerate(groupes.items(), 1)]
    chaines = []
    for c in etat.get("chaines", []):
        suite = [racine(f) for f in c["fonctions"] if f in parents]
        chaines.append({**c, "fonctions": [f for i, f in enumerate(suite) if i == 0 or f != suite[i - 1]]})
    return {**etat, "fonctions": racines, "echanges": echanges, "chaines": chaines}


def schema_dot(etat: dict, chaine: str | None = None, detail: bool = True) -> str:
    """Schéma DOT de la SA : fonctions regroupées par Système et acteurs (sous-fonctions dans leur fonction
    principale), échanges fonctionnels en flèches. Avec chaine, ses fonctions et échanges sont mis en évidence.
    detail=False : fonctions principales seulement (voir replier)."""
    if not detail:
        etat = replier(etat)
    def q(t: str) -> str:
        return '"' + str(t).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    fonctions = etat.get("fonctions", [])
    ids = {f["id"] for f in fonctions}
    enfants: dict[str, list[dict]] = {}
    for f in fonctions:
        if f.get("parent") in ids:
            enfants.setdefault(f["parent"], []).append(f)
    ch = next((c for c in etat.get("chaines", []) if c["id"] == chaine), None)
    dans_chaine = set(ch["fonctions"]) if ch else set()
    suite = set(zip(ch["fonctions"], ch["fonctions"][1:])) if ch else set()
    lignes = ["digraph SA {", "  rankdir=TB; compound=true; nodesep=0.3;",
              '  node [shape=box, style="rounded,filled", fillcolor="#FFFFFF", color="#5B7083", '
              'fontname="Helvetica", fontsize=11];',
              '  edge [color="#8A99A8", fontname="Helvetica", fontsize=9];']

    def noeud(f: dict, retrait: str) -> None:
        style = ', fillcolor="#D6ECFA", color="#0B5394", penwidth=2' if f["id"] in dans_chaine else ""
        lignes.append(f'{retrait}{q(f["id"])} [label={q(f["id"] + chr(10) + f["nom"])}{style}];')

    def bloc(f: dict, retrait: str) -> None:
        if f["id"] in enfants:
            lignes.append(f'{retrait}subgraph {q("cluster_" + f["id"])} {{ label={q(f["id"] + " " + f["nom"])}; '
                          'style="rounded,dashed"; color="#8A99A8"; fontsize=10;')
            for e in enfants[f["id"]]:
                bloc(e, retrait + "  ")
            lignes.append(f"{retrait}}}")
        else:
            noeud(f, retrait)

    proprietaires: dict[str, list[dict]] = {}
    for f in fonctions:
        if f.get("parent") not in ids:
            proprietaires.setdefault(f.get("allouee_a") or "Systeme", []).append(f)
    for i, (qui, racines) in enumerate(sorted(proprietaires.items(), key=lambda x: x[0] != "Systeme")):
        systeme = qui == "Systeme"
        lignes.append(f'  subgraph cluster_{i} {{ label={q("Système" if systeme else "Acteur : " + qui)}; '
                      f'style="rounded,filled"; fillcolor="{"#EEF5FB" if systeme else "#F4F4F2"}"; '
                      f'color="{"#0B5394" if systeme else "#A0A4A8"}"; fontname="Helvetica-Bold";')
        for f in racines:
            bloc(f, "    ")
        lignes.append("  }")
    def feuille(fid: str) -> str:   # une flèche vers une fonction décomposée vise le bord de son cadre
        vus = set()
        while fid in enfants and fid not in vus:   # vus : pas de boucle sur un parent en cycle (modèle S3)
            vus.add(fid)
            fid = enfants[fid][0]["id"]
        return fid

    for x in etat.get("echanges", []):
        src, dst = x["source_fct"], x["cible_fct"]
        if src not in ids or dst not in ids:
            continue
        attributs = [f"label={q(x['nom'])}"]
        if src in enfants:
            attributs.append(f"ltail={q('cluster_' + src)}")
        if dst in enfants:
            attributs.append(f"lhead={q('cluster_' + dst)}")
        if (src, dst) in suite:
            attributs.append('color="#0B5394", fontcolor="#0B5394", penwidth=2.2')
        lignes.append(f'  {q(feuille(src))} -> {q(feuille(dst))} [{", ".join(attributs)}];')
    lignes.append("}")
    return "\n".join(lignes)


def lister_cas(dossier: pathlib.Path = DEFINITIONS) -> list[str]:
    return sorted(p.stem for p in dossier.glob("*.json"))


_POINTS: dict[str, object] = {}   # un checkpointer SQLite par dossier de sortie, et non un par appel
_LLMS: dict[str, object] = {}     # un LLM par run : le faux LLM garde sa progression d'un clic à l'autre


def _points(sortie: pathlib.Path):
    cle = str(sortie.resolve())
    if cle not in _POINTS:
        _POINTS[cle] = points_de_reprise(sortie)
    return _POINTS[cle]


def _llm(meta: dict, run_id: str, cas: dict):
    if run_id not in _LLMS:
        _LLMS[run_id] = creer_llm(meta["llm"], reponses_faux=reponses_par_defaut(pathlib.Path(meta["cas"]), cas))
    return _LLMS[run_id]


def _graphe(meta: dict, sortie: pathlib.Path, run_id: str, agents: bool = True):
    """agents=False : graphe pour lire l'état seulement (aucun nœud n'est exécuté), donc sans clé API."""
    cas = json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))
    llm = _llm(meta, run_id, cas) if agents else FauxLLM(reponses={})
    # consignes personnalisées (commandes « / ») lues à chaque reprise : une consigne ajoutée pendant une pause
    # vaut pour les corrections suivantes
    g = construire_graphe(llm, sortie / run_id, checkpointer=_points(sortie), modele=meta["modele"],
                          en_place=meta.get("en_place", False),
                          consignes=prompts.lire_consignes(sortie / prompts.FICHIER_CONSIGNES))
    return g, cas, {"configurable": {"thread_id": run_id}}


def _meta(sortie: pathlib.Path, run_id: str) -> dict:
    if not ID_RUN.fullmatch(run_id or ""):   # identifiant venu de l'adresse (?run=) : jamais de chemin
        raise ValueError(f"identifiant d'analyse invalide {run_id!r}")
    return json.loads((sortie / "reprise" / f"{run_id}.json").read_text(encoding="utf-8"))


def avis_demonstration(run_id: str, sortie: pathlib.Path | None = None) -> str | None:
    """Faux LLM qui rejoue les réponses d'un autre sujet (projet déposé, exigences tapées, cas sans jeu à son nom) :
    message à afficher avec la proposition, pour qu'elle ne passe pas pour une analyse du système de l'ingénieur."""
    meta = _meta(sortie or SORTIE, run_id)
    if meta.get("llm") != "faux":
        return None
    return avis_demonstration_cas(meta["cas"], meta.get("reponses") or reponses_par_defaut(
        pathlib.Path(meta["cas"]), json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))))


ANOMALIES_SF3 = re.compile(r"^SF3(?: \(analyse système\))? : (\d+) anomalie")   # pas à pas : contrôle de la SA seule


def corrections_automatiques(journal: list[str]) -> int:
    """Nombre de fois où les contrôles SF3 ont relancé les agents (audit du 08/11). Le compteur « corrections » du
    graphe compte aussi le dernier contrôle de chaque cycle, qui ne relance plus personne, et chaque refus : il
    affichait « 9 tours de correction » pour 6 relances automatiques et 1 refus. Une relance = un contrôle avec
    anomalies suivi d'un agent (SF2) avant toute décision (SF4)."""
    n = 0
    for i, ligne in enumerate(journal):
        m = ANOMALIES_SF3.match(ligne)
        if m and int(m.group(1)):
            suite = next((s for s in journal[i + 1:] if s.startswith(("SF2", "SF4", "SF5"))), "")
            n += suite.startswith("SF2")
    return n


def accord(n: int, mot: str, pluriel: str | None = None) -> str:
    """« 1 exigence », « 5 exigences », « 0 anomalie » : nombre connu, pas de « (s) »."""
    return f"{n} {mot if n <= 1 else pluriel or mot + 's'}"


def insecables(texte: str) -> str:
    """Espaces insécables de la typographie française (après « et avant », avant : ; ? !) et entre les mots d'un
    libellé court : le navigateur ne laisse plus « ». » ou « pause » seuls sur une ligne."""
    texte = re.sub(r"«\s+", "« ", texte)
    return re.sub(r"\s+([»:;?!])", " \\1", texte)


def recoller(texte: str) -> str:
    """Affichage d'un prompt : les retours à la ligne codés en dur au milieu d'une phrase (ligne suivante en
    minuscule) sont remplacés par une espace ; listes, schéma JSON et paragraphes restent tels quels. Le texte
    envoyé au LLM, lui, ne change pas."""
    lignes: list[str] = []
    for ligne in texte.split("\n"):
        suite = ligne.lstrip()
        if lignes and lignes[-1].strip() and suite[:1].islower():
            lignes[-1] = lignes[-1].rstrip() + " " + suite
        else:
            lignes.append(ligne)
    return "\n".join(lignes)


# Accord : message fait uniquement de ces mots (« Ok, c'est bon. », « Oui, je valide. », souvent dictés), dont au
# moins un mot clé. Au moindre autre mot (« ok mais ajoute... », « pas ok »), c'est un refus commenté : dans le doute,
# rien n'est écrit dans le modèle (critère 3).
MOTS_CLES_ACCORD = {"ok", "okay", "oui", "accord", "d'accord", "valide", "validé", "valider", "validée", "approuve",
                    "approuvé", "j'approuve", "parfait", "go", "exporte", "exporter", "bon", "nickel", "top", "bien",
                    "super", "excellent", "impeccable"}
MOTS_ACCORD = MOTS_CLES_ACCORD | {"je", "j'ai", "c'est", "ça", "ca", "me", "va", "très", "tout", "est",
                                  "et", "vas-y", "allez", "merci", "parfaitement", "le", "la", "modèle"}
POLITESSE = {"merci", "beaucoup", "bravo", "génial", "cool", "salut", "bonjour", "au", "revoir"}


def est_document(lignes: list[str]) -> bool:
    """Texte collé d'un document (cahier des charges) : au moins 8 lignes dont 2 titres numérotés courts, sans
    « doit » (« 1. Contexte », « 3.2 Système de guidage »). Une liste numérotée d'exigences n'en est pas un."""
    titres = [l for l in lignes if TITRE.match(l) and not MODAL.search(l) and len(l.split()) <= 8]
    return len(lignes) >= 8 and len(titres) >= 2


def cas_depuis_message(texte: str) -> dict:
    """Premier message du chat -> cas. Des exigences (puces, numéros ou « ... doit ... ») donnent S2 ;
    sinon le texte est une consigne seule (S1). Un document collé (07/10 : cahier des charges SHORAD, dont les
    titres numérotés devenaient des exigences) est lu comme un document déposé. Une ligne qui commence par un
    pronom (« Il doit transporter 2 kg. ») reprend la phrase précédente : après une phrase de besoin, c'est du besoin
    rédigé (recette du 24/11 : un besoin de trois phrases, tapé ou dicté une phrase par ligne, partait en S2) ; après
    une exigence, c'est une exigence de plus (« Le drone doit voler 30 min. » puis « Il doit porter 2 kg. »)."""
    exigences, besoin, puces = [], [], 0
    apres_exigence = False
    lignes = [l.strip() for l in texte.splitlines() if l.strip()]
    if est_document(lignes):
        return cas_depuis_document(texte)
    for ligne in lignes:
        # puce suivie d'un espace : « -40 °C » ou « **Contexte** » ne sont pas des puces
        puce = re.match(r"^(?:[-*•]\s+|\d+[.)]\s+|REQ-\d+\s*:?\s*)(.+)$", ligne)
        puces += bool(puce)
        apres_exigence = bool(puce or (MODAL.search(ligne) and (apres_exigence or not PRONOM.match(ligne))))
        if apres_exigence:
            exigences.append(puce.group(1) if puce else ligne)
        else:
            besoin.append(ligne)
    if len(exigences) == 1 and not puces and len(lignes) == 1:
        # une phrase unique (« Je veux un drone qui doit inspecter des ponts. ») est une consigne, pas une liste
        exigences, besoin = [], lignes
    if exigences:
        return {"scenario": "S2", "besoin": " ".join(besoin), "exigences_fournies": exigences}
    return {"scenario": "S1", "besoin": " ".join(besoin)}


MODAL = re.compile(r"\b(?:doit|doivent|devra|devront|shall|must)\b", re.I)
# pronom suivi d'un espace : « On-board software shall... » n'en commence pas par un
PRONOM = re.compile(r"^(?:il|elle|ils|elles|on|celui-ci|celle-ci|ce dernier|cette dernière|it|they)\s", re.I)
IDENTIFIANT = re.compile(r"^[A-Z][A-Z0-9]*(?:[-_][A-Z0-9]+)*[-_]\d+\b")   # « EX-12 », « REQ_3 », « SYS-FUN-04 »
NUMERO_LISTE = re.compile(r"^(?:[-*•]\s+|\d+[.)]\s+|[a-z][.)]\s+)")
# Dernière cellule d'une rangée de tableau d'exigences (« Portée : 1,5 km à 12 km : Impératif ») : niveau ou priorité
NIVEAU = re.compile(r"^(?:impératif|imperatif|critique|obligatoire|essentiel|important|souhaité|souhaitable|"
                    r"recommandé|optionnel|facultatif|haute|moyenne|basse|must|should|may)$", re.I)
# « 1. Contexte », « 3.2 Système de guidage » ; pas « 20 m à 6 000 m » (cellule de tableau) : un point est requis
TITRE = re.compile(r"^\d+(?:\.\d+)*\.\s+\S|^\d+(?:\.\d+)+\s+\S")
FIN_PHRASE = re.compile(r"(?<=[^\s.]{2}[.!?])\s+(?=[A-ZÀ-ÖØ-Ý«(])")   # pas après une initiale (« M. Dupont »)


def rangees_collees(lignes: list[str]) -> list[str]:
    """Tableau copié depuis un traitement de texte : une cellule par ligne. Une ligne faite d'un seul niveau
    d'exigence (« Impératif ») termine une rangée : elle est recollée à ses deux cellules précédentes
    (« Portée d'engagement efficace : 1,5 km à 12 km : Impératif »), forme déjà reconnue pour les documents."""
    sortie: list[str] = []
    for ligne in lignes:
        if NIVEAU.match(ligne) and len(sortie) >= 2 and not any(TITRE.match(x) or x.endswith(":") for x in sortie[-2:]):
            sortie[-2:] = [f"{sortie[-2]} : {sortie[-1]} : {ligne}"]
        else:
            sortie.append(ligne)
    return sortie


def est_element(ligne: str) -> bool:
    """Élément d'une liste collée sans ses puces : ni titre numéroté, ni « clé : valeur », ni nouvelle phrase
    d'exigence, ni introduction d'une autre liste."""
    return not (TITRE.match(ligne) or MODAL.search(ligne) or ligne.endswith(":") or " : " in ligne
                or len(ligne) > 250)


def cas_depuis_document(texte: str) -> dict:
    """Texte extrait d'un document déposé (un paragraphe par ligne) -> cas. Plus strict que le chat : un document a des
    titres numérotés (« 1. Contexte ») et des listes descriptives, qui ne sont pas des exigences. Exigences :
    - phrase avec « doit », « devra », « shall »... (les autres phrases de son paragraphe vont au besoin) ;
    - phrase « ... doit ... : » suivie d'une liste : une exigence par puce, précédée de l'introduction ;
    - paragraphe commençant par un identifiant suivi d'un texte (« EX-12 Le ... », gardé pour la traçabilité avec
      le document du client ; un identifiant seul, comme une référence de projet, n'en est pas une) ;
    - rangée de tableau finie par un niveau d'exigence (« Temps de réaction : < 3,5 s : Critique »), forme usuelle
      des exigences de performance d'une expression de besoin.
    Puce ou numéro de liste retiré. Le reste forme le besoin. Aucune exigence (ou une seule phrase en tout) :
    consigne seule, S1."""
    exigences, besoin = [], []
    lignes = rangees_collees([l.strip() for l in texte.splitlines() if l.strip()])
    i = 0
    while i < len(lignes):
        ligne = lignes[i]
        corps = NUMERO_LISTE.sub("", ligne, count=1)
        i += 1
        cellules = ligne.split(" : ")
        if len(cellules) >= 3 and NIVEAU.match(cellules[-1].strip()):
            exigences.append(ligne)
        elif IDENTIFIANT.match(corps) and len(corps.split()) >= 4:
            # exigence énumérée (« ... pour assister la visite pré-vol : » puis « photos ... ; ») : document.py ouvre
            # un paragraphe après « : » ou « ; » (ou sur une ligne de PDF plus courte), la suite en minuscule d'une
            # phrase pas finie appartient à la même exigence (recette du 24/11 : 3 exigences sur 27 du cahier AIDA
            # en PDF coupées, leur suite partait dans le besoin). Seulement après « : », « ; » ou « , » : une exigence
            # sans point final (fréquent dans un tableau) ne prend pas la ligne suivante
            recoller = bool(re.search(r"[:;,]$", corps))
            while recoller and not re.search(r"[.!?]$", corps) and i < len(lignes) and lignes[i][:1].islower():
                corps += " " + lignes[i]
                i += 1
            exigences.append(corps)
        elif MODAL.search(corps) and corps.endswith(":") and i < len(lignes) and lignes[i].startswith("- "):
            introduction = corps.rstrip(" :")
            while i < len(lignes) and lignes[i].startswith("- "):
                exigences.append(f"{introduction} : {lignes[i][2:]}")
                i += 1
        elif MODAL.search(corps) and corps.endswith(":") and i < len(lignes) and est_element(lignes[i]):
            # liste collée sans ses puces (« ... doit détecter, poursuivre et détruire : » puis une cible par ligne)
            introduction = corps.rstrip(" :")
            while i < len(lignes) and est_element(lignes[i]):
                exigences.append(f"{introduction} : {lignes[i]}")
                i += 1
        elif MODAL.search(corps):
            for phrase in FIN_PHRASE.split(corps):
                (exigences if MODAL.search(phrase) else besoin).append(phrase)
        else:
            besoin.append(ligne)
    if len(exigences) == 1 and len(lignes) == 1:
        exigences, besoin = [], lignes
    if exigences:
        return {"scenario": "S2", "besoin": " ".join(besoin), "exigences_fournies": exigences}
    return {"scenario": "S1", "besoin": " ".join(besoin)}


def dossier_projet(sortie: pathlib.Path | None = None) -> pathlib.Path:
    """Dossier de travail neuf pour un projet Capella déposé, sous sorties/projets/ (jamais dans cas/)."""
    return (sortie or SORTIE) / "projets" / uuid.uuid4().hex[:8]


def cas_depuis_projet(aird: str | pathlib.Path, projet: str, texte: str = "") -> dict:
    """Projet Capella déposé -> cas S3 : le modèle importé est complété. Besoin : le message tapé avec le dépôt,
    sinon un besoin par défaut tiré du nom du projet. L'export écrira une copie de ce même projet (lancer avec
    modele=aird), jamais le projet de l'ingénieur."""
    # nom du projet en tête : la copie exportée en tire son nom (noeuds.sujet_projet, export_capella.nom_projet)
    besoin = texte.strip() or (f"{projet} : compléter l'analyse système (SA) de ce projet Capella (fonctions, "
                               "échanges, chaînes fonctionnelles et exigences manquants).")
    return {"scenario": "S3", "besoin": besoin, "modele_entree": str(aird)}


def resumer(cas: dict) -> str:
    """Ce que la conversation a compris d'un message ou d'un document."""
    if cas["scenario"] == "S3":
        return "modèle Capella à compléter, scénario S3"
    if cas["scenario"] == "S2":
        return f"{accord(len(cas['exigences_fournies']), 'exigence')}, scénario S2"
    return "consigne seule, scénario S1"


def _mots(message: str) -> list[str]:
    return re.findall(r"[\w'-]+", message.lower().replace("\u2019", "'"))


def est_accord(message: str) -> bool:
    """Une question (« oui ? », « c'est bon ? ») n'est jamais un accord : dans le doute, rien n'est écrit. Une
    commande (« /sa ») non plus."""
    if est_question(message) or est_commande(message):
        return False
    mots = _mots(message)
    return bool(mots) and set(mots) <= MOTS_ACCORD and bool(set(mots) & MOTS_CLES_ACCORD)


def est_question(message: str) -> bool:
    """Point d'interrogation, y compris pleine chasse (« oui ？ », clavier asiatique ou correcteur) et « ¿ »."""
    return any(c in unicodedata.normalize("NFKC", message) for c in "?¿")


def question_d_accord(message: str) -> bool:
    """« oui ? », « c'est bon ? » pendant une pause : ni un accord (rien n'est écrit) ni une demande de correction
    (recette du 24/11 : la question relançait les deux agents et comptait un refus). L'interface redemande la
    décision sans rien relancer. Une question qui demande un changement (« tu peux ajouter X ? ») reste un refus
    commenté."""
    mots = _mots(message)
    return est_question(message) and bool(mots) and set(mots) <= MOTS_ACCORD


def est_politesse(message: str) -> bool:
    """« merci », « ok », « super » après la fin d'un run : pas de nouvelle analyse (ni d'appel au LLM) pour ça."""
    mots = _mots(message)
    return not est_commande(message) and bool(mots) and set(mots) <= MOTS_ACCORD | POLITESSE


# Commandes « / » du chat (sur le modèle de Claude Code) : voir et compléter le contexte des agents. Reconnues avant
# tout le reste : un message qui commence par « / » n'est jamais une analyse, ni un accord, ni un refus.
AGENTS_COMMANDES = {
    "sa": {"nom": "Agent SA", "systeme": "SYSTEME_SA",
           "role": "Propose l'analyse système ARCADIA (couche SA seulement) : capacités, fonctions du Système et des "
                   "acteurs sur deux niveaux, échanges fonctionnels et chaînes fonctionnelles. Il ne produit jamais "
                   "de XML Capella : un JSON contrôlé par SF3, écrit dans Capella par le code après votre accord.",
           "autres": [("Consigne de décomposition (CONSIGNE_NIVEAUX, scénarios S1 et S2)", prompts.CONSIGNE_NIVEAUX),
                      ("Consigne du scénario S1 (consigne seule)", prompts.CONSIGNE_S1),
                      ("Consigne du scénario S3 (modèle à compléter)", prompts.CONSIGNE_S3)]},
    "exigences": {"nom": "Agent Exigences", "systeme": "SYSTEME_EXIGENCES",
                  "role": "Reprend les exigences fournies, relie chaque exigence fonctionnelle à ses fonctions "
                          "sources, fait des exigences non fonctionnelles des contraintes Capella et ajoute les "
                          "points du besoin qu'aucune exigence fournie ne couvre.",
                  "autres": [("Consigne du scénario S3 (exigences importées)", prompts.CONSIGNE_S3_EXIGENCES)]},
    "documentaire": {"nom": "Agent documentaire", "systeme": "SYSTEME_DOCUMENTAIRE",
                     "role": "Après l'export, rédige la prose de la Spécification Système (introduction, contexte et "
                             "acteurs, description de chaque capacité) ; les listes exactes (fonctions, exigences, "
                             "traçabilité) sont écrites par le code.",
                     "autres": []},
}
ALIAS_COMMANDES = {"aide": "aide", "help": "aide", "": "aide", "sa": "sa", "exigences": "exigences",
                   "exigence": "exigences", "req": "exigences", "documentaire": "documentaire", "doc": "documentaire"}
AJOUT = re.compile(r"^(?:ajoute|ajouter|ajout|\+)\s*:?\s*(.*)$", re.I | re.S)
REINITIALISER = re.compile(r"^(?:r[ée]initialiser?|r[ée]initialise|reset|d[ée]faut|par d[ée]faut)\s*$", re.I)
NON_MESURE = ("Les consignes personnalisées ne sont pas évaluées sur nos cas de référence : vérifiez le résultat "
              "des prochaines analyses.")
AIDE = """**Commandes du chat**

| Commande | Effet |
|---|---|
| `/aide` | cette liste |
| `/sa` | contexte de l'agent SA : rôle, consignes, réglages |
| `/exigences` | contexte de l'agent Exigences |
| `/documentaire` | contexte de l'agent documentaire |
| `/sa ajoute : <consigne>` | ajoute une consigne personnalisée à l'agent SA |
| `/sa reinitialiser` | retire ses consignes personnalisées : retour aux consignes par défaut |

`ajoute` et `reinitialiser` valent aussi pour `/exigences` et `/documentaire`.

Une consigne personnalisée est ajoutée à la fin du prompt système de l'agent, pour les analyses lancées depuis \
cette interface (et les corrections d'une proposition en pause). Elle est gardée d'une session à l'autre dans \
`sorties/consignes_personnalisees.json`. Une commande n'est jamais une analyse ni une réponse à une proposition."""


def est_commande(message: str) -> bool:
    return message.lstrip().startswith("/")


def _reglages(agent: str, llm: str, max_corrections: int) -> str:
    if llm == "faux":
        modele = "faux (réponses enregistrées, sans réseau ni clé)"
    else:
        try:
            modele = f"{llm} (`{resoudre(llm).get('modele', llm)}`)"
        except ValueError:
            modele = llm
    lignes = [f"- LLM : {modele}, choisi dans le panneau de gauche"]
    if agent == "documentaire":
        lignes.append("- Un seul appel après l'export, sans boucle de correction ; en cas d'échec, la spécification "
                      "est écrite sans prose")
    else:
        lignes.append(f"- Tours de correction automatique : {max_corrections} par cycle (contrôles SF3), autant de "
                      "demandes de correction de votre part")
    if agent == "sa":
        lignes.append("- Décomposition (S1 et S2) : deux niveaux, 4 à 10 fonctions principales et leurs "
                      "sous-fonctions")
    return "\n".join(lignes)


def contexte_agent(agent: str, llm: str = "faux", max_corrections: int = 3,
                   consignes: dict[str, list[str]] | None = None) -> dict:
    """Réponse de « /sa », « /exigences » ou « /documentaire » : texte Markdown (rôle, réglages, consignes
    personnalisées) et dépliants (titre, texte) des consignes par défaut."""
    info = AGENTS_COMMANDES[agent]
    propres = (consignes or {}).get(agent, [])
    texte = (f"**{info['nom']}**\n\n{info['role']}\n\n**Réglages**\n{_reglages(agent, llm, max_corrections)}\n\n"
             "**Consignes personnalisées**\n\n")
    if propres:
        texte += "\n".join(f"{i}. {c}" for i, c in enumerate(propres, 1))
        texte += f"\n\nRetour aux consignes par défaut : `/{agent} reinitialiser`."
    else:
        texte += f"Aucune : consignes par défaut. Pour en ajouter une : `/{agent} ajoute : <consigne>`."
    if agent != "documentaire":
        texte += f"\n\n:material/warning: {NON_MESURE}"
    # affichage seulement : lignes recollées (le prompt envoyé au LLM garde ses retours à la ligne)
    depliants = [(titre, recoller(texte)) for titre, texte in
                 [(f"Prompt système ({info['systeme']})", prompts.systeme(agent, consignes)), *info["autres"]]]
    return {"texte": texte, "depliants": depliants}


def commande(message: str, llm: str = "faux", max_corrections: int = 3,
             sortie: pathlib.Path | None = None) -> dict:
    """Exécute une commande « / » du chat ; renvoie {"texte": Markdown, "depliants": [(titre, texte)]}. Ne lance
    jamais le graphe : seul le fichier des consignes personnalisées peut changer."""
    chemin = (sortie or SORTIE) / prompts.FICHIER_CONSIGNES
    nom, _, reste = message.strip()[1:].partition(" ")
    agent = ALIAS_COMMANDES.get(nom.strip().lower())
    reste = reste.strip()
    if agent is None:
        return {"texte": f"Commande inconnue : `/{nom}`.\n\n{AIDE}", "depliants": []}
    if agent == "aide":
        return {"texte": AIDE, "depliants": []}
    if not reste:
        return contexte_agent(agent, llm, max_corrections, prompts.lire_consignes(chemin))
    agent_nomme = "l'a" + AGENTS_COMMANDES[agent]["nom"][1:]   # « l'agent SA »
    if ajout := AJOUT.match(reste):
        consigne = " ".join(ajout.group(1).split())
        if not consigne:
            return {"texte": f"Consigne vide. Syntaxe : `/{agent} ajoute : <consigne>`.", "depliants": []}
        toutes = prompts.ajouter_consigne(chemin, agent, consigne)
        total = accord(len(toutes), "consigne personnalisée", "consignes personnalisées")
        texte = (f"Consigne ajoutée à {agent_nomme} ({total}) : « {consigne} »\n\nElle vaut pour les prochains "
                 f"appels de l'agent ; `/{agent}` pour la relire, `/{agent} reinitialiser` pour revenir aux "
                 "consignes par défaut.")
        if agent != "documentaire":
            texte += f"\n\n:material/warning: {NON_MESURE}"
        return {"texte": texte, "depliants": []}
    if REINITIALISER.match(reste):
        n = prompts.reinitialiser_consignes(chemin, agent)
        texte = (f"{accord(n, 'consigne personnalisée retirée', 'consignes personnalisées retirées')} : {agent_nomme} "
                 "reprend ses consignes par défaut." if n else
                 f"L{agent_nomme[1:]} n'avait aucune consigne personnalisée : consignes par "
                 "défaut.")
        return {"texte": texte, "depliants": []}
    return {"texte": f"Je n'ai pas compris `{reste}` après `/{agent}`. Syntaxes : `/{agent}`, "
                     f"`/{agent} ajoute : <consigne>`, `/{agent} reinitialiser` (`/aide` pour toutes les commandes).",
            "depliants": []}


def lancer(nom_cas: str | dict, llm: str, modele: str | None = None, max_corrections: int = 3,
           sortie: pathlib.Path | None = None, en_place: bool = False,
           suivi: Callable[[str], None] | None = None, au_depart: Callable[[str], None] | None = None,
           pas_a_pas: bool = False) -> str:
    """Lance la chaîne jusqu'à la pause humaine (ou jusqu'à l'échec) et renvoie l'identifiant du run.
    pas_a_pas : génération pas à pas, première pause après l'agent SA (analyse système à valider).
    nom_cas : nom d'un cas de cas/definitions, ou cas écrit dans le chat (enregistré avec le run).
    suivi : appelé avec une ligne lisible à la fin de chaque étape (affichage en direct).
    au_depart : appelé avec l'identifiant avant le travail des agents (l'interface le garde : si la page est
    rechargée pendant le run, il est repris au lieu d'être perdu)."""
    sortie = sortie or SORTIE
    run_id = uuid.uuid4().hex[:8]
    (sortie / "reprise").mkdir(parents=True, exist_ok=True)
    if llm != "faux":   # clé absente : erreur claire avant d'écrire quoi que ce soit dans sorties/
        _LLMS[run_id] = creer_llm(llm)
    if isinstance(nom_cas, dict):
        chemin = sortie / "reprise" / f"{run_id}_cas.json"
        chemin.write_text(json.dumps(nom_cas, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        chemin = DEFINITIONS / f"{nom_cas}.json"
    cas = json.loads(chemin.read_text(encoding="utf-8"))
    meta = {"cas": str(chemin), "llm": llm, "modele": modele, "en_place": bool(en_place and modele),
            "max_corrections": max_corrections, "pas_a_pas": bool(pas_a_pas),
            "reponses": str(reponses_par_defaut(chemin, cas)), "origine": "interface"}   # format de run.py
    (sortie / "reprise" / f"{run_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    g, cas, config = _graphe(meta, sortie, run_id)
    if au_depart:
        au_depart(run_id)
    _derouler(g, {"cas": cas, "max_corrections": max_corrections, "pas_a_pas": bool(pas_a_pas)}, config, suivi)
    return run_id


STATUTS_REVISABLES = ("exporte", "export_incomplet")


def revisable(run_id: str, sortie: pathlib.Path | None = None) -> str | None:
    """None si l'analyse peut être révisée (exportée, version approuvée enregistrée), sinon la raison lisible."""
    sortie = sortie or SORTIE
    if not ID_RUN.fullmatch(run_id or "") or not (sortie / "reprise" / f"{run_id}.json").is_file():
        return "analyse inconnue"
    if run_id in _ACTIFS:
        return "les agents travaillent encore sur cette analyse"
    if _meta(sortie, run_id).get("en_place"):   # le projet contient déjà la version approuvée : copie en double
        return ("cette analyse a été importée directement dans votre projet : déposez le projet modifié pour le "
                "compléter, ou révisez une analyse exportée en copie")
    vue = lire(run_id, sortie)
    if vue["en_pause"] or vue["statut"] not in STATUTS_REVISABLES:
        return "seule une analyse exportée peut être révisée ; avant l'export, demandez une correction"
    if not (sortie / run_id / "etat_approuve.json").is_file():
        return "version approuvée introuvable (etat_approuve.json)"
    return None


def cas_revision(run_id: str, demande: str, sortie: pathlib.Path | None = None, *,
                 portee: str = "modele") -> tuple[dict, str | None]:
    """Cas d'une révision (orchestration.revision) et modèle Capella d'origine, où la révision écrit une nouvelle
    copie. portee : "modele" (défaut) ou "redaction" (prose de la spécification seulement ; ValueError lisible si la
    spécification précédente est absente)."""
    sortie = sortie or SORTIE
    raison = revisable(run_id, sortie)
    if raison:
        raise ValueError(f"révision impossible : {raison}")
    meta = _meta(sortie, run_id)
    return cas_de_revision(meta, sortie / run_id, run_id, demande, portee=portee), meta.get("modele")


def reviser(run_id: str, demande: str, llm: str | None = None, sortie: pathlib.Path | None = None,
            suivi: Callable[[str], None] | None = None, au_depart: Callable[[str], None] | None = None,
            pas_a_pas: bool = False, *, portee: str = "modele") -> str:
    """Révise une analyse exportée : nouvelle analyse qui repart de sa version approuvée avec la demande de
    l'ingénieur, jusqu'à la pause humaine ; l'origine et ses fichiers restent intacts, et la révision n'est
    exportée (nouvelle copie, nouvelle spécification) qu'après un nouvel accord. llm : celui de l'origine par
    défaut. portee="redaction" : modèle, exigences, liens et contraintes inchangés, seule la prose est réécrite ;
    le pas à pas est alors ignoré (rien à valider étape par étape). Renvoie l'identifiant de la révision."""
    sortie = sortie or SORTIE
    cas, modele = cas_revision(run_id, demande, sortie, portee=portee)
    meta = _meta(sortie, run_id)
    return lancer(cas, llm or meta["llm"], modele=modele, max_corrections=meta.get("max_corrections", 3),
                  sortie=sortie, en_place=False, suivi=suivi, au_depart=au_depart,
                  pas_a_pas=pas_a_pas and portee == "modele")


def etat_run(run_id: str, sortie: pathlib.Path | None = None) -> str:
    """inconnu, en_cours (les agents travaillent, dans un autre onglet ou une page d'avant le rechargement),
    en_pause (attend l'ingénieur), interrompu (agents arrêtés en cours de route : page rechargée, message envoyé
    pendant le travail, erreur) ou termine."""
    sortie = sortie or SORTIE
    if not ID_RUN.fullmatch(run_id or "") or not (sortie / "reprise" / f"{run_id}.json").is_file():
        return "inconnu"
    if run_id in _ACTIFS:
        return "en_cours"
    g, _, config = _graphe(_meta(sortie, run_id), sortie, run_id, agents=False)
    instantane = g.get_state(config)
    if any(t.interrupts for t in instantane.tasks):
        return "en_pause"
    return "interrompu" if instantane.next else "termine"


def poursuivre(run_id: str, sortie: pathlib.Path | None = None, suivi: Callable[[str], None] | None = None) -> None:
    """Reprend un run interrompu là où il s'est arrêté (dernière étape enregistrée), jusqu'à la pause ou la fin."""
    sortie = sortie or SORTIE
    g, _, config = _graphe(_meta(sortie, run_id), sortie, run_id)
    _derouler(g, None, config, suivi)


def decider(run_id: str, verdict: str, commentaire: str = "",
            sortie: pathlib.Path | None = None, suivi: Callable[[str], None] | None = None) -> None:
    """Reprend le run à la pause humaine avec la décision de l'ingénieur."""
    sortie = sortie or SORTIE
    if verdict not in ("accord", "refus"):
        raise ValueError(f"verdict attendu accord ou refus, reçu {verdict!r}")
    g, _, config = _graphe(_meta(sortie, run_id), sortie, run_id)
    _derouler(g, Command(resume={"verdict": verdict, "commentaire": commentaire}), config, suivi)


def lire(run_id: str, sortie: pathlib.Path | None = None) -> dict:
    """État du run pour l'affichage : en pause (à valider) ou terminé (statut, fichiers, journal)."""
    sortie = sortie or SORTIE
    g, _, config = _graphe(_meta(sortie, run_id), sortie, run_id, agents=False)
    instantane = g.get_state(config)
    valeurs = instantane.values
    pauses = [i.value for t in instantane.tasks for i in t.interrupts]
    return {"en_pause": bool(pauses), "pause": pauses[0] if pauses else None,
            # « sa » : génération pas à pas, analyse système à valider avant les exigences ; sinon « finale »
            "etape": (pauses[0].get("etape") or "finale") if pauses else None,
            "pas_a_pas": bool(valeurs.get("pas_a_pas")),
            "statut": valeurs.get("statut"), "etat": valeurs.get("etat"), "journal": valeurs.get("journal", []),
            "fichiers": valeurs.get("fichiers", []), "corrections": valeurs.get("corrections", 0),
            "refus": valeurs.get("refus", 0), "max_corrections": valeurs.get("max_corrections", 3),
            "consommation": valeurs.get("consommation", []), "llm": _meta(sortie, run_id).get("llm")}


def utilisation(llm: str) -> dict | None:
    """SF7 : encart « Utilisation du LLM » de la barre latérale pour le LLM choisi (bilan du mois et textes), None
    pour le LLM « faux », un modèle local ou un nom inconnu : rien à afficher."""
    if llm == "faux":
        return None
    try:
        nom = quota.plateforme(resoudre(llm)["url"])
    except ValueError:
        return None
    if not nom:
        return None
    b = quota.bilan(nom)
    return {**b, **quota.lignes_lisibles(b)}


def ligne_consommation(vue: dict | None) -> str | None:
    """Ligne discrète sous la bulle : consommation de l'analyse jusqu'ici (appels, tokens). Rien en LLM « faux »."""
    if not vue or vue.get("llm") in (None, "faux") or not vue.get("consommation"):
        return None
    appels = vue["consommation"]
    tokens = sum(c.get("entree", 0) + c.get("sortie", 0) for c in appels)
    estime = " (estimés)" if any(c.get("estime") for c in appels) else ""
    return (f"Cette analyse : {accord(len(appels), 'appel')} au LLM, {quota.nombre(tokens)} tokens{estime}")


def reimporter(run_id: str, sortie: pathlib.Path | None = None) -> tuple[list[str], bool]:
    """Relance l'import dans Capella de la copie d'un run déjà exporté (Capella fermé entre-temps, par exemple),
    sans rappeler les agents ni refaire l'export. Renvoie les lignes de journal SF5 et la réussite."""
    from orchestration.noeuds import importer_dans_capella
    aird = next((f for f in lire(run_id, sortie)["fichiers"] if f.endswith(".aird")), None)
    if aird is None:
        raise ValueError("ce run n'a pas de copie Capella à importer")
    modele = _meta(sortie or SORTIE, run_id).get("modele")   # modèle d'origine : ses erreurs ne sont pas comptées
    lignes, ok = importer_dans_capella(pathlib.Path(aird), pathlib.Path(modele) if modele else None)
    return lignes or ["SF5 : import automatique non configuré (CAPELLA_HOME et CAPELLA_WORKSPACE dans .env)"], ok


def archive_copie(aird: str | pathlib.Path) -> bytes:
    """Dossier de la copie Capella en zip (le .aird seul ne s'ouvre pas sans son .capella et son .afm)."""
    dossier = pathlib.Path(aird).parent
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(dossier.rglob("*")):
            if f.is_file():
                z.write(f, pathlib.Path(dossier.name) / f.relative_to(dossier))
    return tampon.getvalue()


def anomalies_groupees(anomalies: list[dict], etat: dict) -> list[dict]:
    """Anomalies SF3 regroupées par code et message : un même défaut sur plusieurs éléments (« FCT-001 est
    décomposée » sur 4 échanges) est lu une fois, avec la liste des éléments concernés et leur nom (où les
    retrouver : onglets de la proposition). Ordre du rapport conservé."""
    noms = {e["id"]: e.get("nom", "") for champ in ("capacites", "fonctions", "echanges", "chaines", "exigences",
                                                     "contraintes") for e in etat.get(champ, [])}
    groupes: dict[tuple, dict] = {}
    for a in anomalies:
        cle = (a["code"], a["message"], bool(a.get("preexistante")))
        g = groupes.setdefault(cle, {"code": a["code"], "message": a["message"], "niveau": a.get("niveau", ""),
                                     "preexistante": bool(a.get("preexistante")), "elements": []})
        g["elements"].append(f'{a["element"]} {noms.get(a["element"], "")}'.rstrip())
    return list(groupes.values())


def tableaux(etat: dict) -> dict[str, list[dict]]:
    """Lignes à afficher par onglet ; les exigences portent leurs fonctions sources (critère soutenance 2)."""
    fct = {f["id"]: f["nom"] for f in etat.get("fonctions", [])}
    sources: dict[str, list[str]] = {}
    for l in etat.get("liens", []):
        sources.setdefault(l["exigence"], []).append(f'{l["fonction"]} {fct.get(l["fonction"], "?")}')
    return {
        "Capacités": [{"id": c["id"], "nom": c["nom"], "fonctions": ", ".join(c["fonctions"])}
                      for c in etat.get("capacites", [])],
        "Fonctions": [{"id": f["id"], "nom": f["nom"], "allouée à": f.get("allouee_a", ""),
                       "parent": f.get("parent") or ""} for f in etat.get("fonctions", [])],
        "Échanges": [{"id": e["id"], "nom": e["nom"], "source": f'{e["source_fct"]} {fct.get(e["source_fct"], "?")}',
                      "cible": f'{e["cible_fct"]} {fct.get(e["cible_fct"], "?")}'} for e in etat.get("echanges", [])],
        "Chaînes": [{"id": c["id"], "nom": c["nom"], "fonctions": " > ".join(c["fonctions"])}
                    for c in etat.get("chaines", [])],
        "Exigences": [{"id": r["id"], "texte": r["texte"], "fonctions sources": " ; ".join(sources.get(r["id"], []))
                       or "AUCUNE"} for r in etat.get("exigences", [])],
        "Contraintes": [{"id": c["id"], "texte": c["texte"], "origine": c.get("origine") or "",
                         "éléments contraints": " ; ".join(c.get("elements", [])) or "AUCUN"}
                        for c in etat.get("contraintes", [])],
    }


# Historique des analyses (barre latérale) : un run = une analyse. Sa conversation (bulles, propositions affichées,
# décisions) est enregistrée à côté de ses paramètres, sorties/reprise/<id>_conversation.json, pour être relue telle
# quelle ; un run lancé en ligne de commande, sans conversation, est reconstitué depuis son cas et son état.
STATUTS = {"en_pause": "en pause", "exporte": "exporté", "export_incomplet": "export incomplet",
           "refuse": "refusé", "echec": "échec", "interrompu": "interrompu"}
ID_RUN = re.compile(r"[0-9A-Za-z_-]{1,64}")   # identifiant sûr dans un chemin (pas de « .. » ni de « / »)


def _fichier_conversation(sortie: pathlib.Path, run_id: str) -> pathlib.Path:
    return sortie / "reprise" / f"{run_id}_conversation.json"


def enregistrer_conversation(run_id: str, messages: list[dict], sortie: pathlib.Path | None = None) -> None:
    """Bulles de la conversation d'un run (texte, propositions affichées, décisions), pour la relire depuis
    l'historique. Écriture dans un fichier temporaire puis renommage : jamais de fichier à moitié écrit."""
    sortie = sortie or SORTIE
    if not ID_RUN.fullmatch(run_id) or not (sortie / "reprise" / f"{run_id}.json").is_file():
        return
    chemin = _fichier_conversation(sortie, run_id)
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_text(json.dumps(messages, ensure_ascii=False, default=str), encoding="utf-8")
    temporaire.replace(chemin)


def _texte_du_cas(meta: dict, cas: dict) -> str:
    """Message de l'ingénieur reconstitué pour un run sans conversation enregistrée (lancé par run.py)."""
    chemin = pathlib.Path(meta["cas"])
    if chemin.parent.resolve() == DEFINITIONS.resolve():
        return f"Cas prêt : {chemin.stem}"
    lignes = [cas.get("besoin") or ""] + [f"- {e}" for e in cas.get("exigences_fournies", [])]
    return "\n".join(l for l in lignes if l)


def _cle_vue(v: dict | None) -> tuple:
    v = v or {}
    return v.get("en_pause"), v.get("statut"), v.get("corrections"), v.get("refus")


def conversation(run_id: str, sortie: pathlib.Path | None = None) -> list[dict]:
    """Bulles d'une analyse rouverte depuis l'historique ou après un rechargement de la page. Aucun agent n'est
    appelé (lecture de l'état seulement). Conversation absente ou illisible : reconstituée depuis le cas. Si le run
    a avancé ailleurs (décision en ligne de commande, autre onglet), son état actuel est ajouté à la fin."""
    sortie = sortie or SORTIE
    meta = _meta(sortie, run_id)
    try:
        messages = json.loads(_fichier_conversation(sortie, run_id).read_text(encoding="utf-8"))
        if not (isinstance(messages, list) and all(isinstance(m, dict) and m.get("role") in ("user", "assistant")
                                                   for m in messages)):
            raise ValueError("conversation mal formée")
    except (OSError, ValueError):
        cas = json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))
        messages = [{"role": "user", "texte": _texte_du_cas(meta, cas)}]
    messages = [{"texte": "", "run_id": None, "etapes": [], "vue": None, "dicte": False, "fichiers": [],
                 "extrait": "", **m} for m in messages]
    actuelle = lire(run_id, sortie)
    vues = [m["vue"] for m in messages if m.get("vue") and m.get("run_id") == run_id]
    affichable = actuelle["en_pause"] or actuelle["statut"] in ("exporte", "export_incomplet", "refuse", "echec")
    if affichable and (not vues or _cle_vue(vues[-1]) != _cle_vue(actuelle)):
        messages.append({"role": "assistant", "run_id": run_id, "vue": actuelle, "etapes": [], "dicte": False,
                         "fichiers": [], "extrait": "",
                         "texte": "Voici l'analyse rouverte." if not vues else
                         "Cette analyse a avancé hors de cette conversation (ligne de commande ou autre onglet) : "
                         "voici son état actuel."})
    return messages


def titre_lisible(texte: str, longueur: int = 60) -> str:
    """Début d'un besoin pour l'historique : première phrase, coupée entre deux mots."""
    texte = " ".join((texte or "").split())
    texte = FIN_PHRASE.split(texte)[0].rstrip(" .") if texte else ""
    if len(texte) <= longueur:
        return texte
    return texte[:longueur].rsplit(" ", 1)[0].rstrip(" ,;:") + "..."


def _resume_run(sortie: pathlib.Path, run_id: str, graphe) -> dict:
    meta = _meta(sortie, run_id)
    cas = json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))
    instantane = graphe.get_state({"configurable": {"thread_id": run_id}})
    valeurs = instantane.values or {}
    pauses = [i.value for t in instantane.tasks for i in t.interrupts]
    if pauses:
        statut = "en_pause"
    elif not valeurs:
        statut = "echec"   # arrêté avant la première étape enregistrée
    elif instantane.next:
        statut = "interrompu"
    else:
        statut = valeurs.get("statut") if valeurs.get("statut") in STATUTS else "echec"
    etat = (pauses[0].get("etat") if pauses and isinstance(pauses[0], dict) else None) or valeurs.get("etat") or {}
    titre = (meta.get("titre") or etat.get("titre") or titre_lisible(cas.get("besoin", ""))
             or titre_lisible(" ".join(cas.get("exigences_fournies", [])[:1]))
             or pathlib.Path(meta["cas"]).stem)
    if instantane.created_at:
        date = datetime.datetime.fromisoformat(instantane.created_at).astimezone()
    else:
        date = datetime.datetime.fromtimestamp((sortie / "reprise" / f"{run_id}.json").stat().st_mtime).astimezone()
    return {"id": run_id, "date": date, "titre": titre, "scenario": cas.get("scenario", "?"), "statut": statut,
            "libelle": STATUTS[statut]}


def lister_runs(sortie: pathlib.Path | None = None, limite: int | None = None) -> list[dict]:
    """Analyses passées, de la plus récente (dernière étape enregistrée) à la plus ancienne : id, date, titre
    (renommage de l'ingénieur, sinon titre proposé par l'agent SA, sinon début du besoin), scénario, statut (clé de
    STATUTS) et son libellé. Un run aux fichiers partiels ou corrompus est ignoré. Aucun agent n'est appelé."""
    sortie = sortie or SORTIE
    dossier = sortie / "reprise"
    if not dossier.is_dir():
        return []
    graphe = None
    runs = []
    for meta in dossier.glob("*.json"):
        run_id = meta.stem
        if not ID_RUN.fullmatch(run_id) or run_id.endswith(("_cas", "_conversation")):
            continue
        try:
            if graphe is None:   # un seul graphe pour lire tous les états : seule sa structure sert ici
                graphe = construire_graphe(FauxLLM(reponses={}), sortie, checkpointer=_points(sortie))
            runs.append(_resume_run(sortie, run_id, graphe))
        except Exception:   # paramètres ou cas illisibles, état SQLite corrompu : run ignoré, liste conservée
            continue
    runs.sort(key=lambda r: r["date"], reverse=True)
    return runs[:limite] if limite else runs


def jour_lisible(date: datetime.datetime, aujourd_hui: datetime.date | None = None) -> str:
    """Regroupement de l'historique : « Aujourd'hui », « Hier », sinon la date (« 14/10/2026 »)."""
    ecart = ((aujourd_hui or datetime.date.today()) - date.date()).days
    return {0: "Aujourd'hui", 1: "Hier"}.get(ecart, date.strftime("%d/%m/%Y"))


def renommer(run_id: str, titre: str, sortie: pathlib.Path | None = None) -> None:
    """Titre choisi par l'ingénieur pour l'historique (vide : retour au titre automatique)."""
    sortie = sortie or SORTIE
    meta = _meta(sortie, run_id)
    if titre.strip():
        meta["titre"] = " ".join(titre.split())
    else:
        meta.pop("titre", None)
    (sortie / "reprise" / f"{run_id}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False),
                                                       encoding="utf-8")


def supprimer(run_id: str, sortie: pathlib.Path | None = None) -> list[str]:
    """Supprime une analyse : ses paramètres, le cas écrit dans le chat, sa conversation, son état dans
    reprise.sqlite et son dossier sorties/<id>. Rien hors de sorties/ : une copie déjà importée dans le workspace
    Capella reste. Les sauvegardes d'un import direct (sauvegarde_<projet>_<date>) sont gardées : seule copie du
    projet de l'ingénieur d'avant l'écriture. Le projet Capella déposé dans le chat pour cette analyse
    (sorties/projets/<id>) est effacé aussi, sauf si une autre analyse s'en sert : sinon une copie du modèle de
    l'ingénieur restait sur le disque après la suppression (audit du 08/11). Renvoie les chemins gardés."""
    sortie = sortie or SORTIE
    if not ID_RUN.fullmatch(run_id) or not (sortie / "reprise" / f"{run_id}.json").is_file():
        raise ValueError(f"aucune analyse {run_id!r}")
    depose = _projet_depose(sortie, run_id)
    _points(sortie).delete_thread(run_id)
    for suffixe in ("", "_cas", "_conversation"):
        (sortie / "reprise" / f"{run_id}{suffixe}.json").unlink(missing_ok=True)
    gardes = []
    dossier = sortie / run_id
    if dossier.is_dir():
        for element in dossier.iterdir():
            if element.is_dir() and element.name.startswith("sauvegarde_"):
                gardes.append(str(element))
            elif element.is_dir():
                shutil.rmtree(element)
            else:
                element.unlink()
        if not gardes:
            dossier.rmdir()
    if depose and not any(_projet_depose(sortie, m.stem) == depose for m in (sortie / "reprise").glob("*.json")
                          if ID_RUN.fullmatch(m.stem) and not m.stem.endswith(("_cas", "_conversation"))):
        shutil.rmtree(depose, ignore_errors=True)
    _LLMS.pop(run_id, None)
    return gardes


def _projet_depose(sortie: pathlib.Path, run_id: str) -> pathlib.Path | None:
    """Dossier sorties/projets/<id> du projet Capella déposé pour une analyse, s'il y en a un."""
    try:
        modele = _meta(sortie, run_id).get("modele")
        if not modele:
            return None
        relatif = pathlib.Path(modele).resolve().relative_to((sortie / "projets").resolve())
    except (OSError, ValueError, AttributeError):
        return None
    return (sortie / "projets" / relatif.parts[0]) if len(relatif.parts) > 1 else None


def preference(cle: str, sortie: pathlib.Path | None = None) -> bool:
    """Préférence d'affichage gardée entre deux lancements (sorties/preferences_interface.json)."""
    fichier = (sortie or SORTIE) / "preferences_interface.json"
    try:
        return bool(json.loads(fichier.read_text(encoding="utf-8")).get(cle))
    except (OSError, ValueError, AttributeError):
        return False


def regler_preference(cle: str, valeur: bool, sortie: pathlib.Path | None = None) -> None:
    fichier = (sortie or SORTIE) / "preferences_interface.json"
    try:
        prefs = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prefs = {}
    if not isinstance(prefs, dict):   # fichier abîmé ou modifié à la main
        prefs = {}
    prefs[cle] = valeur
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps(prefs, ensure_ascii=False, indent=1), encoding="utf-8")
