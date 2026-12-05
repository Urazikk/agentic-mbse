"""Rapport d'usage à renvoyer à l'équipe (livraison au tuteur Thales, 11/2026).

Résume chaque analyse enregistrée dans sorties/ par des mesures seulement : scénario, LLM, statut, durées (travail
des agents, relecture de l'ingénieur, lues dans l'historique LangGraph), corrections, refus, réparations, anomalies
restantes (codes), taille du modèle, appels et tokens, validation Capella. Aucun contenu : ni besoin, ni titre, ni
noms ou textes d'éléments, ni chemins ; les commentaires des refus seulement sur demande (--commentaires), car ils
peuvent citer le système étudié.

    python -m sf8.rapport_usage [--sortie sorties] [--commentaires]

écrit sorties/rapport_usage_<date>.json (à renvoyer) et .md (lisible), et affiche leurs chemins."""
import argparse
import datetime
import itertools
import json
import pathlib
import re
import statistics
from collections import Counter

from interface import session
from sf8 import VERSION

ANOMALIES_SF3 = re.compile(r"^SF3(?: \(analyse système\))? : (\d+) anomalie")   # pas à pas : contrôle de la SA seule
FINAUX = ("exporte", "export_incomplet", "refuse", "echec")   # statuts d'une analyse finie (sinon : etat_run)


def _chronologie(graphe, config) -> tuple[float, float, int]:
    """(secondes de travail des agents et du code, secondes de relecture de l'ingénieur, nombre de décisions) :
    un intervalle entre deux étapes enregistrées qui part de la pause humaine est du temps de relecture."""
    etapes = list(reversed(list(graphe.get_state_history(config))))
    machine = humain = 0.0
    decisions = 0
    for avant, apres in itertools.pairwise(etapes):
        ecart = (datetime.datetime.fromisoformat(apres.created_at)
                 - datetime.datetime.fromisoformat(avant.created_at)).total_seconds()
        if {"validation_humaine", "validation_sa"} & set(avant.next):   # pas à pas : relecture de la SA aussi
            humain += ecart
            decisions += 1
        else:
            machine += ecart
    return round(machine, 1), round(humain, 1), decisions


def resumer(run_id: str, sortie: pathlib.Path | None = None, commentaires: bool = False) -> dict:
    """Mesures d'une analyse, sans son contenu."""
    sortie = sortie or session.SORTIE
    meta = session._meta(sortie, run_id)
    graphe, cas, config = session._graphe(meta, sortie, run_id, agents=False)
    valeurs = graphe.get_state(config).values
    etat = valeurs.get("etat") or {}
    machine, humain, nb_decisions = _chronologie(graphe, config)
    fonctions = etat.get("fonctions", [])
    meres = {f.get("parent") for f in fonctions if f.get("parent")}
    journal = valeurs.get("journal", [])
    appels = valeurs.get("consommation", [])
    decisions = etat.get("decisions", [])
    resume = {
        "id": run_id,
        "date": session._resume_run(sortie, run_id, graphe)["date"].isoformat(timespec="seconds"),
        "scenario": etat.get("scenario") or cas.get("scenario"),
        "llm": meta.get("llm"),
        # le graphe dit « en_cours » tant que rien n'est fini : une analyse en pause ou interrompue l'est vraiment
        "statut": (valeurs.get("statut") if valeurs.get("statut") in FINAUX
                   else session.etat_run(run_id, sortie)),
        "duree_agents_s": machine,
        "duree_relecture_s": humain,
        "decisions": [d.get("verdict") for d in decisions] or nb_decisions,
        "corrections_auto": session.corrections_automatiques(journal),   # relances des agents par SF3
        "refus": valeurs.get("refus", 0),
        "reparations": valeurs.get("reparations", 0),
        "anomalies_par_controle": [int(m.group(1)) for m in map(ANOMALIES_SF3.match, journal) if m],
        "anomalies_restantes": dict(Counter(a["code"] for a in valeurs.get("anomalies", []))),
        "taille": {
            "exigences_fournies": len(cas.get("exigences_fournies", [])),
            "exigences": len(etat.get("exigences", [])),
            "contraintes": len(etat.get("contraintes", [])),
            "liens": len(etat.get("liens", [])),
            "capacites": len(etat.get("capacites", [])),
            "fonctions": len(fonctions),
            "fonctions_meres": len(meres),
            "fonctions_acteurs": sum(1 for f in fonctions if f.get("allouee_a", "Systeme") != "Systeme"),
            "echanges": len(etat.get("echanges", [])),
            "chaines": len(etat.get("chaines", [])),
            "elements_importes": sum(1 for cle in ("capacites", "fonctions", "echanges", "chaines", "exigences")
                                     for e in etat.get(cle, []) if e.get("source") == "import"),
        },
        "appels_llm": len(appels),
        "tokens": sum(c.get("entree", 0) + c.get("sortie", 0) for c in appels),
        "tokens_estimes": any(c.get("estime") for c in appels),
        "copie_capella": any(ligne.startswith("SF5 : copie Capella ") and " créés" in ligne for ligne in journal),
        "import_direct": bool(meta.get("en_place")),
        "validation_capella": ("0 erreur" if any("validation Capella : 0 erreur" in ligne for ligne in journal)
                               else "erreurs" if any(ligne.startswith("SF5 : import Capella :") for ligne in journal)
                               else "non lancée"),
        "consignes_personnalisees": any("consigne" in ligne and "personnalis" in ligne for ligne in journal),
        "pas_a_pas": bool(valeurs.get("pas_a_pas")),
        "validations_analyse_systeme": sum(ligne.startswith("SF4 : analyse système : ") for ligne in journal),
    }
    if commentaires:
        resume["commentaires_refus"] = [d.get("commentaire", "") for d in decisions if d.get("verdict") == "refus"]
    return resume


def _mediane(valeurs: list[float]) -> float | None:
    return round(statistics.median(valeurs), 1) if valeurs else None


def synthese(analyses: list[dict]) -> dict:
    """Chiffres d'ensemble sur les analyses faites avec un vrai LLM (le LLM « faux » rejoue des réponses
    enregistrées : ses durées et ses corrections ne disent rien de l'outil)."""
    reelles = [a for a in analyses if a["llm"] != "faux"]
    finies = [a for a in reelles if a["statut"] in ("exporte", "export_incomplet", "refuse")]
    codes = Counter()
    for a in reelles:
        codes.update(a["anomalies_restantes"])
    return {
        "analyses": len(analyses),
        "analyses_llm_reel": len(reelles),
        "par_scenario": dict(Counter(a["scenario"] for a in reelles)),
        "par_statut": dict(Counter(a["statut"] for a in reelles)),
        "exportees": sum(1 for a in finies if a["statut"] == "exporte"),
        "mediane_duree_agents_s": _mediane([a["duree_agents_s"] for a in reelles]),
        "mediane_duree_relecture_s": _mediane([a["duree_relecture_s"] for a in finies]),
        "mediane_corrections_auto": _mediane([a["corrections_auto"] for a in reelles]),
        "analyses_avec_refus": sum(1 for a in reelles if a["refus"]),
        "mediane_appels_llm": _mediane([a["appels_llm"] for a in reelles]),
        "mediane_tokens": _mediane([a["tokens"] for a in reelles]),
        "validation_capella": dict(Counter(a["validation_capella"] for a in reelles)),
        "anomalies_restantes_frequentes": dict(codes.most_common(8)),
    }


def rapport(sortie: pathlib.Path | None = None, commentaires: bool = False) -> dict:
    """Rapport complet : version de l'outil, une ligne par analyse lisible, synthèse."""
    sortie = sortie or session.SORTIE
    analyses = []
    for run in session.lister_runs(sortie):
        try:
            analyses.append(resumer(run["id"], sortie, commentaires))
        except Exception:   # analyse aux fichiers partiels : ignorée, comme dans l'historique
            continue
    return {"outil": "Agentic MBSE", "version": VERSION,
            "genere_le": datetime.datetime.now().isoformat(timespec="seconds"),
            "commentaires_inclus": commentaires, "synthese": synthese(analyses), "analyses": analyses}


def _duree(s: float | None) -> str:
    if s is None:
        return "-"
    m, s = divmod(round(s), 60)
    return f"{m} min {s:02d} s" if m else f"{s} s"


def _ou_tiret(v) -> str:
    return "-" if v is None else str(v)


def en_markdown(r: dict) -> str:
    """Version lisible du rapport, pour vérifier ce qui sera envoyé."""
    s = r["synthese"]
    lignes = [f"# Rapport d'usage Agentic MBSE {r['version']}", "",
              f"Généré le {r['genere_le']}. Mesures seulement : aucun besoin, titre, nom ou texte d'élément. "
              + ("Les commentaires des refus sont inclus." if r["commentaires_inclus"]
                 else "Commentaires des refus non inclus."), "",
              "## Synthèse (analyses avec un vrai LLM)", "",
              f"- Analyses : {s['analyses_llm_reel']} (sur {s['analyses']} au total), exportées : {s['exportees']}",
              f"- Par scénario : {s['par_scenario'] or '-'} ; par statut : {s['par_statut'] or '-'}",
              f"- Durée médiane du travail des agents : {_duree(s['mediane_duree_agents_s'])}",
              f"- Durée médiane de relecture par l'ingénieur : {_duree(s['mediane_duree_relecture_s'])}",
              f"- Corrections automatiques (médiane) : {_ou_tiret(s['mediane_corrections_auto'])} ; "
              f"analyses avec au moins un refus : {s['analyses_avec_refus']}",
              f"- Appels au LLM (médiane) : {_ou_tiret(s['mediane_appels_llm'])} ; "
              f"tokens (médiane) : {_ou_tiret(s['mediane_tokens'])}",
              f"- Validation Capella : {s['validation_capella'] or '-'}",
              f"- Anomalies restantes les plus fréquentes : {s['anomalies_restantes_frequentes'] or 'aucune'}", "",
              "## Analyses", "",
              "| Date | Scénario | LLM | Statut | Agents | Relecture | Corr. | Refus | Fonctions | Exigences | "
              "Liens | Appels | Capella |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for a in r["analyses"]:
        t = a["taille"]
        lignes.append(f"| {a['date'][:16].replace('T', ' ')} | {a['scenario']} | {a['llm']} | {a['statut']} | "
                      f"{_duree(a['duree_agents_s'])} | {_duree(a['duree_relecture_s'])} | {a['corrections_auto']} | "
                      f"{a['refus']} | {t['fonctions']} | {t['exigences']} | {t['liens']} | {a['appels_llm']} | "
                      f"{a['validation_capella']} |")
    return "\n".join(lignes) + "\n"


def ecrire(sortie: pathlib.Path | None = None, commentaires: bool = False) -> tuple[pathlib.Path, pathlib.Path]:
    """Écrit le rapport JSON (à renvoyer) et sa version Markdown dans sorties/ ; renvoie leurs chemins."""
    sortie = sortie or session.SORTIE
    r = rapport(sortie, commentaires)
    base = sortie / f"rapport_usage_{datetime.date.today():%Y-%m-%d}"
    chemin_json, chemin_md = base.with_suffix(".json"), base.with_suffix(".md")
    sortie.mkdir(parents=True, exist_ok=True)
    chemin_json.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    chemin_md.write_text(en_markdown(r), encoding="utf-8")
    return chemin_json, chemin_md


def main() -> None:
    p = argparse.ArgumentParser(description="Rapport d'usage anonyme à renvoyer à l'équipe Agentic MBSE")
    p.add_argument("--sortie", type=pathlib.Path, default=session.SORTIE, help="dossier des analyses (sorties)")
    p.add_argument("--commentaires", action="store_true",
                   help="inclure le texte des demandes de correction (peut citer le système étudié)")
    a = p.parse_args()
    chemin_json, chemin_md = ecrire(a.sortie, a.commentaires)
    print(f"Rapport à renvoyer : {chemin_json}\nVersion lisible : {chemin_md}")


if __name__ == "__main__":
    main()
