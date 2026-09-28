"""Extrait la couche SA d'un modèle Capella vers l'état JSON (sf3.etat.EtatSRD).

Usages :
  - produire une référence pour évaluer les sorties des agents (S1, S2)
  - produire l'entrée du scénario S3 (modèle SA seul)
Usage : python -m cas.extracteur "modele.aird" cas/references/ife_sa.json
"""
from __future__ import annotations
import json, pathlib, sys, warnings
import capellambse
from sf3.etat import Capacite, Chaine, Contrainte, Echange, EtatSRD, Exigence, Fonction, Lien, Scenario

warnings.filterwarnings("ignore")


def _alloc(f) -> str:
    owner = getattr(f, "owner", None)
    if owner is None:
        return "Systeme"
    return "Systeme" if not getattr(owner, "is_actor", False) else owner.name


def extraire(chemin_aird: str, besoin: str = "") -> EtatSRD:
    m = capellambse.MelodyModel(chemin_aird)
    sa = m.sa
    root = sa.root_function
    fonctions = [f for f in sa.all_functions if f.uuid != root.uuid]
    ids: dict[str, str] = {}

    def nid(obj, pfx, compteur={}):
        if obj.uuid not in ids:
            compteur[pfx] = compteur.get(pfx, 0) + 1
            ids[obj.uuid] = f"{pfx}-{compteur[pfx]:03d}"
        return ids[obj.uuid]

    fcts = []
    for f in fonctions:
        parent = f.parent if getattr(f, "parent", None) is not None and f.parent.uuid != root.uuid else None
        fcts.append(dict(obj=f, parent=parent))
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
        s, t = e.source.owner, e.target.owner
        if s.uuid in ids and t.uuid in ids:
            echs.append(Echange(id=nid(e, "EXC"), nom=e.name or "(sans nom)", source="import",
                                uuid_capella=e.uuid, source_fct=ids[s.uuid], cible_fct=ids[t.uuid]))

    cap_de_chaine = {ch.uuid: c.uuid for c in sa.all_capabilities for ch in getattr(c, "involved_chains", [])}
    chaines = [Chaine(id=nid(ch, "CHN"), nom=ch.name, source="import", uuid_capella=ch.uuid,
                      fonctions=[ids[f.uuid] for f in ch.involved_functions if f.uuid in ids],
                      capacite=ids.get(cap_de_chaine.get(ch.uuid)))
               for ch in sa.all_functional_chains]

    exigences, liens = [], []
    for r in m.search("Requirement"):
        rid = nid(r, "REQ")
        exigences.append(Exigence(id=rid, nom=r.long_name or r.identifier or rid, texte=r.text or r.long_name or "",
                                  source="import", uuid_capella=r.uuid))
        for rel in getattr(r, "relations", []):
            tgt = getattr(rel, "target", None)
            if tgt is not None and tgt.uuid in ids and ids[tgt.uuid].startswith("FCT"):
                liens.append(Lien(exigence=rid, fonction=ids[tgt.uuid]))

    # exigences non fonctionnelles : Constraints de la SA (celles qu'écrit sf5), éléments contraints SA seulement
    from sf5.export_capella import texte_contrainte
    contraintes = []
    for c in sa.constraints:
        rid = nid(c, "REQ")
        nom = c.name.split(" ", 1)[1] if c.name.startswith(("REQ-", "REQ ")) and " " in c.name else c.name
        exigences.append(Exigence(id=rid, nom=nom or rid, texte=texte_contrainte(c) or c.name or rid,
                                  nature="non_fonctionnelle", source="import", uuid_capella=c.uuid))
        for e in c.constrained_elements:
            if e.uuid == sa.root_component.uuid:
                contraintes.append(Contrainte(exigence=rid, element="Systeme"))
            elif e.uuid in ids and not ids[e.uuid].startswith(("EXC", "REQ")):
                contraintes.append(Contrainte(exigence=rid, element=ids[e.uuid]))

    return EtatSRD(scenario=Scenario.S3, besoin=besoin, capacites=caps, fonctions=etat_fcts,
                   echanges=echs, chaines=chaines, exigences=exigences, liens=liens, contraintes=contraintes)


if __name__ == "__main__":
    etat = extraire(sys.argv[1], besoin=sys.argv[3] if len(sys.argv) > 3 else "")
    out = pathlib.Path(sys.argv[2]); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(etat.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")
    print(f"{out} : {len(etat.capacites)} capacités, {len(etat.fonctions)} fonctions, "
          f"{len(etat.echanges)} échanges, {len(etat.chaines)} chaînes, {len(etat.exigences)} exigences")
