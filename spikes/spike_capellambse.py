"""Spike : lever le risque d'écriture Capella (slide 8).
Usage : python spikes/spike_capellambse.py "chemin/vers/modele.aird"
Travaille sur une COPIE du modèle, puis relit la copie.
Types passés explicitement à create() : sans eux capellambse 0.8 crée des LogicalFunction (LA) dans la SA.
Version complète et intégrée au graphe : sf5/export_capella.py.
Étape manuelle ensuite : ouvrir la copie dans Capella et vérifier (Project Explorer + diagrammes).
"""
import hashlib
import pathlib
import shutil
import sys
import warnings
import capellambse
warnings.filterwarnings("ignore")

src = pathlib.Path(sys.argv[1]).parent
dst = src.parent / (src.name + "_copie_spike")
shutil.rmtree(dst, ignore_errors=True)
shutil.copytree(src, dst)
aird = dst / pathlib.Path(sys.argv[1]).name


def md5(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


avant = md5(aird)

m = capellambse.MelodyModel(str(aird))
root = m.sa.root_function
f1 = root.functions.create("SystemFunction", name="SPIKE Acquerir position")
f2 = root.functions.create("SystemFunction", name="SPIKE Calculer trajectoire")
ex = root.exchanges.create("FunctionalExchange", name="SPIKE Position",
                           source=f1.outputs.create("FunctionOutputPort", name="out"),
                           target=f2.inputs.create("FunctionInputPort", name="in"))
cap = m.sa.capability_pkg.capabilities.create("Capability", name="SPIKE Naviguer")
for f in (f1, f2):  # append produit un xsi:type invalide : créer l'implication explicitement
    cap.function_involvements.create("AbstractFunctionAbstractCapabilityInvolvement", involved=f)
mods = m.search("CapellaModule")
req = None
if mods:
    req = mods[0].requirements.create(identifier="SPIKE-REQ-001", long_name="Calcul trajectoire",
                                      text="Le systeme doit calculer une trajectoire en moins de 2 s.")
    req.relations.create("CapellaOutgoingRelation", target=f2)
m.save()

m2 = capellambse.MelodyModel(str(aird))
ids = [f1.uuid, f2.uuid, ex.uuid, cap.uuid] + ([req.uuid] if req else [])
print("Copie :", dst)
print("Elements relus :", all(m2.by_uuid(u) for u in ids))
print("Capacite -> fonctions :", [f.name for f in m2.by_uuid(cap.uuid).involved_functions])
print("Exigence liee :", [r.target.name for r in m2.by_uuid(req.uuid).relations] if req else "aucun module d'exigences")
print(".aird modifie :", md5(aird) != avant, "(False = diagrammes non mis a jour, a creer dans Capella)")
