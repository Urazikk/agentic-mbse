import json, pathlib
from sf3.etat import EtatSRD
from cas.comparateur import comparer, similarite

REF = pathlib.Path(__file__).parent.parent / "cas/references/ife_sa.json"


def test_similarite():
    assert similarite("Watch Video on Private Screen", "watch video on the private screen") > 0.9
    assert similarite("Calculer trajectoire", "Transmettre vidéo") < 0.5


def test_reference_contre_elle_meme():
    ref = EtatSRD.model_validate_json(REF.read_text(encoding="utf-8"))
    r = comparer(ref, ref)
    assert r["fonctions"]["f1"] == 1.0 and r["capacites"]["f1"] == 1.0 and r["echanges"]["rappel"] == 1.0


def test_sortie_partielle():
    ref = EtatSRD.model_validate_json(REF.read_text(encoding="utf-8"))
    d = json.loads(ref.model_dump_json())
    d["fonctions"] = d["fonctions"][: len(d["fonctions"]) // 2]
    d["capacites"] = []
    gen = EtatSRD.model_validate(d)
    r = comparer(ref, gen)
    assert 0 < r["fonctions"]["rappel"] < 1 and r["fonctions"]["precision"] == 1.0
    assert r["capacites"]["rappel"] == 0
