"""Extrait la couche SA d'un modèle Capella vers l'état JSON (sf3.etat.EtatSRD).

Usages :
  - produire une référence pour évaluer les sorties des agents (S1, S2)
  - produire l'entrée du scénario S3 (modèle SA seul)
Usage : python -m cas.extracteur "modele.aird" cas/references/ife_sa.json
"""
from __future__ import annotations
import html
import pathlib
import re
import sys
import warnings
import capellambse
from sf3.etat import SYSTEME, Capacite, Chaine, Contrainte, Echange, EtatSRD, Exigence, Fonction, Lien, Scenario

warnings.filterwarnings("ignore")


def _texte(riche: object) -> str:
    """Texte riche de Capella (HTML) -> texte brut : balises retirées, entités décodées. Sans cela, une exigence
    « < 2 s » exportée par SF5 revient « &lt; 2 s » en S3."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(riche or ""))).split())


def _alloc(f) -> str:
    """Composant de la fonction. Une fonction mère n'est pas allouée dans Capella (règles DWF_DC_09/15) : elle
    prend l'allocation de ses sous-fonctions quand elles l'ont toutes en commun (sinon, elle était toujours
    rangée au Système, même quand toute sa décomposition appartient à un acteur)."""
    owner = getattr(f, "owner", None)
    if owner is not None:
        return owner.name if getattr(owner, "is_actor", False) else SYSTEME
    enfants = {_alloc(c) for c in getattr(f, "functions", [])}
    return enfants.pop() if len(enfants) == 1 else SYSTEME


def extraire(chemin_aird: str, besoin: str = "") -> EtatSRD:
    m = capellambse.MelodyModel(chemin_aird)
    sa = m.sa
    root = sa.root_function
    fonctions = [f for f in sa.all_functions if f.uuid != root.uuid]
    ids: dict[str, str] = {}
    compteur: dict[str, int] = {}   # dernier numéro attribué par préfixe
    exigences_capella, contraintes_capella = list(m.search("Requirement")), list(sa.constraints)
    # identifiants déjà portés par le modèle (écrits par SF5 : « identifier » d'une exigence, début du résumé d'une
    # contrainte) : repris s'ils sont uniques, pour que les ID d'un run précédent restent valables en S3
    portes = {r.uuid: r.identifier for r in exigences_capella if re.fullmatch(r"REQ-\d{3,}", r.identifier or "")}
    portes |= {c.uuid: x.group(0) for c in contraintes_capella if (x := re.match(r"CTR-\d{3,}\b", c.summary or ""))}
    valeurs = list(portes.values())
    reserves = {v for v in valeurs if valeurs.count(v) == 1}

    def nid(obj, pfx):
        if obj.uuid not in ids:
            if portes.get(obj.uuid) in reserves:
                ids[obj.uuid] = portes[obj.uuid]
            else:
                n = compteur.get(pfx, 0) + 1
                while f"{pfx}-{n:03d}" in reserves:
                    n += 1
                compteur[pfx] = n
                ids[obj.uuid] = f"{pfx}-{n:03d}"
        return ids[obj.uuid]

    fcts = []
    for f in fonctions:
        parent = f.parent if getattr(f, "parent", None) is not None and f.parent.uuid != root.uuid else None
        fcts.append({"obj": f, "parent": parent})
    etat_fcts = [Fonction(id=nid(x["obj"], "FCT"), nom=x["obj"].name, source="import",
                          uuid_capella=x["obj"].uuid, allouee_a=_alloc(x["obj"])) for x in fcts]
    for ef, x in zip(etat_fcts, fcts):
        if x["parent"] is not None and x["parent"].uuid in ids:
            ef.parent = ids[x["parent"].uuid]

    caps = [Capacite(id=nid(c, "CAP"), nom=c.name, source="import", uuid_capella=c.uuid,
                     fonctions=[ids[f.uuid] for f in c.involved_functions if f.uuid in ids])
            for c in sa.all_capabilities]

    echs = []
    for e in sa.all_function_exchanges:
        s, t = e.source.parent, e.target.parent
        if s.uuid in ids and t.uuid in ids:
            echs.append(Echange(id=nid(e, "EXC"), nom=e.name or "(sans nom)", source="import",
                                uuid_capella=e.uuid, source_fct=ids[s.uuid], cible_fct=ids[t.uuid]))

    cap_de_chaine = {ch.uuid: c.uuid for c in sa.all_capabilities for ch in getattr(c, "involved_chains", [])}
    chaines = [Chaine(id=nid(ch, "CHN"), nom=ch.name, source="import", uuid_capella=ch.uuid,
                      fonctions=[ids[f.uuid] for f in ch.involved_functions if f.uuid in ids],
                      echanges=[ids[e.uuid] for e in ch.involved_links if e.uuid in ids],
                      capacite=ids.get(cap_de_chaine.get(ch.uuid)))
               for ch in sa.all_functional_chains]

    exigences, liens = [], []
    for r in exigences_capella:
        rid = nid(r, "REQ")
        nom = r.long_name or r.identifier or rid   # une exigence sans texte ne doit pas rendre le modèle illisible
        exigences.append(Exigence(id=rid, nom=nom, texte=_texte(r.text) or nom, source="import", uuid_capella=r.uuid))
        for rel in getattr(r, "relations", []):
            tgt = getattr(rel, "target", None)
            if tgt is not None and tgt.uuid in ids and ids[tgt.uuid].startswith("FCT"):
                liens.append(Lien(exigence=rid, fonction=ids[tgt.uuid]))

    # contraintes de la SA (exigences non fonctionnelles, écrites par SF5 sous m.sa.constraints)
    racine = sa.root_component.uuid
    contraintes = []
    for c in contraintes_capella:
        cid = nid(c, "CTR")
        origine = re.search(r"exigence d'origine (REQ-\d{3,})", c.summary or "")
        elements = [SYSTEME if e.uuid == racine else ids[e.uuid] for e in c.constrained_elements
                    if e.uuid == racine or ids.get(e.uuid, "")[:3] in ("CAP", "CHN", "FCT")]
        contraintes.append(Contrainte(id=cid, nom=c.name or cid, texte=_texte(c.description) or c.name or cid,
                                      origine=origine.group(1) if origine else None, elements=elements,
                                      source="import", uuid_capella=c.uuid))

    return EtatSRD(scenario=Scenario.S3, besoin=besoin, capacites=caps, fonctions=etat_fcts,
                   echanges=echs, chaines=chaines, exigences=exigences, liens=liens, contraintes=contraintes)


if __name__ == "__main__":
    etat = extraire(sys.argv[1], besoin=sys.argv[3] if len(sys.argv) > 3 else "")
    out = pathlib.Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(etat.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")
    print(f"{out} : {len(etat.capacites)} capacités, {len(etat.fonctions)} fonctions, "
          f"{len(etat.echanges)} échanges, {len(etat.chaines)} chaînes, {len(etat.exigences)} exigences, "
          f"{len(etat.contraintes)} contraintes")
