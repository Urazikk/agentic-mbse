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
from sf3.reparation import charger_json, compter, deduire_echanges_de_chaine, reparer, retablir_textes_fournis
from sf3.ecarts import ecarts, resume as resume_ecarts
from sf3.etat import Decision, EtatSRD, Scenario
from . import prompts, quota
from .llm import extraire_json, reponse_tronquee


class EtatGraphe(TypedDict, total=False):
    cas: dict                   # définition du cas (format cas/definitions)
    etat: dict | None           # dernier EtatSRD valide, sérialisé
    importe: dict | None        # modèle d'entrée S3, sérialisé (éléments à conserver)
    sortie_sa: str              # réponse brute de l'agent SA
    sortie_exigences: str       # réponse brute de l'agent Exigences
    anomalies: list[dict]       # dernier rapport SF3
    retour: str                 # message de correction renvoyé aux agents
    corrections: int            # tours de correction consommés (contrôles + refus), cumulés sur le run
    max_corrections: int        # borne des corrections automatiques par cycle, et du nombre de refus
    plafond: int                # valeur de corrections jusqu'à laquelle SF3 relance les agents (cycle en cours)
    refus: int                  # refus de l'ingénieur
    demande: str                # dernier commentaire de refus, rappelé aux agents pendant les corrections
    pas_a_pas: bool             # génération pas à pas : pause après l'agent SA, avant l'agent Exigences
    sa_validee: bool            # pas à pas : l'ingénieur a validé l'analyse système du cycle en cours
    version_precedente: dict | None   # révision : version approuvée et exportée dont on repart (écarts montrés)
    demande_revision: str       # révision : demande de l'ingénieur qui l'a ouverte (aussi pour l'agent documentaire)
    statut: str                 # en_cours | approuve | refuse | echec | exporte | export_incomplet
    fichiers: list[str]
    journal: Annotated[list[str], operator.add]
    consommation: Annotated[list[dict], operator.add]   # SF7 : tokens par appel au LLM
    reparations: Annotated[int, operator.add]           # SF3 : réparations automatiques cumulées


RACINE = pathlib.Path(__file__).resolve().parent.parent   # chemins relatifs des cas prêts
CHAMPS_SA = ("capacites", "fonctions", "echanges", "chaines")
CHAMPS_EXIGENCES = ("exigences", "liens", "contraintes")


# SF1 : importer et qualifier les entrées
def qualifier(etat: EtatGraphe) -> dict:
    cas = etat["cas"]
    try:
        scenario = Scenario(cas.get("scenario"))
    except ValueError:
        return {"statut": "echec", "journal": [f"SF1 : scénario inconnu {cas.get('scenario')!r}"]}
    if scenario is Scenario.S2 and not cas.get("exigences_fournies"):
        return {"statut": "echec", "journal": ["SF1 : S2 sans exigence fournie"]}
    if scenario is Scenario.S1 and not cas.get("besoin", "").strip():
        return {"statut": "echec", "journal": ["SF1 : S1 sans consigne"]}
    borne = etat.get("max_corrections", 3)
    maj = {"statut": "en_cours", "corrections": 0, "retour": "", "importe": None, "max_corrections": borne,
           "plafond": borne, "refus": 0, "demande": "", "pas_a_pas": bool(etat.get("pas_a_pas")),
           "sa_validee": False}
    if scenario is Scenario.S3:
        try:
            srd = importer_modele(cas.get("modele_entree", ""))
        except Exception as e:   # fichier absent, XML cassé (lxml : SyntaxError), JSON invalide, pas un modèle
            return {"statut": "echec", "journal": [f"SF1 : modèle d'entrée S3 illisible : {motif_illisible(e)}"]}
        srd.scenario, srd.besoin = scenario, cas.get("besoin", srd.besoin)
        maj["importe"] = srd.model_dump(mode="json")
        resume = (f"{len(srd.capacites)} capacités, {len(srd.fonctions)} fonctions, "
                  f"{len(srd.echanges)} échanges importés")
    else:
        srd = EtatSRD(scenario=scenario, besoin=cas.get("besoin", ""))
        resume = (f"{len(cas.get('exigences_fournies', []))} exigences" if scenario is Scenario.S2
                  else "consigne seule")
    maj |= {"etat": srd.model_dump(mode="json"), "journal": [f"SF1 : scénario {scenario.value}, {resume}"]}
    if cas.get("revision"):
        return maj | revision_de_depart(cas["revision"], maj.get("importe"), maj["journal"])
    return maj


def revision_de_depart(revision: dict, importe: dict | None, journal: list[str]) -> dict:
    """Révision d'une analyse exportée (aller-retour) : on repart de sa version approuvée, avec la demande de
    l'ingénieur comme première correction (même chemin qu'un refus commenté). Les décisions de l'analyse d'origine
    ne sont pas reprises : la révision n'est exportée qu'après un nouvel accord. Les uuid Capella posés par l'export
    d'origine sont retirés (la révision est écrite dans une nouvelle copie du modèle d'origine) ; ceux du modèle
    importé (S3) sont rendus par reinjecter_import."""
    if not isinstance(revision, dict) or not isinstance(revision.get("etat"), dict):
        return {"statut": "echec", "journal": ["SF1 : révision mal formée (version à réviser absente ou illisible)"]}
    demande = str(revision.get("demande") or "").strip()
    if not demande:
        return {"statut": "echec", "journal": ["SF1 : révision sans demande de l'ingénieur"]}
    portee = revision.get("portee") or "modele"
    if portee not in ("modele", "redaction"):
        return {"statut": "echec", "journal": [f"SF1 : portée de révision inconnue {portee!r}"]}
    try:
        srd = EtatSRD.model_validate(revision["etat"])   # avant de lire srd.decisions : le modèle est validé d'abord
    except ValueError as e:
        return {"statut": "echec", "journal": [f"SF1 : version à réviser illisible : {str(e).splitlines()[0]}"]}
    if not srd.fonctions:
        return {"statut": "echec", "journal": ["SF1 : version à réviser sans fonction"]}
    if not srd.decisions or srd.decisions[-1].verdict != "accord":   # un état non approuvé ne contourne pas l'accord
        return {"statut": "echec", "journal": ["SF1 : version à réviser non approuvée par l'ingénieur"]}
    if portee == "redaction" and not revision.get("specification_precedente"):
        return {"statut": "echec", "journal": ["SF1 : révision de la rédaction sans spécification précédente"]}
    srd.decisions, srd.iteration, srd.journal = [], 0, []
    base = srd.model_dump(mode="json")
    for champ in (*CHAMPS_SA, "exigences", "contraintes"):
        for e in base.get(champ, []):
            e.pop("uuid_capella", None)
            e["source"] = "agent"
    if importe:
        reinjecter_import(base, importe)
    notes = ([f"SF1 : spécification précédente non transmise à l'agent documentaire : {revision['specification_note']}"]
             if revision.get("specification_note") else [])
    if portee == "redaction":   # le modèle ne change pas : aucun agent SA ou Exigences, pas de pas à pas
        notes.append("SF1 : révision de la rédaction seule : modèle, exigences, liens et contraintes inchangés, "
                     "agents SA et Exigences non appelés")
    return {"etat": base, "version_precedente": base, "demande": demande, "demande_revision": demande,
            "retour": f"Demande de révision de l'ingénieur : {demande}",
            **({"pas_a_pas": False} if portee == "redaction" else {}),
            "journal": [*journal, f"SF1 : révision de l'analyse {revision.get('depuis', '?')} "
                                  f"({len(srd.fonctions)} fonctions, {len(srd.exigences)} exigences) : {demande}",
                        *notes]}


def portee_revision(cas: dict) -> str | None:
    """None hors révision, sinon "modele" (défaut) ou "redaction"."""
    revision = cas.get("revision")
    return (revision.get("portee") or "modele") if revision else None


def redaction_seule(etat: EtatGraphe) -> bool:
    return portee_revision(etat.get("cas") or {}) == "redaction"


def motif_illisible(e: Exception) -> str:
    """Raison lisible pour l'ingénieur d'un modèle S3 qui ne s'ouvre pas. Projet lié à une bibliothèque Capella (un
    autre projet du workspace, absent du dépôt) : pas encore pris en charge (07/11, modèle « Library Project » de
    capellambse)."""
    if type(e).__name__ == "MissingResourceLocationError":
        return (f"ce projet utilise la bibliothèque Capella « {e.args[0] if e.args else '?'} », un projet séparé : "
                "les projets liés à une bibliothèque ne sont pas encore pris en charge ; déposer un projet sans "
                "bibliothèque")
    return f"{type(e).__name__} : {e}"


def importer_modele(chemin: str) -> EtatSRD:
    """Entrée S3 : état JSON (EtatSRD) ou modèle Capella (.aird, via l'extracteur)."""
    p = pathlib.Path(chemin)
    if chemin and not p.is_file() and not p.is_absolute():   # cas prêt lancé hors de la racine du dépôt
        p = RACINE / p
    if not chemin or not p.is_file():
        raise ValueError(f"fichier introuvable {chemin!r}")
    if p.suffix == ".aird":
        from cas.extracteur import extraire   # import tardif : capellambse est lourd à charger
        return extraire(str(p))
    return EtatSRD.model_validate_json(p.read_text(encoding="utf-8"))


# SF7 : appel au LLM et mesure de la consommation
MARGE_SORTIE = 4000   # tokens réservés à la réponse (une SA complète en fait 2 000 à 3 000)


def limite_contexte(llm) -> int | None:
    """Taille de contexte déclarée par creer_llm (modèles locaux), None si inconnue ou large."""
    return (getattr(llm, "config", None) or {}).get("metadata", {}).get("contexte")


def appeler(llm, messages: list, agent: str) -> tuple[str, dict]:
    """Renvoie le JSON extrait et les tokens consommés (mesurés si le fournisseur les donne, sinon estimés).
    Si le modèle a une petite fenêtre de contexte, 'alerte' signale un risque de prompt coupé."""
    limite = limite_contexte(llm)
    caracteres = sum(len(m.content) for m in messages)
    try:
        reponse = llm.invoke(messages)
    except Exception as e:
        reponse = reponse_tronquee(e)   # texte partiel : SF3 en fera une anomalie de format corrigeable
        if reponse is None:
            raise
    texte = reponse.text   # contenu en liste (modèles qui raisonnent) : seules les parties texte
    usage = getattr(reponse, "usage_metadata", None) or {}
    if usage.get("input_tokens") is not None:
        conso = {"agent": agent, "entree": usage["input_tokens"], "sortie": usage.get("output_tokens", 0),
                 "estime": False}
    else:   # environ 4 caractères par token : ordre de grandeur pour le faux LLM
        conso = {"agent": agent, "entree": caracteres // 4, "sortie": len(texte) // 4, "estime": True}
    # contexte des modèles locaux : 3 caractères par token, estimation prudente (4 sous-estime le français)
    if limite and caracteres // 3 + MARGE_SORTIE > limite:
        conso["alerte"] = (f"prompt d'environ {caracteres // 3} tokens pour un contexte de {limite} : "
                           "risque de troncature, augmenter OLLAMA_NUM_CTX")
    if (reponse.response_metadata or {}).get("finish_reason") == "length":
        conso["alerte"] = "réponse coupée par la limite de sortie du modèle : correction demandée"
    quota.compter(llm, conso)   # compteur du mois de l'offre (sorties/quota.json), LLM distants seulement
    return extraire_json(texte), conso


# SF2 : agents SA et Exigences
def pour_llm(etat: dict, champs: tuple[str, ...]) -> dict:
    """Extrait des champs à montrer au LLM, sans uuid_capella ni source : le code les réinjecte (reinjecter_import),
    et ils faisaient près de la moitié des tokens d'un modèle S3."""
    return {k: [{c: v for c, v in e.items() if c not in ("uuid_capella", "source")} if isinstance(e, dict) else e
                for e in etat.get(k, [])] for k in champs}


def _consignes_appliquees(agent: str, consignes: dict[str, list[str]] | None) -> list[str]:
    """Ligne de journal quand des consignes personnalisées de l'ingénieur s'ajoutent au prompt (trace du run)."""
    n = len([c for c in (consignes or {}).get(agent, []) if c.strip()])
    sf = {"sa": "SF2 : agent SA", "exigences": "SF2 : agent Exigences"}.get(agent, "SF5 : agent documentaire")
    return [f"{sf} : {n} consigne(s) personnalisée(s) de l'ingénieur appliquée(s)"] if n else []


def exigences_courantes(etat: EtatGraphe) -> list[dict] | None:
    """Révision : exigences de la dernière proposition (l'état suit chaque proposition ; au départ, la version
    approuvée), à montrer aux deux agents. None hors révision : prompts inchangés."""
    if not etat["cas"].get("revision") or not etat.get("etat"):
        return None
    return etat["etat"].get("exigences") or []


def agent_sa(etat: EtatGraphe, llm, consignes: dict[str, list[str]] | None = None) -> dict:
    precedent = None
    if etat.get("retour") and etat.get("etat"):
        precedent = pour_llm(etat["etat"], CHAMPS_SA)
        # échanges d'une chaîne déduits par le code (deduire_echanges_de_chaine) : les montrer à l'agent alourdissait
        # ses corrections (06/10 : SA de 150 à 200 fonctions sur AIDA S2, jamais sans eux)
        for ch in precedent["chaines"]:
            if isinstance(ch, dict):
                ch.pop("echanges", None)
    existant = pour_llm(etat["importe"], CHAMPS_SA) if etat.get("importe") else None
    msg = [SystemMessage(prompts.systeme("sa", consignes)),
           HumanMessage(prompts.utilisateur_sa(etat["cas"], etat.get("retour", ""), precedent, existant,
                                               exigences_courantes(etat)))]
    texte, conso = appeler(llm, msg, "SA")
    apres_validation = (["SF2 : agent SA : correction automatique d'une analyse système déjà validée (pas à pas) : "
                         "la proposition finale montre la version corrigée"]
                        if etat.get("pas_a_pas") and etat.get("sa_validee") else [])
    return {"sortie_sa": texte, "consommation": [conso],
            "journal": ["SF2 : agent SA"] + apres_validation + _consignes_appliquees("sa", consignes)
            + ([f"SF7 : alerte : {conso['alerte']}"] if "alerte" in conso else [])}


def agent_exigences(etat: EtatGraphe, llm, consignes: dict[str, list[str]] | None = None) -> dict:
    precedent = None
    if (etat.get("retour") or etat.get("version_precedente")) and etat.get("etat"):
        precedent = pour_llm(etat["etat"], CHAMPS_EXIGENCES)
    # S3 : exigences, liens et contraintes du modèle d'entrée, sans quoi l'agent les perd ou réutilise leurs IDs
    existant = pour_llm(etat["importe"], CHAMPS_EXIGENCES) if etat.get("importe") else None
    msg = [SystemMessage(prompts.systeme("exigences", consignes)),
           HumanMessage(prompts.utilisateur_exigences(etat["cas"], etat["sortie_sa"], etat.get("retour", ""),
                                                      precedent, existant, exigences_courantes(etat)))]
    texte, conso = appeler(llm, msg, "EXIGENCES")
    return {"sortie_exigences": texte, "consommation": [conso],
            "journal": ["SF2 : agent Exigences"] + _consignes_appliquees("exigences", consignes)
            + ([f"SF7 : alerte : {conso['alerte']}"] if "alerte" in conso else [])}


# SF3 : contrôler liens et incohérences
def assembler(etat: EtatGraphe) -> tuple[EtatSRD | None, Rapport, list[str]]:
    """Fusionne les sorties des deux agents, répare les écarts de forme sans ambiguïté (notes renvoyées
    pour le journal), puis valide l'EtatSRD."""
    base = dict(etat["etat"] or {"scenario": etat["cas"]["scenario"]})
    notes: list[str] = []
    for cle, champs in (("sortie_sa", CHAMPS_SA), ("sortie_exigences", CHAMPS_EXIGENCES)):
        texte = etat.get(cle) or ""
        try:
            d, n = charger_json(texte)
        except json.JSONDecodeError as e:
            coupe = not texte.rstrip().endswith("}")   # objet jamais refermé : réponse coupée par la limite
            conseil = " ; réponse coupée avant la fin : produis un JSON plus court (noms concis)" if coupe else ""
            return None, Rapport([Anomalie("structure", "FORMAT", cle, f"JSON invalide : {e}{conseil}")]), notes
        if not isinstance(d, dict):
            return None, Rapport([Anomalie("structure", "FORMAT", cle, "objet JSON attendu")]), notes
        if not set(champs) & set(d):
            # {"modele_sa": {...}} : un seul objet qui porte les clés attendues, déballé sans ambiguïté
            dedans = [v for v in d.values() if isinstance(v, dict) and set(champs) & set(v)]
            if len(d) != 1 or len(dedans) != 1:
                return None, Rapport([Anomalie("structure", "FORMAT", cle,
                                               f"clés attendues absentes : {', '.join(champs)}")]), notes
            n.append(f"objet {next(iter(d))!r} imbriqué déballé")
            d = dedans[0]
        notes += [f"{cle} : {x}" for x in n]
        base.update({k: d.get(k, []) for k in champs})
        if cle == "sortie_sa" and isinstance(d.get("titre"), str) and d["titre"].strip():
            base["titre"] = d["titre"].strip()[:80]   # nom du projet Capella (sujet_projet)
    notes += reparer(base)
    notes += retablir_textes_fournis(base, fournies_controlees(etat))
    deduire_echanges_de_chaine(base)   # l'agent SA ne les liste pas
    # l'uuid Capella d'un élément vient du modèle importé, jamais du LLM : un uuid recopié ferait « reprendre » à
    # l'export un autre élément du modèle (S3), au lieu de créer le nouveau
    for champ in (*CHAMPS_SA, "exigences", "contraintes"):
        for e in base.get(champ) or []:
            if isinstance(e, dict):
                e.pop("uuid_capella", None)
                e.pop("source", None)
    if etat.get("importe"):
        reinjecter_import(base, etat["importe"])
    srd, rapport = charger(json.dumps(base))
    return srd, rapport, notes


def fournies_controlees(etat: EtatGraphe) -> list[str]:
    """Exigences fournies gardées mot pour mot par SF3. Révision : aucune, l'ingénieur peut demander d'en changer
    une ; les écarts avec la version approuvée lui sont montrés à la validation."""
    return [] if etat["cas"].get("revision") else etat["cas"].get("exigences_fournies", [])


def reinjecter_import(base: dict, importe: dict) -> None:
    """S3 : les éléments importés gardent leur uuid Capella et leur source, même si le LLM les omet."""
    for champ in (*CHAMPS_SA, "exigences", "contraintes"):
        origine = {e["id"]: e for e in importe.get(champ, [])}
        for e in base.get(champ, []):
            if isinstance(e, dict) and e.get("id") in origine:
                e["uuid_capella"] = origine[e["id"]].get("uuid_capella")
                e["source"] = "import"


def agent_responsable(anomalie: dict) -> str:
    """Exigences et liens -> agent Exigences ; le reste -> agent SA (qui relance aussi Exigences)."""
    el = anomalie["element"]
    if el.startswith(("REQ-", "CTR-")) or el == "sortie_exigences" or el.split(".")[0] in CHAMPS_EXIGENCES:
        return "agent_exigences"
    return "agent_sa"


# Pas à pas : contrôles qui n'ont de sens qu'une fois les exigences produites (une exigence peut encore référencer
# une fonction qu'aucune capacité ni chaîne n'utilise)
CODES_APRES_EXIGENCES = {"FONCTION_ORPHELINE"}


def exigences_de_depart(etat: EtatGraphe) -> str:
    """Pas à pas, contrôle de l'analyse système seule : exigences, liens et contraintes du modèle d'entrée (S3),
    sinon aucun ; jamais ceux d'une proposition précédente, que l'agent Exigences refera sur la nouvelle SA."""
    if etat.get("version_precedente"):
        # révision : exigences, liens et contraintes de la dernière proposition (au départ l'approuvée), pour que
        # l'agent Exigences les retrouve après l'accord de la SA ; une exigence supprimée à la demande de l'ingénieur
        # n'y revient pas, puisque l'état suit chaque proposition
        courant = etat.get("etat") or {}
        return json.dumps({k: courant.get(k, []) for k in CHAMPS_EXIGENCES}, ensure_ascii=False)
    importe = etat.get("importe") or {}
    return json.dumps({k: importe.get(k, []) for k in CHAMPS_EXIGENCES}, ensure_ascii=False)


def controle(etat: EtatGraphe, sa_seule: bool = False) -> dict:
    """SF3. sa_seule (génération pas à pas) : contrôle de l'analyse système avant l'agent Exigences, seules les
    anomalies que l'agent SA corrige sont gardées."""
    if redaction_seule(etat):
        return controle_redaction(etat)
    if sa_seule:
        etat = {**etat, "sortie_exigences": exigences_de_depart(etat)}
    srd, rapport, reparations = assembler(etat)
    # hors révision : un défaut est « déjà connu » s'il a le même code sur le même élément (comportement S3 inchangé) ;
    # en révision, la signature inclut le niveau et le message : une nouvelle boucle sur le même échange mais une autre
    # fonction n'est pas masquée par un défaut déjà accepté
    revision = bool(etat.get("version_precedente"))

    def cle(a: Anomalie) -> tuple:
        return (a.niveau, a.code, a.element, a.message) if revision else (a.code, a.element)
    deja: set[tuple] = set()
    if srd is not None:
        importe = EtatSRD.model_validate(etat["importe"]) if etat.get("importe") else None
        rapport = controler(srd, importe=importe, fournies=fournies_controlees(etat))
        if importe is not None:   # S3 : défauts déjà présents dans le modèle d'entrée
            deja = {cle(a) for a in controler(importe).anomalies}
        if revision:   # révision : défauts acceptés par l'ingénieur dans la version approuvée,
            # montrés sans relancer les agents (qui changeraient ce qu'il n'a pas demandé de changer)
            precedente = EtatSRD.model_validate(etat["version_precedente"])
            deja |= {cle(a) for a in controler(precedente, importe=importe).anomalies}
    if sa_seule:
        rapport = Rapport([a for a in rapport.anomalies
                           if agent_responsable(asdict(a)) == "agent_sa" and a.code not in CODES_APRES_EXIGENCES])
    # un défaut préexistant de traçabilité est montré à l'ingénieur sans boucle ; un défaut de structure, lui, ne
    # peut pas être écrit dans Capella : il est à corriger même s'il vient du modèle d'entrée
    nouvelles = Rapport([a for a in rapport.anomalies if cle(a) not in deja or a.niveau == "structure"])
    # pas à pas, analyse système validée : ses anomalies de traçabilité ont été vues par l'ingénieur à l'étape de la
    # SA ; elles lui sont remontrées à la validation finale, sans relancer l'agent SA (qui changerait la SA validée ;
    # relecture de Simon, PR #64). Un défaut de structure, lui, reste corrigé : il ne peut pas être écrit dans Capella.
    acceptees: set[tuple] = set()
    if etat.get("pas_a_pas") and etat.get("sa_validee") and not sa_seule:
        acceptees = {cle(a) for a in nouvelles.anomalies
                     if a.niveau != "structure" and agent_responsable(asdict(a)) == "agent_sa"}
        nouvelles = Rapport([a for a in nouvelles.anomalies if cle(a) not in acceptees])
    retour = nouvelles.pour_agent()
    if retour and etat.get("demande"):   # sinon la correction automatique ferait oublier la demande de l'ingénieur
        retour += f"\n\nRappel de la demande de l'ingénieur, toujours à respecter : {etat['demande']}"
    maj: dict[str, Any] = {
        "anomalies": [asdict(a) | {"preexistante": cle(a) in deja}
                      | ({"sa_validee": True} if cle(a) in acceptees else {}) for a in rapport.anomalies],
        "retour": retour,
        "journal": [f"SF3{' (analyse système)' if sa_seule else ''} : {len(nouvelles.anomalies)} anomalie(s)"
                    + (" dont bloquantes" if nouvelles.bloquant else "")
                    + (f", {len(rapport.anomalies) - len(nouvelles.anomalies) - len(acceptees)} préexistante(s)"
                       if deja else "")
                    + (f", {len(acceptees)} de l'analyse système validée, laissée(s) à l'ingénieur" if acceptees
                       else "")]
                   + ([f"SF3 : réparé automatiquement : {' ; '.join(reparations)}"] if reparations else [])
                   + ([f"SF3 : révision : {resume_ecarts(ecarts(etat['version_precedente'], srd))} par rapport à "
                       "la version approuvée"] if srd is not None and etat.get("version_precedente")
                      and not sa_seule else []),
        "reparations": compter(reparations)}
    if srd is not None:
        maj["etat"] = srd.model_dump(mode="json")
    if not nouvelles.ok:
        maj["corrections"] = etat["corrections"] + 1
    return maj


def controle_redaction(etat: EtatGraphe) -> dict:
    """Révision de la rédaction seule : le modèle n'est ni régénéré ni réassemblé (la version approuvée reste telle
    quelle, octet pour octet dans l'état). SF3 la contrôle quand même : un défaut de structure (non écrivable dans
    Capella) arrête la révision, un défaut de traçabilité déjà accepté est seulement rappelé."""
    srd = EtatSRD.model_validate(etat["etat"])
    importe = EtatSRD.model_validate(etat["importe"]) if etat.get("importe") else None
    rapport = controler(srd, importe=importe, fournies=[])
    structure = [a for a in rapport.anomalies if a.niveau == "structure"]
    return {"anomalies": [asdict(a) | {"preexistante": a.niveau != "structure"} for a in rapport.anomalies],
            "retour": "",
            "journal": [f"SF3 (rédaction seule) : {len(rapport.anomalies)} anomalie(s) de la version approuvée"
                        + (", dont bloquantes : révision arrêtée" if structure else "")
                        + ", modèle non modifié"],
            "reparations": 0}


# SF4 : faire valider les changements (pause humaine)
def modifications(etat: EtatGraphe, sa_seule: bool = False) -> dict:
    """Révision : écarts avec la version approuvée, montrés à l'ingénieur avec la proposition ({} sinon). sa_seule
    (pas à pas, étape de l'analyse système) : écarts de la SA seulement, les exigences n'étant pas encore refaites."""
    if not etat.get("version_precedente") or not etat.get("etat"):
        return {}
    e = ecarts(etat["version_precedente"], etat["etat"])
    if sa_seule:
        e = {k: [x for x in v if x["type"] not in ("exigence", "contrainte")] if isinstance(v, list) else v
             for k, v in e.items()}
    return {"modifications": e, "demande_revision": etat.get("demande_revision", ""),
            "portee": portee_revision(etat["cas"]) or "modele"}


def validation_humaine(etat: EtatGraphe) -> dict:
    """Suspend le graphe. Reprise avec Command(resume={"verdict": "accord"|"refus", "commentaire": str})."""
    reponse = interrupt({"etape": "finale", "etat": etat["etat"], "anomalies": etat.get("anomalies", []),
                         "question": "Accord ou refus de la proposition ?"} | modifications(etat))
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
        # chaque refus ouvre un nouveau cycle de corrections automatiques : sinon, quand SF3 a épuisé la borne,
        # le premier refus arrêtait le run sans rappeler les agents ; les refus ont leur propre borne
        refus = etat.get("refus", 0) + 1
        maj["corrections"] = etat["corrections"] + 1
        maj["plafond"] = maj["corrections"] + etat["max_corrections"]
        maj["refus"] = refus
        maj["demande"] = commentaire
        maj["retour"] = f"Refus de l'ingénieur : {commentaire}"
        maj["statut"] = "refuse" if refus > etat["max_corrections"] else "en_cours"
        maj["sa_validee"] = False   # pas à pas : la nouvelle analyse système repasse par sa validation
    return maj


def validation_sa(etat: EtatGraphe) -> dict:
    """Génération pas à pas : suspend le graphe après l'agent SA et ses contrôles, avant l'agent Exigences. Même
    reprise que validation_humaine. Un accord ne fait que passer à l'étape suivante : rien n'est écrit, et seule la
    validation finale autorise l'export. Un refus relance l'agent SA (même borne que les refus de la proposition)."""
    reponse = interrupt({"etape": "sa", "etat": etat["etat"], "anomalies": etat.get("anomalies", []),
                         "question": "Accord sur l'analyse système avant la génération des exigences ?"}
                        | modifications(etat, sa_seule=True))
    verdict = reponse.get("verdict")
    if verdict not in ("accord", "refus"):
        raise ValueError(f"verdict attendu 'accord' ou 'refus', reçu {verdict!r}")
    commentaire = reponse.get("commentaire", "")
    journal = [f"SF4 : analyse système : {verdict} {commentaire}".rstrip()]
    if verdict == "accord":
        # la dernière demande de l'ingénieur (refus de la proposition finale) vaut aussi pour les exigences
        rappel = (f"Demande de l'ingénieur, toujours à respecter : {etat['demande']}" if etat.get("demande") else "")
        # l'étape des exigences ouvre son propre cycle de corrections automatiques (sinon celles de la SA l'amputent)
        return {"sa_validee": True, "retour": rappel, "plafond": etat["corrections"] + etat["max_corrections"],
                "journal": journal}
    refus = etat.get("refus", 0) + 1
    corrections = etat["corrections"] + 1
    return {"corrections": corrections, "plafond": corrections + etat["max_corrections"], "refus": refus,
            "demande": commentaire, "retour": f"Refus de l'ingénieur (analyse système) : {commentaire}",
            "statut": "refuse" if refus > etat["max_corrections"] else "en_cours", "journal": journal}


# SF5 : exporter (état approuvé uniquement) : copie Capella optionnelle, JSON et spécification
def noms_elements(srd: EtatSRD) -> dict[str, str]:
    """Identifiant -> nom de chaque élément de l'état, pour situer un élément cité par une anomalie."""
    return {e.id: e.nom for groupe in (srd.capacites, srd.fonctions, srd.echanges, srd.chaines, srd.exigences,
                                       srd.contraintes) for e in groupe}


def specification_markdown(srd: EtatSRD, anomalies: list[dict] | None = None) -> str:
    """anomalies : rapport SF3 au moment de l'accord (export) ; l'ingénieur a validé la proposition malgré elles,
    la spécification en garde la trace. None : pas de section (aperçu de la proposition, run.py)."""
    fct = {f.id: f.nom for f in srd.fonctions}
    lignes = [f"# Spécification système\n\nBesoin : {srd.besoin}\n", "## Capacités"]
    lignes += [f"- {c.id} {c.nom} : {', '.join(c.fonctions)}" for c in srd.capacites]
    lignes += ["\n## Fonctions"] + [f"- {f.id} {f.nom} (allouée à {f.allouee_a})" for f in srd.fonctions]
    lignes += ["\n## Chaînes fonctionnelles"] + [
        f"- {c.id} {c.nom}" + (f" (décrit {c.capacite})" if c.capacite else "") + f" : {' > '.join(c.fonctions)}"
        for c in srd.chaines]
    lignes += ["\n## Exigences"]
    for r in srd.exigences:
        sources = [f"{l.fonction} {fct.get(l.fonction, '?')}" for l in srd.liens if l.exigence == r.id]
        lignes.append(f"- **{r.id}** {r.texte}\n  - Fonctions sources : {', '.join(sources)}")
    if srd.contraintes:
        noms = fct | {c.id: c.nom for c in srd.capacites} | {c.id: c.nom for c in srd.chaines}
        lignes += ["\n## Contraintes (exigences non fonctionnelles)"]
        for ct in srd.contraintes:
            cibles = ", ".join(el if el == "Systeme" else f"{el} {noms.get(el, '?')}" for el in ct.elements)
            origine = f" (exigence {ct.origine})" if ct.origine else ""
            lignes.append(f"- **{ct.id}** {ct.texte}{origine}\n  - Contraint : {cibles}")
    if anomalies is not None:
        lignes += ["\n## Anomalies acceptées à la validation"]
        noms = noms_elements(srd)
        lignes += [f"- [{a['code']}] {a['element']} {noms.get(a['element'], '')}".rstrip() + f" : {a['message']}"
                   + (" (déjà dans le modèle d'entrée)" if a.get("preexistante") else "") for a in anomalies] \
            or ["Aucune : la proposition validée ne portait aucune anomalie SF3."]
    return "\n".join(lignes) + "\n"


# SF5 : agent documentaire (Spécification Système rédigée)
class RedactionIndisponible(RuntimeError):
    """Révision de la rédaction seule : réponse du rédacteur absente, vide ou incomplète. Le nœud s'arrête avant
    d'écrire quoi que ce soit : le run reste interrompu au checkpoint (reprise possible), aucun fichier n'est servi."""


def agent_documentaire(etat: EtatGraphe, llm, dossier: pathlib.Path,
                       consignes: dict[str, list[str]] | None = None) -> dict:
    """Après l'export : réécrit specification.md, et l'écrit aussi en Word (specification.docx), avec la prose de
    l'agent documentaire autour des sections exactes écrites par le code (sf5.documentaire). Sur l'état
    approuvé seulement ; un seul appel, sans boucle. Si le LLM échoue, la spécification garde les sections
    exactes, avec des textes génériques à la place de la prose."""
    from sf5 import documentaire
    spec = dossier / "specification.md"
    if not etat.get("etat") or not spec.exists():
        return {}
    srd = EtatSRD.model_validate(etat["etat"])
    approuve = dossier / "etat_approuve.json"   # écrit par export : noms suffixés dans Capella (I_19) repris
    if approuve.exists():
        noms = noms_elements(EtatSRD.model_validate_json(approuve.read_text(encoding="utf-8")))
        for el in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences, *srd.contraintes]:
            el.nom = noms.get(el.id, el.nom)
    # En rédaction seule, aucun appel n'a encore appliqué les refus intermédiaires : tous doivent parvenir
    # au rédacteur, pas seulement le dernier. Hors de cette portée, conserver le comportement historique.
    refus_redaction = [d.commentaire for d in srd.decisions if d.verdict == "refus"] if redaction_seule(etat) else []
    demandes = [d for d in dict.fromkeys((etat.get("demande_revision", ""), *refus_redaction,
                                         etat.get("demande", ""))) if d]
    demande = " ; puis : ".join(demandes) if etat.get("version_precedente") else ""
    precedente = (etat["cas"].get("revision") or {}).get("specification_precedente") if demande else None
    msg = [SystemMessage(prompts.systeme("documentaire", consignes)),
           HumanMessage(documentaire.message_utilisateur(srd)
                        + (f"\n\nDemande de révision de l'ingénieur, à appliquer à la rédaction si elle la concerne "
                           f": {demande}. En cas de contradiction entre ces demandes, la plus récente prime."
                           if demande else "")
                        + (prompts.bloc_specification_precedente(precedente) if precedente else ""))]
    redacteur = getattr(llm, "model_name", None) or getattr(llm, "model", None) or llm._llm_type
    maj: dict[str, Any] = {}
    try:
        texte, conso = appeler(llm, msg, "DOCUMENTAIRE")
        maj["consommation"] = [conso]
        d, _ = charger_json(texte)
    except Exception as e:   # étape de mise en forme : son échec ne doit pas faire perdre l'export
        if redaction_seule(etat):   # la prose est tout ce que cette révision produit : jamais de texte générique
            raise RedactionIndisponible(f"l'agent documentaire n'a pas répondu ({type(e).__name__} : "
                                        f"{str(e)[:200]}) ; la révision peut être reprise") from e
        d, journal = None, [f"SF5 : agent documentaire indisponible ({type(e).__name__}) : spécification sans "
                            "textes rédigés"]
    else:
        journal = []
    redaction, notes = documentaire.valider_redaction(d, srd)
    if redaction_seule(etat):   # avant toute écriture : un paragraphe attendu manquant ne passe pas en silence
        manquants = [m for m in ("introduction", "contexte") if not redaction[m]] \
            + [f"description de {c.id}" for c in srd.capacites if c.id not in redaction["capacites"]]
        if manquants:
            raise RedactionIndisponible("rédaction incomplète, paragraphe(s) absent(s) ou écarté(s) : "
                                        + ", ".join(manquants) + (" (" + " ; ".join(notes) + ")" if notes else "")
                                        + " ; la révision peut être reprise")
    from sf5.images import existantes   # vues produites par l'export, liens relatifs pour le Markdown
    vues = [(s.relative_to(dossier).as_posix(), p, legende) for s, p, legende in existantes(srd, dossier)]
    contenu = documentaire.blocs(srd, etat.get("anomalies", []), redaction, str(redacteur), vues)
    spec.write_text(documentaire.markdown(contenu), encoding="utf-8")
    word = spec.with_suffix(".docx")   # même contenu, au format que l'ingénieur relit et diffuse
    try:
        documentaire.word(contenu, word, titre=contenu[0][2])
    except Exception as e:   # mise en forme : son échec ne fait perdre ni l'export ni specification.md
        word.unlink(missing_ok=True)
        echec_word = [f"SF5 : spécification Word non écrite ({type(e).__name__} : {str(e)[:200]}) ; "
                      "specification.md est à jour"]
    else:
        maj["fichiers"] = [*etat.get("fichiers", []), str(word)]
        echec_word = []
    n = bool(redaction["introduction"]) + bool(redaction["contexte"]) + len(redaction["capacites"])
    if not journal:
        journal = [f"SF5 : agent documentaire : spécification rédigée ({n} paragraphe(s) sur "
                   f"{2 + len(srd.capacites)})"]
    journal += ([f"SF5 : agent documentaire : {x}" for x in notes] + echec_word
                + _consignes_appliquees("documentaire", consignes))
    return maj | {"journal": journal}


def sujet_projet(srd: EtatSRD) -> str:
    """Idée principale du système, pour nommer le projet Capella : titre de l'agent SA, sinon le besoin (les
    tournures orales d'une dictée, « je souhaite que... », sont filtrées par nom_projet), sinon la première
    capacité ou la première exigence."""
    return (srd.titre or srd.besoin or " ".join(c.nom for c in srd.capacites[:1])
            or " ".join(r.texte for r in srd.exigences[:1]))


def importer_dans_capella(copie_aird: pathlib.Path, origine: pathlib.Path | None = None) -> tuple[list[str], bool]:
    """Import automatique de la copie dans le workspace Capella (CAPELLA_HOME et CAPELLA_WORKSPACE dans .env),
    validation par Capella puis ouverture de Capella. Sans configuration : rien, la copie s'importe à la main.
    origine : modèle dont la copie est issue ; ses propres erreurs de validation ne sont pas comptées."""
    import os
    import subprocess
    from sf5.import_capella import configuration, importer, ouvrir_capella
    conf = configuration()
    if conf is None:
        return [], True
    try:
        ri = importer(copie_aird, copie_aird.parent.name, *conf, origine=origine)   # nom unique par run (nom_projet)
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"SF5 : import Capella impossible : {e}"], False
    journal = [f"SF5 : {n}" for n in ri.notes]
    if ri.ok:
        journal.append(f"SF5 : importé dans Capella ({ri.projet}), validation Capella : 0 erreur, "
                       f"{ri.avertissements} avertissement(s)")
        if os.getenv("CAPELLA_OUVRIR", "1") != "0":
            try:
                ouvrir_capella(*conf)
                journal.append(f"SF5 : Capella ouvert sur le workspace {conf[1]}")
            except OSError as e:
                journal.append(f"SF5 : Capella non ouvert : {e}")
    journal += [f"SF5 : import Capella : {e}" for e in ri.erreurs]
    return journal, ri.ok


APRES_IMPORT_DIRECT = ("SF5 : import direct : votre projet est modifié sur le disque. Dans Capella : sélectionner le "
                       "projet puis F5 (File > Refresh), fermer et rouvrir le .aird ; si Capella propose de recharger, "
                       "accepter, sans enregistrer l'ancienne session (elle écraserait l'import) ; puis Validate Model")


def export(etat: EtatGraphe, dossier: pathlib.Path, modele: pathlib.Path | None = None,
           en_place: bool = False) -> dict:
    """modele : .aird d'origine ; s'il est donné, l'état est écrit dans une copie (dossier/<projet>).
    en_place : import automatique dans le projet lui-même, après sauvegarde (dossier/sauvegarde_...)."""
    srd = EtatSRD.model_validate(etat["etat"])
    if not srd.decisions or srd.decisions[-1].verdict != "accord":
        raise RuntimeError("export interdit sans accord humain")
    dossier.mkdir(parents=True, exist_ok=True)
    journal, fichiers, statut = [], [], "exporte"
    if modele is not None:
        from sf5.export_capella import exporter, exporter_en_place, nom_projet   # import tardif : capellambse
        try:
            if en_place:
                rap = exporter_en_place(srd, modele, dossier)
            else:   # copie nommée d'après la demande et le run ; racine du modèle renommée hors S3
                nom = nom_projet(sujet_projet(srd), dossier.name)
                titre = None if srd.scenario is Scenario.S3 else (
                    srd.titre or nom.rsplit("_", 1)[0].replace("_", " ").capitalize())
                rap = exporter(srd, modele, dossier, nom=nom, titre=titre)
        except Exception as erreur:   # toute erreur d'écriture : l'état approuvé est tout de même enregistré
            detail = str(erreur) if isinstance(erreur, ValueError | FileExistsError) else \
                f"{type(erreur).__name__} : {erreur}"
            journal.append(f"SF5 : {'import direct' if en_place else 'copie Capella'} impossible : {detail}")
            statut = "export_incomplet"
        else:
            for el in [*srd.capacites, *srd.fonctions, *srd.echanges, *srd.chaines, *srd.exigences,
                       *srd.contraintes]:
                el.uuid_capella = rap.uuids.get(el.id, el.uuid_capella)
                el.nom = rap.noms.get(el.id, el.nom)   # nom suffixé dans Capella (I_19), repris par la spécification
            fichiers.append(rap.modele)
            if rap.sauvegarde:
                journal.append(f"SF5 : sauvegarde du projet avant import direct : {rap.sauvegarde}")
            journal.append(f"SF5 : {'import direct' if en_place else 'copie Capella'} {rap.crees} créés, "
                           f"{rap.repris} repris, relecture {'OK' if rap.ok else 'KO'}")
            if en_place and rap.ok:   # recette du 22/11 : rien ne disait quoi faire dans Capella après l'écriture
                journal.append(APRES_IMPORT_DIRECT)
            elif en_place:   # projet écrit mais relecture KO : pas de marche à suivre noyée parmi les échecs
                journal.append(f"SF5 : import direct : relecture KO, votre projet est modifié sur le disque ; pour "
                               f"revenir en arrière, recopier la sauvegarde {rap.sauvegarde}")
            journal += [f"SF5 : {err}" for err in rap.erreurs] + [f"SF5 : {n}" for n in rap.notes]
            if not rap.ok:
                statut = "export_incomplet"
            elif not en_place:   # import direct : le projet est déjà dans le workspace de l'ingénieur
                journal_import, ok = importer_dans_capella(pathlib.Path(rap.modele), pathlib.Path(modele))
                journal += journal_import
                if not ok:
                    statut = "export_incomplet"
    srd.journal = list(etat.get("journal", [])) + journal
    json_ = dossier / "etat_approuve.json"
    spec = dossier / "specification.md"
    json_.write_text(srd.model_dump_json(indent=2), encoding="utf-8")
    anomalies = etat.get("anomalies", [])   # dernier rapport SF3, celui que l'ingénieur a vu en donnant son accord
    spec.write_text(specification_markdown(srd, anomalies), encoding="utf-8")
    try:   # vues de l'état approuvé (SVG, PNG pour le Word) : dossier/diagrammes, reprises par la spécification
        from sf5 import images
        vues = images.produire(srd, dossier)
    except Exception as e:   # mise en forme : son échec ne fait pas perdre l'export
        journal.append(f"SF5 : images des vues non produites ({type(e).__name__} : {e})")
    else:
        journal.append(f"SF5 : {len(vues)} vue(s) en image dans {dossier / 'diagrammes'}")
        fichiers += [str(p or s) for s, p, _ in vues[:1]]   # l'architecture SA, téléchargeable dans l'interface
    if anomalies:
        n = len(anomalies)   # ligne affichée telle quelle dans la bulle d'export de l'interface
        journal.append(f"SF5 : {n} {'anomalie acceptée' if n == 1 else 'anomalies acceptées'} à la validation, "
                       f"{'listée' if n == 1 else 'listées'} dans specification.md")
    return {"statut": statut, "fichiers": [str(json_), str(spec), *fichiers],
            "journal": [*journal, "SF5 : export"]}
