"""Nœuds du graphe. Un nœud = un SF ; chaque responsable peut remplacer le sien (voir graphe.construire_graphe).

Un nœud reçoit l'état du graphe et renvoie uniquement les champs qu'il modifie.
"""
from __future__ import annotations
import json
import operator
import pathlib
from dataclasses import asdict
from typing import Annotated, Any, TypedDict
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import interrupt
from sf3.controles import Anomalie, Rapport, charger, controler
from sf3.etat import Decision, EtatSRD, Scenario
from . import prompts
from .llm import extraire_json


class EtatGraphe(TypedDict, total=False):
    cas: dict                   # définition du cas (format cas/definitions)
    etat: dict | None           # dernier EtatSRD valide, sérialisé
    sortie_sa: str              # réponse brute de l'agent SA
    sortie_exigences: str       # réponse brute de l'agent Exigences
    anomalies: list[dict]       # dernier rapport SF3
    retour: str                 # message de correction renvoyé aux agents
    corrections: int            # tours de correction consommés (contrôles + refus)
    max_corrections: int
    statut: str                 # en_cours | approuve | refuse | echec | non_supporte | exporte
    fichiers: list[str]
    journal: Annotated[list[str], operator.add]


CHAMPS_SA = ("capacites", "fonctions", "echanges", "chaines")
CHAMPS_EXIGENCES = ("exigences", "liens")


# SF1 : importer et qualifier les entrées
def qualifier(etat: EtatGraphe) -> dict:
    cas = etat["cas"]
    try:
        scenario = Scenario(cas.get("scenario"))
    except ValueError:
        return {"statut": "echec", "journal": [f"SF1 : scénario inconnu {cas.get('scenario')!r}"]}
    if scenario is Scenario.S2 and not cas.get("exigences_fournies"):
        return {"statut": "echec", "journal": ["SF1 : S2 sans exigence fournie"]}
    srd = EtatSRD(scenario=scenario, besoin=cas.get("besoin", ""))
    return {"etat": srd.model_dump(mode="json"), "statut": "en_cours", "corrections": 0, "retour": "",
            "max_corrections": etat.get("max_corrections", 3),
            "journal": [f"SF1 : scénario {scenario.value}, {len(cas.get('exigences_fournies', []))} exigences"]}


def non_supporte(etat: EtatGraphe) -> dict:
    return {"statut": "non_supporte",
            "journal": [f"SF6 : scénario {etat['cas'].get('scenario')} pas encore branché"]}


# SF2 : agents SA et Exigences
def agent_sa(etat: EtatGraphe, llm) -> dict:
    precedent = None
    if etat.get("retour") and etat.get("etat"):
        precedent = {k: etat["etat"][k] for k in CHAMPS_SA}
    msg = [SystemMessage(prompts.SYSTEME_SA),
           HumanMessage(prompts.utilisateur_sa(etat["cas"], etat.get("retour", ""), precedent))]
    return {"sortie_sa": extraire_json(llm.invoke(msg).content), "journal": ["SF2 : agent SA"]}


def agent_exigences(etat: EtatGraphe, llm) -> dict:
    precedent = None
    if etat.get("retour") and etat.get("etat"):
        precedent = {k: etat["etat"][k] for k in CHAMPS_EXIGENCES}
    msg = [SystemMessage(prompts.SYSTEME_EXIGENCES),
           HumanMessage(prompts.utilisateur_exigences(etat["cas"], etat["sortie_sa"], etat.get("retour", ""),
                                                      precedent))]
    return {"sortie_exigences": extraire_json(llm.invoke(msg).content), "journal": ["SF2 : agent Exigences"]}


# SF3 : contrôler liens et incohérences
def assembler(etat: EtatGraphe) -> tuple[EtatSRD | None, Rapport]:
    """Fusionne les sorties des deux agents dans un EtatSRD validé par SF3."""
    base = dict(etat["etat"] or {"scenario": etat["cas"]["scenario"]})
    for cle, champs in (("sortie_sa", CHAMPS_SA), ("sortie_exigences", CHAMPS_EXIGENCES)):
        try:
            d = json.loads(etat.get(cle) or "")
        except json.JSONDecodeError as e:
            return None, Rapport([Anomalie("structure", "FORMAT", cle, f"JSON invalide : {e}")])
        if not isinstance(d, dict):
            return None, Rapport([Anomalie("structure", "FORMAT", cle, "objet JSON attendu")])
        base.update({k: d.get(k, []) for k in champs})
    return charger(json.dumps(base))


def controle(etat: EtatGraphe) -> dict:
    srd, rapport = assembler(etat)
    if srd is not None:
        rapport = controler(srd)
    maj: dict[str, Any] = {"anomalies": [asdict(a) for a in rapport.anomalies],
                           "retour": rapport.pour_agent(),
                           "journal": [f"SF3 : {len(rapport.anomalies)} anomalie(s)"
                                       + (" dont bloquantes" if rapport.bloquant else "")]}
    if srd is not None:
        maj["etat"] = srd.model_dump(mode="json")
    if not rapport.ok:
        maj["corrections"] = etat["corrections"] + 1
    return maj


# SF4 : faire valider les changements (pause humaine)
def validation_humaine(etat: EtatGraphe) -> dict:
    """Suspend le graphe. Reprise avec Command(resume={"verdict": "accord"|"refus", "commentaire": str})."""
    reponse = interrupt({"etat": etat["etat"], "anomalies": etat.get("anomalies", []),
                         "question": "Accord ou refus de la proposition ?"})
    verdict = reponse.get("verdict")
    if verdict not in ("accord", "refus"):
        raise ValueError(f"verdict attendu 'accord' ou 'refus', reçu {verdict!r}")
    commentaire = reponse.get("commentaire", "")
    srd = EtatSRD.model_validate(etat["etat"])
    srd.iteration += 1
    srd.decisions.append(Decision(iteration=srd.iteration, verdict=verdict, commentaire=commentaire))
    maj: dict[str, Any] = {"etat": srd.model_dump(mode="json"),
                           "journal": [f"SF4 : {verdict} {commentaire}".rstrip()]}
    if verdict == "accord":
        maj["statut"] = "approuve"
    else:
        maj["corrections"] = etat["corrections"] + 1
        maj["retour"] = f"Refus de l'ingénieur : {commentaire}"
        maj["statut"] = "refuse" if maj["corrections"] > etat["max_corrections"] else "en_cours"
    return maj


# SF5 : exporter (état approuvé uniquement) : copie Capella optionnelle, JSON et spécification
def specification_markdown(srd: EtatSRD) -> str:
    fct = {f.id: f.nom for f in srd.fonctions}
    lignes = [f"# Spécification système\n\nBesoin : {srd.besoin}\n", "## Capacités"]
    lignes += [f"- {c.id} {c.nom} : {', '.join(c.fonctions)}" for c in srd.capacites]
    lignes += ["\n## Fonctions"] + [f"- {f.id} {f.nom} (allouée à {f.allouee_a})" for f in srd.fonctions]
    lignes += ["\n## Exigences"]
    for r in srd.exigences:
        sources = [f"{l.fonction} {fct.get(l.fonction, '?')}" for l in srd.liens if l.exigence == r.id]
        lignes.append(f"- **{r.id}** {r.texte}\n  - Fonctions sources : {', '.join(sources)}")
    return "\n".join(lignes) + "\n"


def export(etat: EtatGraphe, dossier: pathlib.Path, modele: pathlib.Path | None = None) -> dict:
    """modele : .aird d'origine ; s'il est donné, l'état est écrit dans une copie (dossier/<projet>)."""
    srd = EtatSRD.model_validate(etat["etat"])
    if not srd.decisions or srd.decisions[-1].verdict != "accord":
        raise RuntimeError("export interdit sans accord humain")
    dossier.mkdir(parents=True, exist_ok=True)
    journal, fichiers, statut = [], [], "exporte"
    if modele is not None:
        from sf5.export_capella import exporter   # import tardif : capellambse est lourd à charger
        rap = exporter(srd, modele, dossier)
        for e in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences]:
            e.uuid_capella = rap.uuids.get(e.id, e.uuid_capella)
        fichiers.append(rap.modele)
        journal.append(f"SF5 : copie Capella {rap.crees} créés, {rap.repris} repris, "
                       f"relecture {'OK' if rap.ok else 'KO'}")
        journal += [f"SF5 : {err}" for err in rap.erreurs]
        if not rap.ok:
            statut = "export_incomplet"
    srd.journal = list(etat.get("journal", [])) + journal
    json_ = dossier / "etat_approuve.json"
    spec = dossier / "specification.md"
    json_.write_text(srd.model_dump_json(indent=2), encoding="utf-8")
    spec.write_text(specification_markdown(srd), encoding="utf-8")
    return {"statut": statut, "fichiers": [str(json_), str(spec)] + fichiers,
            "journal": journal + ["SF5 : export"]}
