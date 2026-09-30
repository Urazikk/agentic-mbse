import json
import pathlib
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
    d["fonctions"] = d["fonctions"][::2]   # une fonction sur deux (les premières sont des fonctions d'acteurs)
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


def test_comparer_liens():
    """Liens notés sur les exigences qui ont un lien de référence ; fonctions appariées par nom."""
    from sf3.etat import Exigence, Fonction, Lien
    ref = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-001", nom="Acquérir des images"),
                             Fonction(id="FCT-002", nom="Analyser les images")],
                  exigences=[Exigence(id="REQ-001", nom="a", texte="a"), Exigence(id="REQ-002", nom="b", texte="b")],
                  liens=[Lien(exigence="REQ-001", fonction="FCT-001"), Lien(exigence="REQ-001", fonction="FCT-002")])
    gen = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-010", nom="Analyser les images"),
                             Fonction(id="FCT-011", nom="Acquérir des images")],
                  exigences=[Exigence(id="REQ-001", nom="a", texte="a"), Exigence(id="REQ-002", nom="b", texte="b")],
                  liens=[Lien(exigence="REQ-001", fonction="FCT-011"), Lien(exigence="REQ-002", fonction="FCT-010")])
    s = comparer(ref, gen)["liens"]   # REQ-002 non notée ; 1 lien attendu sur 2 retrouvé, aucun faux
    assert (s["rappel"], s["precision"]) == (0.5, 1.0)


def test_exigences_fournies_numerotees():
    """S2 : l'agent reçoit REQ-001... et doit garder ces identifiants (traçabilité entrée-sortie)."""
    from orchestration.prompts import utilisateur_exigences
    txt = utilisateur_exigences({"exigences_fournies": ["Le système doit A.", "Le système doit B."]}, "{}")
    assert "- REQ-001 : Le système doit A." in txt and "- REQ-002 : Le système doit B." in txt


def test_agent_exigences_recoit_le_besoin():
    """Un document déposé laisse au besoin des exigences sans « doit » (« Rechargement : en moins de 15 minutes ») :
    l'agent Exigences les voit et peut les ajouter après les exigences fournies. Sans besoin (S3), rien n'est ajouté."""
    from orchestration.prompts import SYSTEME_EXIGENCES, utilisateur_exigences
    txt = utilisateur_exigences({"besoin": "Rechargement : en moins de 15 minutes.",
                                 "exigences_fournies": ["Le système doit A."]}, "{}")
    assert txt.startswith("Besoin : Rechargement : en moins de 15 minutes.") and "- REQ-001 : Le système doit A." in txt
    assert "Besoin" not in utilisateur_exigences({"besoin": "", "exigences_fournies": ["A"]}, "{}")
    assert "numérotée après la dernière exigence fournie" in SYSTEME_EXIGENCES


def test_lien_vers_sous_fonction():
    """Une SA générée plus détaillée : un lien vers une sous-fonction compte pour la fonction de référence
    appariée à son parent."""
    from sf3.etat import Exigence, Fonction, Lien
    ref = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-001", nom="Acquérir des images")],
                  exigences=[Exigence(id="REQ-001", nom="a", texte="a")],
                  liens=[Lien(exigence="REQ-001", fonction="FCT-001")])
    gen = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-001", nom="Acquérir des images"),
                                            Fonction(id="FCT-002", nom="Régler la caméra", parent="FCT-001")],
                  exigences=[Exigence(id="REQ-001", nom="a", texte="a")],
                  liens=[Lien(exigence="REQ-001", fonction="FCT-002")])
    assert comparer(ref, gen)["liens"]["f1"] == 1.0


def test_catalogue_fonctions_pour_agent_exigences():
    """L'agent Exigences reçoit les fonctions du Système séparées de celles des acteurs."""
    from orchestration.prompts import catalogue_fonctions, utilisateur_exigences
    sa = json.dumps({"fonctions": [{"id": "FCT-001", "nom": "Acquérir des images", "allouee_a": "Systeme"},
                                   {"id": "FCT-002", "nom": "Régler la caméra", "allouee_a": "Systeme",
                                    "parent": "FCT-001"},
                                   {"id": "FCT-003", "nom": "Programmer la mission", "allouee_a": "Télépilote"}]})
    cat = catalogue_fonctions(sa)
    systeme, acteurs = cat.split("Fonctions des acteurs")
    assert "FCT-001 : Acquérir des images" in systeme
    assert "FCT-002 : Régler la caméra (sous-fonction de FCT-001)" in systeme
    assert "FCT-003" in acteurs and "FCT-003" not in systeme
    assert catalogue_fonctions("pas du json") == ""
    assert "Catalogue" in utilisateur_exigences({"exigences_fournies": ["A"]}, sa)


def test_cas_aida_liens():
    """Cas de mesure des liens seuls : SA d'AIDA complète en entrée S3, 27 exigences, référence des liens."""
    cas = json.loads(pathlib.Path("cas/definitions/aida_liens.json").read_text(encoding="utf-8"))
    s2 = json.loads(pathlib.Path("cas/definitions/aida_s2.json").read_text(encoding="utf-8"))
    assert cas["scenario"] == "S3" and cas["exigences_fournies"] == s2["exigences_fournies"]
    entree = EtatSRD.model_validate_json(pathlib.Path(cas["modele_entree"]).read_text(encoding="utf-8"))
    ref = EtatSRD.model_validate_json(pathlib.Path(cas["reference"]).read_text(encoding="utf-8"))
    assert {f.id for f in entree.fonctions} >= {l.fonction for l in ref.liens}   # mêmes identifiants


def test_reference_a_plat_comparee_aux_fonctions_principales():
    """AIDA n'a pas de décomposition : les sous-fonctions générées ne pénalisent pas la précision."""
    from sf3.etat import Fonction
    ref = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-001", nom="Acquérir des images")])
    gen = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-001", nom="Acquérir des images"),
                                            Fonction(id="FCT-002", nom="Régler la caméra", parent="FCT-001")])
    assert comparer(ref, gen)["fonctions"]["f1"] == 1.0
    # une référence décomposée (IFE) reste comparée à toutes les fonctions système générées
    ref.fonctions.append(Fonction(id="FCT-002", nom="Stabiliser l'image", parent="FCT-001"))
    assert comparer(ref, gen)["fonctions"]["gen"] == 2


def test_consigne_niveaux_s1_s2_seulement():
    """S1 et S2 : SA à construire en deux niveaux ; S3 : on garde la structure du modèle existant."""
    from orchestration.prompts import CONSIGNE_NIVEAUX, utilisateur_sa
    assert CONSIGNE_NIVEAUX in utilisateur_sa({"scenario": "S2", "exigences_fournies": ["A"]})
    assert CONSIGNE_NIVEAUX in utilisateur_sa({"scenario": "S1", "besoin": "Un drone"})
    assert CONSIGNE_NIVEAUX not in utilisateur_sa({"scenario": "S3"}, existant={"fonctions": []})



def test_liens_apparies_aux_seules_fonctions_du_systeme():
    """Une fonction d'acteur homonyme ne capte pas l'appariement : le lien vers « Gérer les pannes » compte
    pour la fonction système de référence, pas pour la fonction du télépilote au même nom."""
    from sf3.etat import Exigence, Fonction, Lien
    ref = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-001", nom="Gérer les pannes du drone"),
                                            Fonction(id="FCT-002", nom="Gérer les pannes", allouee_a="Télépilote")],
                  exigences=[Exigence(id="REQ-001", nom="a", texte="a")],
                  liens=[Lien(exigence="REQ-001", fonction="FCT-001")])
    gen = EtatSRD(scenario="S2", fonctions=[Fonction(id="FCT-010", nom="Gérer les pannes")],
                  exigences=[Exigence(id="REQ-001", nom="a", texte="a")],
                  liens=[Lien(exigence="REQ-001", fonction="FCT-010")])
    assert comparer(ref, gen)["liens"]["f1"] == 1.0


def test_echanges_apparies_un_pour_un():
    """Deux échanges de référence entre les mêmes fonctions et un seul généré : rappel 0,5, précision 1 (avant :
    les deux comptaient, précision 2,0 et F1 1,33)."""
    fonctions = [{"id": "FCT-001", "nom": "Acquérir la position"}, {"id": "FCT-002", "nom": "Calculer la trajectoire"}]
    x = {"source_fct": "FCT-001", "cible_fct": "FCT-002"}
    ref = EtatSRD.model_validate({"scenario": "S2", "fonctions": fonctions, "echanges": [
        {"id": "EXC-001", "nom": "Position", **x}, {"id": "EXC-002", "nom": "Vitesse", **x}]})
    gen = EtatSRD.model_validate({"scenario": "S2", "fonctions": fonctions,
                                  "echanges": [{"id": "EXC-001", "nom": "Position", **x}]})
    s = comparer(ref, gen)["echanges"]
    assert (s["rappel"], s["precision"]) == (0.5, 1.0)
