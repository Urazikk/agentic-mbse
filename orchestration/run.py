"""Lancer la chaîne sur un cas.
Usage :
  python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json
  python -m orchestration.run --cas ... --auto accord      # sans saisie (démo, CI)
  python -m orchestration.run --cas ... --llm faux         # sans réseau ni clé API
  python -m orchestration.run --cas ... --llm faux --reponses orchestration/reponses_faux_llm/scenarios/s2_forme.json
  python -m orchestration.run --cas ... --llm faux --decisions "refus:ajouter une fonction,accord"
  python -m orchestration.run --cas cas/definitions/ife_s3.json --llm faux   # S3 : compléter IFE
  python -m orchestration.run --cas cas/definitions/ife_s1.json --llm faux   # S1 : consigne seule
  python -m orchestration.run --cas ... --modele cas/modeles/vide/empty.aird   # + copie Capella
  python -m orchestration.run --cas ... --modele ~/capella/Projet/Projet.aird --en-place
                                                            # import direct après accord (sauvegarde avant)
  python -m orchestration.run --cas ... --differer          # s'arrêter à la validation humaine
  python -m orchestration.run --cas ... --pas-a-pas         # valider l'analyse système avant les exigences
  python -m orchestration.run --reprendre 1a2b3c4d          # la reprendre plus tard, sans rappeler les agents
  python -m orchestration.run --reviser 1a2b3c4d --demande "Ajouter ..."   # réviser une analyse exportée
LLM par défaut : gemini-lite (Gemini, gratuit, depuis le 29/11) ; codestral (Mistral) avec une clé facturée.
Les clés API sont lues dans .env (voir .env.exemple).
"""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import uuid
from dotenv import load_dotenv
from langgraph.types import Command
from cas.comparateur import comparer
from sf3.etat import EtatSRD
from .faux_llm import REPONSES
from .graphe import construire_graphe
from .llm import PAR_DEFAUT, creer_llm, erreur_api
from .noeuds import specification_markdown
from .revision import afficher_modifications, cas_de_revision


def afficher(pause: dict, dossier: pathlib.Path | None = None) -> None:
    """Résumé de la proposition à la pause ; la proposition complète est écrite dans dossier/proposition.md pour
    être lue avant de répondre (sans elle, l'accord se donnait sur de simples compteurs)."""
    e = pause["etat"]
    sa = pause.get("etape") == "sa"   # génération pas à pas : l'analyse système seule, avant l'agent Exigences
    if sa:
        print("\nÉtape 1 sur 2 : analyse système à valider. Votre accord lance l'agent Exigences sur cette SA ; "
              "rien n'est écrit avant la validation finale.")
    print(f"\n{len(e['capacites'])} capacités, {len(e['fonctions'])} fonctions, {len(e['echanges'])} échanges"
          + ("" if sa else f", {len(e['exigences'])} exigences, {len(e['liens'])} liens"))
    modifications = afficher_modifications(pause)   # révision : écarts avec la version approuvée
    for ligne in modifications:
        print(ligne)
    for a in pause["anomalies"]:
        print(f"  [{a['code']}] {a['element']} : {a['message']}"
              + (" (déjà dans le modèle d'entrée)" if a.get("preexistante") else "")
              + (" (analyse système validée : pas corrigée automatiquement)" if a.get("sa_validee") else ""))
    if dossier is not None:
        dossier.mkdir(parents=True, exist_ok=True)
        anomalies = [f"- [{a['code']}] {a['element']} : {a['message']}" for a in pause["anomalies"]]
        titre = ("# Analyse système à valider (étape 1 sur 2 : les exigences viendront après votre accord ; rien "
                 "n'est encore écrit)" if sa else "# Proposition à valider (rien n'est encore écrit)")
        texte = specification_markdown(EtatSRD.model_validate(e)).replace("# Spécification système", titre, 1)
        if modifications:
            texte = texte.replace("\n## Capacités", "\n## Révision\n" + "\n".join(
                f"- {x.strip()}" for x in modifications) + "\n\n## Capacités", 1)
        (dossier / "proposition.md").write_text(texte + ("\n## Anomalies restantes\n" + "\n".join(anomalies) + "\n"
                                                        if anomalies else ""), encoding="utf-8")
        print(f"Proposition complète à relire : {dossier / 'proposition.md'}")


def lire_decisions(texte: str | None) -> list[dict]:
    """'refus:ajouter une fonction, puis la tester,accord' -> décisions à rejouer dans l'ordre aux pauses humaines.
    Une virgule ne sépare deux décisions que devant accord ou refus : un commentaire peut en contenir."""
    decisions = []
    for brut in filter(None, (x.strip() for x in re.split(r",(?=\s*(?:accord|refus)\b)", texte or ""))):
        verdict, _, commentaire = brut.partition(":")
        if verdict.strip() not in ("accord", "refus"):
            raise SystemExit(f"Erreur : décision {brut!r}, attendu accord ou refus[:commentaire]")
        decisions.append({"verdict": verdict.strip(), "commentaire": commentaire.strip()})
    return decisions


def demander(auto: str | None, decisions: list[dict] | None = None, differer: bool = False) -> dict | None:
    """Décision humaine à la pause. None : validation reportée (reprise plus tard avec --reprendre)."""
    if decisions:
        d = decisions.pop(0)
        print(f"Décision scriptée : {d['verdict']} {d['commentaire']}".rstrip())
        return d
    if auto:
        return {"verdict": auto, "commentaire": "mode automatique"}
    if differer:
        return None
    verdict = ""
    while verdict not in ("accord", "refus", "plus tard"):
        verdict = input("Verdict (accord / refus / plus tard) : ").strip().lower()
    if verdict == "plus tard":
        return None
    return {"verdict": verdict, "commentaire": input("Commentaire : ").strip()}


def points_de_reprise(sortie: pathlib.Path):
    """Checkpointer SQLite : l'état du graphe survit à l'arrêt du programme (reprise d'une validation)."""
    import sqlite3
    from langgraph.checkpoint.sqlite import SqliteSaver
    sortie.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(sortie / "reprise.sqlite", check_same_thread=False))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cas", help="définition du cas (obligatoire sauf avec --reprendre)")
    p.add_argument("--llm", default=PAR_DEFAUT, help="faux ou un nom de benchmark/fournisseurs.py")
    p.add_argument("--reponses", help="jeu de réponses du faux LLM (défaut selon le scénario)")
    p.add_argument("--sortie", default="sorties")
    p.add_argument("--modele", help=".aird Capella : l'état approuvé est écrit dans une copie")
    p.add_argument("--en-place", action="store_true",
                   help="avec --modele : import automatique dans le projet lui-même après accord, "
                        "le projet étant sauvegardé avant écriture (sinon : copie)")
    p.add_argument("--max-corrections", type=int, default=3)
    p.add_argument("--auto", choices=["accord", "refus"])
    p.add_argument("--decisions", help="décisions rejouées dans l'ordre, ex. 'refus:ajouter X,accord' "
                                        "(ensuite --auto ou saisie)")
    p.add_argument("--differer", action="store_true",
                   help="s'arrêter à la pause humaine (après les --decisions) ; reprendre avec --reprendre")
    p.add_argument("--reprendre", metavar="RUN_ID", help="reprendre un run arrêté à la pause humaine")
    p.add_argument("--reviser", metavar="RUN_ID", help="réviser une analyse exportée : nouvelle analyse qui repart de "
                   "sa version approuvée, avec --demande ; l'origine n'est pas modifiée")
    p.add_argument("--demande", help="avec --reviser : ce qu'il faut changer (SA, exigences ou spécification)")
    p.add_argument("--portee", choices=("modele", "redaction"), default="modele",
                   help="avec --reviser : modele (défaut, agents SA et Exigences) ou redaction (prose de la "
                        "spécification seulement, modèle inchangé, pas à pas ignoré)")
    p.add_argument("--pas-a-pas", action="store_true",
                   help="génération pas à pas : pause après l'agent SA pour valider l'analyse système avant que "
                        "l'agent Exigences ne travaille dessus (puis validation finale, comme sans l'option)")
    a = p.parse_args()
    load_dotenv()

    sortie = pathlib.Path(a.sortie)
    if a.reprendre:
        run_id = a.reprendre
        chemin_meta = sortie / "reprise" / f"{run_id}.json"
        if not chemin_meta.is_file():
            raise SystemExit(f"Erreur : aucun run {run_id!r} à reprendre dans {sortie}")
        meta = json.loads(chemin_meta.read_text(encoding="utf-8"))
    elif a.reviser:
        chemin_origine = sortie / "reprise" / f"{a.reviser}.json"
        if not re.fullmatch(r"[0-9A-Za-z_-]{1,64}", a.reviser) or not chemin_origine.is_file():
            raise SystemExit(f"Erreur : aucun run {a.reviser!r} à réviser dans {sortie}")
        origine = json.loads(chemin_origine.read_text(encoding="utf-8"))
        try:
            cas_brut = cas_de_revision(origine, sortie / a.reviser, a.reviser, a.demande or "", portee=a.portee)
        except ValueError as e:
            raise SystemExit(f"Erreur : {e}") from None
        run_id = uuid.uuid4().hex[:8]
        (sortie / "reprise").mkdir(parents=True, exist_ok=True)
        chemin_cas = sortie / "reprise" / f"{run_id}_cas.json"
        chemin_cas.write_text(json.dumps(cas_brut, ensure_ascii=False, indent=2), encoding="utf-8")
        meta = {"cas": str(chemin_cas), "llm": a.llm if a.llm != PAR_DEFAUT else origine["llm"],
                "modele": origine.get("modele"), "en_place": False,
                "max_corrections": origine.get("max_corrections", a.max_corrections),
                "pas_a_pas": a.pas_a_pas and a.portee == "modele",
                "reponses": str(a.reponses or origine.get("reponses") or reponses_par_defaut(chemin_cas, cas_brut))}
        (sortie / "reprise" / f"{run_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"Révision {run_id} de l'analyse {a.reviser} : {cas_brut['revision']['demande']}")
    else:
        if not a.cas:
            raise SystemExit("Erreur : --cas est obligatoire (sauf avec --reprendre ou --reviser)")
        run_id = uuid.uuid4().hex[:8]
        cas_brut = json.loads(pathlib.Path(a.cas).read_text(encoding="utf-8"))
        if a.en_place and not a.modele:
            raise SystemExit("Erreur : --en-place demande --modele")
        meta = {"cas": a.cas, "llm": a.llm, "modele": a.modele, "en_place": a.en_place,
                "max_corrections": a.max_corrections, "pas_a_pas": a.pas_a_pas,
                "reponses": str(a.reponses or reponses_par_defaut(pathlib.Path(a.cas), cas_brut))}
        (sortie / "reprise").mkdir(parents=True, exist_ok=True)
        (sortie / "reprise" / f"{run_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    decisions = lire_decisions(a.decisions)
    if meta.get("en_place") and (a.auto == "accord" or any(d["verdict"] == "accord" for d in decisions)):
        raise SystemExit("Erreur : l'import direct écrit dans votre projet Capella ; l'accord se donne après lecture "
                         "de la proposition (saisie, ou --differer puis --reprendre), jamais à l'avance")
    cas = json.loads(pathlib.Path(meta["cas"]).read_text(encoding="utf-8"))
    if meta["llm"] == "faux" and (avis := avis_demonstration(meta["cas"], meta["reponses"])):
        print(avis)
    try:
        llm = creer_llm(meta["llm"], reponses_faux=meta["reponses"])
    except (ValueError, RuntimeError) as e:
        raise SystemExit(f"Erreur : {e}") from None
    graphe = construire_graphe(llm, sortie / run_id, checkpointer=points_de_reprise(sortie),
                               modele=meta["modele"], en_place=meta.get("en_place", False))
    config = {"configurable": {"thread_id": run_id}}

    if a.reprendre:
        instantane = graphe.get_state(config)
        if not instantane.next:
            raise SystemExit(f"Rien à reprendre : le run {run_id} est terminé "
                             f"(statut {instantane.values.get('statut')})")
        pauses = [i for t in instantane.tasks for i in t.interrupts]
        print(f"Reprise du run {run_id} ({meta['cas']}, LLM {meta['llm']})")
        res = {"__interrupt__": pauses} if pauses else graphe.invoke(None, config)
    else:
        res = graphe.invoke({"cas": cas, "max_corrections": meta["max_corrections"],
                             "pas_a_pas": meta.get("pas_a_pas", False)}, config)
    while "__interrupt__" in res:
        afficher(res["__interrupt__"][0].value, sortie / run_id)
        decision = demander(a.auto, decisions, a.differer)
        if decision is None:
            option = f" --sortie {a.sortie}" if a.sortie != "sorties" else ""
            print(f"Validation reportée. Reprendre avec : python -m orchestration.run --reprendre {run_id}{option}")
            raise SystemExit(0)
        res = graphe.invoke(Command(resume=decision), config)

    print("\n".join(res.get("journal", [])))
    print(f"Bilan : {res.get('corrections', 0)} tour(s) de correction, "
          f"{res.get('reparations', 0)} réparation(s) automatique(s)")
    print("Statut :", res.get("statut"))
    for f in res.get("fichiers", []):
        print("Fichier :", f)
    consommation(res.get("consommation", []), sortie / run_id)
    if cas.get("reference") and res.get("statut") == "exporte":
        evaluer(cas["reference"], res["etat"], sortie / run_id)
    raise SystemExit(0 if res.get("statut") == "exporte" else 1)


def reponses_par_defaut(chemin_cas: pathlib.Path, cas: dict) -> pathlib.Path:
    """Jeu du faux LLM : celui qui porte le nom du cas s'il existe, sinon celui du scénario."""
    propre = REPONSES / f"{chemin_cas.stem}.json"
    if propre.is_file():
        return propre
    return REPONSES / {"S1": "ife_s1.json", "S3": "ife_s3.json"}.get(cas.get("scenario"), "drone_s2.json")


# Sujets des jeux de secours du faux LLM (rejoués quand le cas n'a pas de jeu à son nom)
SUJETS_REPONSES = {"ife_s1": "système de divertissement à bord d'un avion, IFE",
                   "ife_s3": "système de divertissement à bord d'un avion, IFE",
                   "drone_s2": "drone de l'équipe"}


def avis_demonstration(chemin_cas: str | pathlib.Path, reponses: str | pathlib.Path) -> str | None:
    """Faux LLM : message clair quand le jeu rejoué a été enregistré pour un autre sujet que le cas (jeu de secours
    du scénario : projet déposé, cas sans jeu à son nom, exigences tapées dans le chat). None si le jeu est celui du
    cas (même nom, ou cas dont il est une variante : drone_s2_provisoire et drone_s2) ou un jeu choisi par
    --reponses."""
    cas, jeu = pathlib.Path(chemin_cas).stem, pathlib.Path(reponses).stem
    if jeu not in SUJETS_REPONSES or cas == jeu or cas.startswith(jeu + "_"):
        return None
    return (f"Mode démonstration (LLM « faux », sans clé) : les réponses rejouées sont celles enregistrées pour le "
            f"cas {jeu} ({SUJETS_REPONSES[jeu]}), sans rapport avec ce sujet. Pour analyser votre système, "
            "configurez une clé API Mistral.")


def consommation(appels: list[dict], dossier: pathlib.Path) -> None:
    """SF7 : tokens consommés par agent, pour suivre les quotas gratuits."""
    if not appels:
        return
    total = {"appels": len(appels), "entree": sum(c["entree"] for c in appels),
             "sortie": sum(c["sortie"] for c in appels), "estime": any(c["estime"] for c in appels),
             "par_agent": {}}
    for c in appels:
        a = total["par_agent"].setdefault(c["agent"], {"appels": 0, "entree": 0, "sortie": 0})
        a["appels"] += 1
        a["entree"] += c["entree"]
        a["sortie"] += c["sortie"]
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "consommation.json").write_text(json.dumps(total, indent=2), encoding="utf-8")
    print(f"Consommation : {total['appels']} appels, {total['entree']} tokens en entrée, "
          f"{total['sortie']} en sortie" + (" (estimés)" if total["estime"] else ""))


def evaluer(reference: str, etat: dict, dossier: pathlib.Path) -> None:
    """Compare l'état approuvé à la référence du cas (rappel, précision, F1) et l'enregistre."""
    ref = EtatSRD.model_validate_json(pathlib.Path(reference).read_text(encoding="utf-8"))
    scores = comparer(ref, EtatSRD.model_validate(etat))
    scores.pop("paires_fonctions")
    (dossier / "evaluation.json").write_text(json.dumps(scores, indent=2), encoding="utf-8")
    for k, v in scores.items():
        print(f"Référence {k} : rappel {v['rappel']}, précision {v['precision']}, F1 {v['f1']}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        message = erreur_api(e)
        if message is None:
            raise
        raise SystemExit(f"Erreur LLM : {message}\n({type(e).__name__} : {e})") from e
