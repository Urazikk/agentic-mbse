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


def test_cas_aida_complets():
    """Cas drone AIDA : fichiers présents, référence valide, 27 exigences système en entrée S2."""
    import json
    from sf3.etat import EtatSRD
    for nom in ("aida_s1", "aida_s2", "aida_s3"):
        cas = json.loads(pathlib.Path(f"cas/definitions/{nom}.json").read_text(encoding="utf-8"))
        ref = EtatSRD.model_validate_json(pathlib.Path(cas["reference"]).read_text(encoding="utf-8"))
        assert len(ref.fonctions) == 22 and len(ref.capacites) == 12
    s2 = json.loads(pathlib.Path("cas/definitions/aida_s2.json").read_text(encoding="utf-8"))
    import re   # plus aucune balise HTML du modèle d'origine (« <20kt » est du texte)
    assert len(s2["exigences_fournies"]) == 27
    assert not any(re.search(r"</?[a-zA-Z][^>]*>", e) for e in s2["exigences_fournies"])
    s3 = EtatSRD.model_validate_json(pathlib.Path("cas/entrees/aida_s3_troue.json").read_text(encoding="utf-8"))
    assert len(s3.fonctions) == 19


def test_similarite_ignore_etiquettes():
    """AIDA nomme ses fonctions « [SysFun_3] Provide drone navigation data » : l'étiquette n'est pas du sens."""
    assert similarite("[SysFun_3] Provide drone navigation data", "Provide drone navigation data") == 1.0
