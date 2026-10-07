"""SF5 : agent documentaire, production de la Spécification Système (sujet : « un agent documentaire pour la
production automatique de la Spécification Système »).

Partage du travail, comme pour le modèle Capella (le LLM ne touche jamais au contenu qui engage) :
- le LLM rédige la prose : introduction, contexte et acteurs, description de chaque capacité ;
- le code écrit tout ce qui doit être exact : exigences mot pour mot, fonctions, échanges, chaînes, contraintes,
  matrice de traçabilité, anomalies acceptées.
L'agent travaille sur l'état approuvé par l'ingénieur, après l'export. Un paragraphe qui cite un identifiant
inexistant est écarté ; sans rédaction utilisable (LLM indisponible, JSON illisible), le document garde les
mêmes sections exactes avec des textes génériques : la spécification est toujours produite.
"""
from __future__ import annotations
import datetime
import json
import re
from sf3.etat import EtatSRD

ID = re.compile(r"\b(?:CAP|FCT|EXC|CHN|REQ|CTR)-\d{3,}\b")
LONGUEUR_MAX = 2500   # caractères par paragraphe rédigé : au-delà, le LLM s'égare


def entree_llm(srd: EtatSRD) -> dict:
    """Ce que l'agent documentaire reçoit : l'état approuvé, sans uuid ni journal (inutiles à la rédaction)."""
    return {
        "besoin": srd.besoin, "titre": srd.titre,
        "acteurs": sorted({f.allouee_a for f in srd.fonctions} - {"Systeme"}),
        "capacites": [{"id": c.id, "nom": c.nom, "fonctions": c.fonctions} for c in srd.capacites],
        "fonctions": [{"id": f.id, "nom": f.nom, "parent": f.parent, "allouee_a": f.allouee_a} for f in srd.fonctions],
        "echanges": [{"id": x.id, "nom": x.nom, "source": x.source_fct, "cible": x.cible_fct} for x in srd.echanges],
        "chaines": [{"id": c.id, "nom": c.nom, "capacite": c.capacite, "fonctions": c.fonctions}
                    for c in srd.chaines],
        "exigences": [{"id": r.id, "texte": r.texte} for r in srd.exigences],
        "contraintes": [{"id": c.id, "texte": c.texte} for c in srd.contraintes],
    }


def valider_redaction(brut: object, srd: EtatSRD) -> tuple[dict, list[str]]:
    """Garde les paragraphes utilisables de la réponse du LLM. Écarté (noté) : paragraphe vide, trop long, ou qui
    cite un identifiant absent de l'état approuvé (le document ne doit rien affirmer que le modèle ne contient
    pas). Renvoie {"introduction": str, "contexte": str, "capacites": {CAP: str}} et les notes."""
    connus = {e.id for groupe in (srd.capacites, srd.fonctions, srd.echanges, srd.chaines, srd.exigences,
                                  srd.contraintes) for e in groupe}
    d = brut if isinstance(brut, dict) else {}
    notes: list[str] = []

    def garder(texte: object, ou: str) -> str:
        if not isinstance(texte, str) or not texte.strip():
            return ""
        texte = texte.strip()
        inconnus = sorted(set(ID.findall(texte)) - connus)
        if inconnus:
            notes.append(f"{ou} écarté : identifiant(s) inexistant(s) {', '.join(inconnus)}")
            return ""
        if len(texte) > LONGUEUR_MAX:
            notes.append(f"{ou} écarté : trop long ({len(texte)} caractères)")
            return ""
        return texte

    capacites = {}
    for c in d.get("capacites") or []:
        if (isinstance(c, dict) and c.get("id") in {x.id for x in srd.capacites}
                and (texte := garder(c.get("description"), f"description de {c['id']}"))):
            capacites[c["id"]] = texte
    return {"introduction": garder(d.get("introduction"), "introduction"),
            "contexte": garder(d.get("contexte"), "contexte"), "capacites": capacites}, notes


def _cellule(texte: str) -> str:
    return " ".join(str(texte).split()).replace("|", "/")


def specification(srd: EtatSRD, anomalies: list[dict] | None = None, redaction: dict | None = None,
                  redacteur: str = "") -> str:
    """Spécification Système en Markdown. redaction : paragraphes validés de l'agent documentaire (None : textes
    génériques). anomalies : rapport SF3 au moment de l'accord, gardé en annexe."""
    r = redaction or {"introduction": "", "contexte": "", "capacites": {}}
    nom = {e.id: e.nom for groupe in (srd.capacites, srd.fonctions, srd.echanges, srd.chaines) for e in groupe}
    titre = srd.titre or (srd.capacites[0].nom if srd.capacites else "Système")
    acteurs = sorted({f.allouee_a for f in srd.fonctions} - {"Systeme"})
    redige = "Rédigé par l'agent documentaire" + (f" ({redacteur})" if redacteur else "") + " : à relire."
    L = [f"# Spécification Système : {titre}", "",
         f"Document produit par Agentic MBSE le {datetime.date.today():%d/%m/%Y}, à partir du modèle SA approuvé "
         f"par l'ingénieur (scénario {srd.scenario.value}). Les sections 3 à 7 sont tirées du modèle mot pour mot ; "
         "les textes marqués comme rédigés sont à relire.", ""]

    L += ["## 1. Introduction", ""]
    if r["introduction"]:
        L += [r["introduction"], "", f"*{redige}*", ""]
    else:
        L += [f"Ce document spécifie le système « {titre} » au niveau System Analysis (méthode ARCADIA) : ses "
              "capacités, ses fonctions et les exigences qui s'y rattachent.", ""]
    if srd.besoin:
        L += ["**Besoin exprimé :**", "", f"> {_cellule(srd.besoin)}", ""]

    L += ["## 2. Contexte et acteurs", ""]
    if r["contexte"]:
        L += [r["contexte"], "", f"*{redige}*", ""]
    L += ["| Acteur | Fonctions allouées |", "|---|---|"]
    for a in acteurs or ["(aucun acteur)"]:
        L.append(f"| {_cellule(a)} | {_cellule(', '.join(f.nom for f in srd.fonctions if f.allouee_a == a))} |")
    L.append("")

    L += ["## 3. Capacités du système", ""]
    for c in srd.capacites:
        L += [f"### {c.id} {c.nom}", ""]
        if c.id in r["capacites"]:
            L += [r["capacites"][c.id], "", f"*{redige}*", ""]
        L.append("Fonctions impliquées : " + (", ".join(f"{f} {nom.get(f, '?')}" for f in c.fonctions) or "aucune"))
        for ch in (x for x in srd.chaines if x.capacite == c.id):
            parcours = " → ".join(nom.get(f, f) for f in ch.fonctions)
            L.append(f"- Chaîne fonctionnelle **{ch.id} {ch.nom}** : {parcours}")
        L.append("")
    orphelines = [ch for ch in srd.chaines if ch.capacite not in {c.id for c in srd.capacites}]
    for ch in orphelines:
        L.append(f"- Chaîne fonctionnelle **{ch.id} {ch.nom}** : " + " → ".join(nom.get(f, f) for f in ch.fonctions))
    if orphelines:
        L.append("")

    L += ["## 4. Architecture fonctionnelle", "", "### 4.1 Fonctions", "",
          "| Fonction | Nom | Fonction mère | Allouée à |", "|---|---|---|---|"]
    for f in srd.fonctions:
        mere = f"{f.parent} {nom.get(f.parent, '?')}" if f.parent else "-"
        L.append(f"| {f.id} | {_cellule(f.nom)} | {_cellule(mere)} | {_cellule(f.allouee_a)} |")
    L += ["", "### 4.2 Échanges fonctionnels", ""]
    if srd.echanges:
        L += ["| Échange | Nom | De | Vers |", "|---|---|---|---|"]
        L += [f"| {x.id} | {_cellule(x.nom)} | {_cellule(nom.get(x.source_fct, x.source_fct))} | "
              f"{_cellule(nom.get(x.cible_fct, x.cible_fct))} |" for x in srd.echanges]
    else:
        L.append("Aucun échange fonctionnel.")
    L.append("")

    L += ["## 5. Exigences système", "", "| Exigence | Texte | Fonctions sources |", "|---|---|---|"]
    for e in srd.exigences:
        sources = [f"{l.fonction} {nom.get(l.fonction, '?')}" for l in srd.liens if l.exigence == e.id]
        L.append(f"| **{e.id}** | {_cellule(e.texte)} | {_cellule(', '.join(sources)) or 'aucune'} |")
    L.append("")

    L += ["## 6. Exigences non fonctionnelles (contraintes)", ""]
    if srd.contraintes:
        L += ["| Contrainte | Texte | Origine | Éléments contraints |", "|---|---|---|---|"]
        for ct in srd.contraintes:
            cibles = ", ".join("Système" if el == "Systeme" else f"{el} {nom.get(el, '?')}" for el in ct.elements)
            L.append(f"| **{ct.id}** | {_cellule(ct.texte)} | {ct.origine or '-'} | {_cellule(cibles)} |")
    else:
        L.append("Aucune.")
    L.append("")

    L += ["## 7. Matrice de traçabilité", "", "Fonctions du Système et exigences qui s'y rattachent.", "",
          "| Fonction | Exigences |", "|---|---|"]
    for f in (f for f in srd.fonctions if f.allouee_a == "Systeme"):
        reqs = sorted({l.exigence for l in srd.liens if l.fonction == f.id})
        L.append(f"| {f.id} {_cellule(f.nom)} | {', '.join(reqs) or '-'} |")
    sans = [e.id for e in srd.exigences if not any(l.exigence == e.id for l in srd.liens)]
    L += ["", f"Exigences sans fonction source : {', '.join(sans) or 'aucune'}.", ""]

    if anomalies is not None:
        L += ["## Annexe : anomalies acceptées à la validation", ""]
        if anomalies:
            noms = nom | {e.id: e.nom for e in srd.exigences} | {c.id: c.nom for c in srd.contraintes}
            L += [f"- [{a['code']}] {a['element']} {noms.get(a['element'], '')}".rstrip() + f" : {a['message']}"
                  + (" (déjà dans le modèle d'entrée)" if a.get("preexistante") else "") for a in anomalies]
        else:
            L.append("Aucune : la proposition validée ne portait aucune anomalie SF3.")
        L.append("")
    return "\n".join(L)


def message_utilisateur(srd: EtatSRD) -> str:
    return ("État approuvé du modèle SA (JSON) :\n" + json.dumps(entree_llm(srd), ensure_ascii=False)
            + "\n\nRédige les paragraphes demandés.")
