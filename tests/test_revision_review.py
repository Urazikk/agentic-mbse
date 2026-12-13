"""Correctifs de la revue de la PR #72 (aller-retour) : exigences gardées en révision pas à pas, prompts sans textes S2
périmés, portée « rédaction seule » (modèle strictement inchangé), spécification précédente transmise au rédacteur,
détail des écarts champ par champ, erreurs de source lisibles. Sans réseau : faux LLM, tmp_path."""
import copy
import json
import pathlib
import pytest
from langgraph.types import Command
from interface import session
from orchestration import prompts, revision
from orchestration.faux_llm import FauxLLM, agent_de
from orchestration.graphe import construire_graphe
from orchestration.noeuds import RedactionIndisponible
from orchestration.revision import afficher_modifications, cas_de_revision
from sf3.ecarts import ecarts, resume
from tests.test_revision import CAS, DEMANDE, EXIG, SA, approuve, exig_revisees, sa_revisee

SPEC = "# Spécification système\n\n## 1. Introduction\n\nPremier paragraphe.\n\nDeuxième paragraphe à réécrire.\n"
MODELE = ("capacites", "fonctions", "echanges", "chaines", "exigences", "liens", "contraintes", "besoin", "titre")


def sans_uuid(valeur):
    """Contenu du modèle sans uuid ni source (posés par le code, pas par l'ingénieur)."""
    if isinstance(valeur, dict):
        return {k: sans_uuid(v) for k, v in valeur.items() if k not in ("uuid_capella", "source")}
    if isinstance(valeur, list):
        return [sans_uuid(v) for v in valeur]
    return valeur


def modele_de(etat: dict) -> dict:
    return sans_uuid({k: etat[k] for k in MODELE})


def version_riche(tmp_path) -> dict:
    """Version approuvée avec une exigence ajoutée par l'ingénieur (REQ-006, liée) et une contrainte."""
    etat = approuve(tmp_path)
    etat["exigences"].append({"id": "REQ-006", "nom": "Bruit", "texte": "Le système doit rester sous 60 dB."})
    etat["liens"].append({"exigence": "REQ-006", "fonction": "FCT-001"})
    etat["contraintes"].append({"id": "CTR-001", "nom": "Masse", "texte": "Le système doit peser moins de 2 kg.",
                                "origine": None, "elements": ["Systeme"]})
    return etat


def reponse_exigences(etat: dict, retirer: tuple[str, ...] = ()) -> str:
    return json.dumps({"exigences": [e for e in etat["exigences"] if e["id"] not in retirer],
                       "liens": [x for x in etat["liens"] if x["exigence"] not in retirer],
                       "contraintes": etat["contraintes"]})


def precedent_montre(appel: dict) -> str:
    message = appel["messages"][1].content
    return message[message.index("Proposition précédente :"):]


# 1. révision pas à pas : l'agent Exigences retrouve la version approuvée, puis la dernière proposition
def test_pas_a_pas_exigences_gardees_puis_derniere_proposition(tmp_path):
    etat = version_riche(tmp_path)
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_revisee())],
                            "EXIGENCES": [reponse_exigences(etat, retirer=("REQ-006",))]})
    cas = CAS | {"revision": {"depuis": "abc", "demande": "Renommer FCT-007", "etat": etat}}
    g = construire_graphe(llm, tmp_path / "rev")
    config = {"configurable": {"thread_id": "pap"}}
    p = g.invoke({"cas": cas, "max_corrections": 3, "pas_a_pas": True}, config)["__interrupt__"][0].value
    assert p["etape"] == "sa"
    p = g.invoke(Command(resume={"verdict": "accord"}), config)["__interrupt__"][0].value
    assert p["etape"] == "finale"
    appel = next(a for a in llm.appels if a["agent"] == "EXIGENCES")
    vu = precedent_montre(appel)   # la version approuvée entière, pas une liste vide
    assert "REQ-006" in vu and "CTR-001" in vu and "Le système doit rester sous 60 dB." in vu
    assert "REQ-002" in vu and '"exigences": []' not in vu
    # l'agent a retiré REQ-006 (à la demande implicite de la proposition) : le diff le montre, contrainte conservée
    assert [x["id"] for x in p["modifications"]["supprimes"]] == ["REQ-006"]
    assert [c["id"] for c in p["etat"]["contraintes"]] == ["CTR-001"]
    # refus commenté : la SA est revalidée, puis l'agent Exigences repart de la DERNIÈRE proposition (sans REQ-006)
    refus = Command(resume={"verdict": "refus", "commentaire": "Reformuler REQ-002"})
    p = g.invoke(refus, config)["__interrupt__"][0].value
    assert p["etape"] == "sa"
    p = g.invoke(Command(resume={"verdict": "accord"}), config)["__interrupt__"][0].value
    assert p["etape"] == "finale"
    second = [a for a in llm.appels if a["agent"] == "EXIGENCES"][1]
    vu = precedent_montre(second)
    assert "REQ-006" not in vu.split("Corrections demandées")[0]   # supprimée volontairement : pas rétablie
    assert "CTR-001" in vu and "REQ-001" in vu
    assert "REQ-006" not in {e["id"] for e in p["etat"]["exigences"]}
    assert [c["id"] for c in p["etat"]["contraintes"]] == ["CTR-001"]


def test_pas_a_pas_exigences_ajoutees_et_modifiees_conservees(tmp_path):
    """Entre deux pauses, l'étape SA ne vide ni ne rétablit rien : exigences modifiées par l'agent gardées."""
    etat = version_riche(tmp_path)
    ex = json.loads(reponse_exigences(etat))
    ex["exigences"][1]["texte"] = "Le système doit suivre une trajectoire planifiée avec 1 m de marge."
    ex["exigences"].append({"id": "REQ-007", "nom": "Chaleur", "texte": "Le système doit tenir 50 °C."})
    ex["liens"].append({"exigence": "REQ-007", "fonction": "FCT-001"})
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_revisee())], "EXIGENCES": [json.dumps(ex)]})
    cas = CAS | {"revision": {"depuis": "abc", "demande": "Renommer FCT-007", "etat": etat}}
    g = construire_graphe(llm, tmp_path / "rev")
    config = {"configurable": {"thread_id": "pap2"}}
    g.invoke({"cas": cas, "max_corrections": 3, "pas_a_pas": True}, config)
    p = g.invoke(Command(resume={"verdict": "accord"}), config)["__interrupt__"][0].value
    assert {x["id"] for x in p["modifications"]["ajoutes"]} == {"REQ-007"}
    assert {x["id"] for x in p["modifications"]["modifies"]} >= {"REQ-002", "FCT-007"}
    # nouveau refus : la SA repart des exigences proposées (REQ-007 et le texte modifié), pas de la version d'origine
    g.invoke(Command(resume={"verdict": "refus", "commentaire": "Autre nom pour FCT-007"}), config)
    g.invoke(Command(resume={"verdict": "accord"}), config)
    vu = precedent_montre([a for a in llm.appels if a["agent"] == "EXIGENCES"][-1])
    assert "REQ-007" in vu and "1 m de marge" in vu


# 2. prompts des révisions successives
def test_prompts_de_revision_sans_textes_s2_perimes():
    etat = {"exigences": [{"id": "REQ-002", "nom": "x", "texte": "Texte révisé de REQ-002."},
                          {"id": "REQ-007", "nom": "y", "texte": "Exigence ajoutée en révision."}]}
    cas = {"scenario": "S2", "besoin": "b", "exigences_fournies": ["Texte S2 obsolète A.", "Texte S2 obsolète B.",
                                                                     "Texte S2 obsolète C."],
           "revision": {"depuis": "x", "demande": "d", "etat": etat}}
    for texte in (prompts.utilisateur_sa(cas), prompts.utilisateur_exigences(cas, "{}")):
        assert "obsolète" not in texte
        assert "- REQ-002 : Texte révisé de REQ-002." in texte
        assert "- REQ-007 : Exigence ajoutée en révision." in texte   # identifiant gardé, pas REQ-003 par rang
        assert "REQ-003" not in texte.split("Proposition")[0].replace("REQ-003 n'", "")
    # hors révision : prompts strictement inchangés
    sans = {k: v for k, v in cas.items() if k != "revision"}
    assert ("Exigences système fournies :\n- REQ-001 : Texte S2 obsolète A.\n- REQ-002 : Texte S2 obsolète B.\n"
            "- REQ-003 : Texte S2 obsolète C.\n") in prompts.utilisateur_sa(sans)
    assert "\n\nExigences système fournies :\n- REQ-001" in "\n\n" + prompts.utilisateur_exigences(sans, "{}")
    assert "Exigences système de la version approuvée" not in prompts.utilisateur_exigences(sans, "{}")


def test_exigence_supprimee_ou_renommee_non_reinjectee_dans_la_revision_suivante(tmp_path):
    etat = version_riche(tmp_path)
    etat["exigences"] = [e for e in etat["exigences"] if e["id"] != "REQ-003"]   # supprimée à la révision précédente
    etat["liens"] = [x for x in etat["liens"] if x["exigence"] != "REQ-003"]
    llm = FauxLLM(reponses={"SA": [json.dumps(SA)], "EXIGENCES": [reponse_exigences(etat)]})
    g = construire_graphe(llm, tmp_path / "rev")
    g.invoke({"cas": CAS | {"revision": {"depuis": "r1", "demande": "Ajouter une note", "etat": etat}},
              "max_corrections": 3}, {"configurable": {"thread_id": "r2"}})
    message = next(a for a in llm.appels if a["agent"] == "EXIGENCES")["messages"][1].content
    avant_precedent = message.split("Proposition précédente :")[0]
    assert "REQ-003" not in avant_precedent and "REQ-006 : Le système doit rester sous 60 dB." in avant_precedent
    assert CAS["exigences_fournies"][2] not in message   # texte S2 de l'entrée initiale jamais réinjecté


# 3. portée « rédaction seule »
def cas_redaction(etat: dict, demande: str = "Réécris le deuxième paragraphe") -> dict:
    return CAS | {"revision": {"depuis": "abc", "demande": demande, "etat": etat, "portee": "redaction",
                               "specification_precedente": SPEC}}


def doc_complet(etat: dict, intro: str = "Intro révisée.") -> str:
    """Réponse complète du rédacteur : introduction, contexte et une description par capacité de l'état."""
    return json.dumps({"introduction": intro, "contexte": "Contexte.",
                       "capacites": [{"id": c["id"], "description": f"Description de {c['nom']}."}
                                     for c in etat["capacites"]]})


def llm_tentateur(etat: dict | None = None) -> FauxLLM:
    """Un LLM qui proposerait des changements de modèle s'il était appelé : il ne doit jamais l'être."""
    return FauxLLM(reponses={"SA": [json.dumps(sa_revisee())], "EXIGENCES": [json.dumps(exig_revisees())],
                             "DOCUMENTAIRE": [doc_complet(etat or approuve_cache())]})


_CACHE: dict = {}


def approuve_cache() -> dict:
    """Capacités de la version approuvée de test (le drone), sans rejouer un export."""
    if not _CACHE:
        _CACHE.update(json.loads(json.dumps({"capacites": [{"id": c["id"], "nom": c["nom"]}
                                                           for c in SA["capacites"]]})))
    return _CACHE


def test_redaction_ne_change_pas_le_modele_et_passe_par_l_accord(tmp_path):
    etat = version_riche(tmp_path)
    llm = llm_tentateur()
    g = construire_graphe(llm, tmp_path / "rev")
    config = {"configurable": {"thread_id": "red"}}
    res = g.invoke({"cas": cas_redaction(etat), "max_corrections": 3, "pas_a_pas": True}, config)
    p = res["__interrupt__"][0].value
    assert p["etape"] == "finale" and p["portee"] == "redaction"   # pas à pas ignoré : aucune pause « sa »
    assert not any(p["modifications"][k] for k in ("ajoutes", "modifies", "supprimes"))
    assert llm.appels == [] and not (tmp_path / "rev").exists()   # rien écrit sans accord, aucun agent
    assert modele_de(p["etat"]) == modele_de(etat) and p["etat"]["decisions"] == []
    # refus commenté : reste dans la portée, aucun agent du modèle, la demande s'affine
    res = g.invoke(Command(resume={"verdict": "refus", "commentaire": "Plus court"}), config)
    p = res["__interrupt__"][0].value
    assert p["etape"] == "finale" and llm.appels == [] and res["statut"] == "en_cours"
    res = g.invoke(Command(resume={"verdict": "accord"}), config)
    assert res["statut"] == "exporte"
    approuve_json = json.loads((tmp_path / "rev" / "etat_approuve.json").read_text(encoding="utf-8"))
    assert modele_de(approuve_json) == modele_de(etat)   # SA, exigences, liens, contraintes, besoin, titre identiques
    assert not any(f.get("uuid_capella") for f in approuve_json["fonctions"])   # nouvelle copie : uuid retirés
    assert [d["verdict"] for d in approuve_json["decisions"]] == ["refus", "accord"]
    assert {a["agent"] for a in llm.appels} == {"DOCUMENTAIRE"}
    doc = llm.appels[0]["messages"][1].content
    assert "Réécris le deuxième paragraphe" in doc and "Plus court" in doc   # demande puis refus commenté
    assert "<<<SPECIFICATION_PRECEDENTE" in doc and "Deuxième paragraphe à réécrire." in doc
    texte = (tmp_path / "rev" / "specification.md").read_text(encoding="utf-8")
    assert "Intro révisée." in texte and "REQ-006" in texte   # sections exactes régénérées par le code


def test_redaction_transmet_tous_les_refus_avant_le_premier_appel(tmp_path):
    llm = llm_tentateur()
    g = construire_graphe(llm, tmp_path / "rev")
    config = {"configurable": {"thread_id": "refus-redaction"}}
    g.invoke({"cas": cas_redaction(version_riche(tmp_path)), "max_corrections": 3}, config)
    for commentaire in ("Raccourcir aussi le contexte opérationnel.", "Clarifier la description des capacités."):
        g.invoke(Command(resume={"verdict": "refus", "commentaire": commentaire}), config)
    assert not llm.appels
    g.invoke(Command(resume={"verdict": "accord"}), config)
    message = llm.appels[0]["messages"][1].content
    assert "Réécris le deuxième paragraphe" in message
    assert "Raccourcir aussi le contexte opérationnel." in message
    assert "Clarifier la description des capacités." in message


def test_redaction_borne_des_refus(tmp_path):
    etat = version_riche(tmp_path)
    llm = llm_tentateur()
    g = construire_graphe(llm, tmp_path / "rev")
    config = {"configurable": {"thread_id": "red2"}}
    res = g.invoke({"cas": cas_redaction(etat), "max_corrections": 1}, config)
    for _ in range(2):
        res = g.invoke(Command(resume={"verdict": "refus", "commentaire": "Autre ton"}), config)
    assert res["statut"] == "refuse" and llm.appels == [] and not (tmp_path / "rev").exists()


def test_redaction_defaut_de_structure_arrete_la_revision(tmp_path):
    etat = version_riche(tmp_path)
    etat["liens"].append({"exigence": "REQ-001", "fonction": "FCT-999"})   # référence inconnue : non écrivable
    llm = llm_tentateur()
    g = construire_graphe(llm, tmp_path / "rev")
    res = g.invoke({"cas": cas_redaction(etat), "max_corrections": 3}, {"configurable": {"thread_id": "red3"}})
    assert res["statut"] == "echec" and "__interrupt__" not in res and llm.appels == []


def test_etat_non_approuve_ne_contourne_pas_l_accord(tmp_path):
    etat = version_riche(tmp_path)
    etat["decisions"] = []
    for portee in ("modele", "redaction"):
        cas = CAS | {"revision": {"depuis": "abc", "demande": "x" * 12, "etat": etat, "portee": portee,
                                  "specification_precedente": SPEC}}
        res = construire_graphe(llm_tentateur(), tmp_path / portee).invoke(
            {"cas": cas, "max_corrections": 3}, {"configurable": {"thread_id": portee}})
        assert res["statut"] == "echec" and "non approuvée" in res["journal"][-1]
    cas = CAS | {"revision": {"depuis": "abc", "demande": "x" * 12, "etat": approuve(tmp_path), "portee": "autre"}}
    res = construire_graphe(llm_tentateur(), tmp_path / "p").invoke(
        {"cas": cas, "max_corrections": 3}, {"configurable": {"thread_id": "p"}})
    assert res["statut"] == "echec" and "portée" in res["journal"][-1]


# 4. spécification précédente et erreurs de source
def origine(tmp_path, spec: str | None = SPEC, etat: dict | None = None) -> tuple[dict, pathlib.Path]:
    etat = etat or approuve(tmp_path)   # produit (comme le faux export) dans tmp_path/origine : autre dossier
    dossier = tmp_path / "source"
    dossier.mkdir()
    (dossier / "etat_approuve.json").write_text(json.dumps(etat), encoding="utf-8")
    if spec is not None:
        (dossier / "specification.md").write_text(spec, encoding="utf-8")
    cas = tmp_path / "cas.json"
    cas.write_text(json.dumps(CAS), encoding="utf-8")
    return {"cas": str(cas), "llm": "faux"}, dossier


def test_cas_de_revision_joint_la_specification_precedente(tmp_path):
    meta, dossier = origine(tmp_path)
    cas = cas_de_revision(meta, dossier, "abc", DEMANDE)
    assert cas["revision"]["portee"] == "modele" and cas["revision"]["specification_precedente"] == SPEC
    assert "journal" not in cas["revision"]["etat"] and "revision" not in CAS
    redaction = cas_de_revision(meta, dossier, "abc", DEMANDE, portee="redaction")
    assert redaction["revision"]["portee"] == "redaction"
    assert (dossier / "specification.md").read_text(encoding="utf-8") == SPEC   # source intacte


def test_specification_absente_ou_trop_longue(tmp_path):
    meta, dossier = origine(tmp_path, spec=None)
    cas = cas_de_revision(meta, dossier, "abc", DEMANDE)   # la révision du modèle reste possible
    assert "specification_precedente" not in cas["revision"] and "absente" in cas["revision"]["specification_note"]
    with pytest.raises(ValueError, match=r"rédaction impossible.*absente"):
        cas_de_revision(meta, dossier, "abc", DEMANDE, portee="redaction")
    (dossier / "specification.md").write_text("x" * (revision.LIMITE_SPECIFICATION + 1), encoding="utf-8")
    with pytest.raises(ValueError, match="trop longue"):
        cas_de_revision(meta, dossier, "abc", DEMANDE, portee="redaction")
    cas = cas_de_revision(meta, dossier, "abc", DEMANDE)   # jamais tronquée : absente, avec la raison
    assert "specification_precedente" not in cas["revision"] and "trop longue" in cas["revision"]["specification_note"]


def test_specification_hors_du_dossier_non_lue(tmp_path):
    meta, dossier = origine(tmp_path, spec=None)
    secret = tmp_path / "ailleurs.md"
    secret.write_text("contenu hors du dossier de l'analyse", encoding="utf-8")
    (dossier / "specification.md").symlink_to(secret)
    with pytest.raises(ValueError, match="hors du dossier"):
        cas_de_revision(meta, dossier, "abc", DEMANDE, portee="redaction")


def test_erreurs_de_source_lisibles(tmp_path):
    meta, dossier = origine(tmp_path)
    cas_de_revision(meta, dossier, "abc", DEMANDE)
    with pytest.raises(ValueError, match="portée inconnue"):
        cas_de_revision(meta, dossier, "abc", DEMANDE, portee="tout")
    chemin = dossier / "etat_approuve.json"
    chemin.write_text('{"scenario": "S2", "fonctions": [', encoding="utf-8")   # JSON tronqué
    with pytest.raises(ValueError, match="version approuvée illisible"):
        cas_de_revision(meta, dossier, "abc", DEMANDE)
    chemin.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="objet JSON attendu"):
        cas_de_revision(meta, dossier, "abc", DEMANDE)
    chemin.write_text(json.dumps({"scenario": "S9", "decisions": [{"iteration": 1, "verdict": "accord"}]}),
                      encoding="utf-8")
    with pytest.raises(ValueError, match="version approuvée invalide"):
        cas_de_revision(meta, dossier, "abc", DEMANDE)
    non_approuve = approuve(tmp_path) | {"decisions": []}
    chemin.write_text(json.dumps(non_approuve), encoding="utf-8")
    with pytest.raises(ValueError, match="n'a pas été approuvée"):
        cas_de_revision(meta, dossier, "abc", DEMANDE)
    chemin.write_text(json.dumps(approuve(tmp_path)), encoding="utf-8")
    pathlib.Path(meta["cas"]).unlink()
    with pytest.raises(ValueError, match="cas d'origine introuvable"):
        cas_de_revision(meta, dossier, "abc", DEMANDE)
    pathlib.Path(meta["cas"]).write_text("{pas du json", encoding="utf-8")
    with pytest.raises(ValueError, match="cas d'origine illisible"):
        cas_de_revision(meta, dossier, "abc", DEMANDE)
    with pytest.raises(ValueError, match="cas d'origine non enregistré"):
        cas_de_revision({}, dossier, "abc", DEMANDE)


def test_session_reviser_redaction_ignore_le_pas_a_pas(tmp_path):
    source = session.lancer("drone_s2_provisoire", "faux", sortie=tmp_path)
    session.decider(source, "accord", sortie=tmp_path)
    assert (tmp_path / source / "specification.md").is_file()
    avant = (tmp_path / source / "specification.md").read_text(encoding="utf-8")
    rev = session.reviser(source, "Réécris le deuxième paragraphe", sortie=tmp_path, pas_a_pas=True,
                          portee="redaction")
    vue = session.lire(rev, tmp_path)
    assert vue["en_pause"] and vue["pause"]["etape"] == "finale" and vue["pause"]["portee"] == "redaction"
    assert not any(vue["pause"]["modifications"][k] for k in ("ajoutes", "modifies", "supprimes"))
    assert session._meta(tmp_path, rev)["pas_a_pas"] is False
    assert not any("agent SA" in ligne or "agent Exigences" in ligne for ligne in vue["journal"])
    cas = json.loads(pathlib.Path(session._meta(tmp_path, rev)["cas"]).read_text(encoding="utf-8"))
    assert cas["revision"]["portee"] == "redaction" and cas["revision"]["specification_precedente"] == avant
    session.decider(rev, "accord", sortie=tmp_path)
    assert session.lire(rev, tmp_path)["statut"] == "exporte"
    assert (tmp_path / source / "specification.md").read_text(encoding="utf-8") == avant   # origine intacte
    # sans spécification précédente, la rédaction seule échoue lisiblement ; la révision du modèle reste possible
    (tmp_path / source / "specification.md").unlink()
    with pytest.raises(ValueError, match="rédaction impossible"):
        session.reviser(source, "Réécris l'introduction", sortie=tmp_path, portee="redaction")
    assert session.cas_revision(source, "Ajouter une fonction", tmp_path)[0]["revision"]["portee"] == "modele"


# 5. écarts : détail champ par champ
def test_ecarts_details_champ_par_champ():
    base = {"scenario": "S2",
            "fonctions": [{"id": "FCT-001", "nom": "A", "allouee_a": "Systeme", "uuid_capella": "u1"},
                          {"id": "FCT-002", "nom": "B"}, {"id": "FCT-003", "nom": "C"}],
            "exigences": [{"id": "REQ-001", "nom": "r", "texte": "ancien texte"},
                          {"id": "REQ-002", "nom": "s", "texte": "t"}],
            "liens": [{"exigence": "REQ-001", "fonction": "FCT-001"}, {"exigence": "REQ-002", "fonction": "FCT-002"}]}
    apres = copy.deepcopy(base)
    apres["fonctions"][0] |= {"allouee_a": "Opérateur", "uuid_capella": "u2", "source": "import"}
    apres["fonctions"][1] |= {"uuid_capella": "autre", "source": "import"}   # uuid/source seuls : pas un écart
    apres["exigences"][0]["texte"] = "nouveau texte"
    apres["liens"] = [{"exigence": "REQ-001", "fonction": "FCT-003"}, {"exigence": "REQ-001", "fonction": "FCT-001"},
                      {"exigence": "REQ-002", "fonction": "FCT-002"}]
    e = ecarts(base, apres)
    modifies = {x["id"]: x for x in e["modifies"]}
    assert set(modifies) == {"FCT-001", "REQ-001"}   # FCT-002 : uuid et source ignorés
    assert {k: modifies["FCT-001"][k] for k in ("id", "nom", "type")} == {"id": "FCT-001", "nom": "A",
                                                                         "type": "fonction"}
    assert modifies["FCT-001"]["details"] == [{"champ": "allouee_a", "avant": "Systeme", "apres": "Opérateur"}]
    assert {d["champ"]: d for d in modifies["REQ-001"]["details"]} == {
        "texte": {"champ": "texte", "avant": "ancien texte", "apres": "nouveau texte"},
        "fonctions_sources": {"champ": "fonctions_sources", "avant": ["FCT-001"], "apres": ["FCT-001", "FCT-003"]}}
    assert resume(e) == "aucun ajout, 2 modifications, aucune suppression"
    assert ecarts(base, base)["modifies"] == []
    # lien retiré seul : l'exigence est modifiée, la liste des fonctions sources montre l'avant et l'après
    seul = copy.deepcopy(base)
    seul["liens"] = seul["liens"][:1]
    d = ecarts(base, seul)["modifies"][0]
    assert d["id"] == "REQ-002" and d["details"] == [{"champ": "fonctions_sources", "avant": ["FCT-002"], "apres": []}]


def test_details_visibles_en_ligne_de_commande():
    pause = {"demande_revision": "d", "portee": "redaction", "modifications": {
        "ajoutes": [], "supprimes": [], "modifies": [{"id": "REQ-001", "nom": "r", "type": "exigence", "details": [
            {"champ": "texte", "avant": "a", "apres": "b"},
            {"champ": "fonctions_sources", "avant": ["FCT-001"], "apres": ["FCT-001", "FCT-003"]}]}]}}
    lignes = "\n".join(afficher_modifications(pause))
    assert "texte : « a » -> « b »" in lignes and "fonctions_sources : « FCT-001 » -> « FCT-001, FCT-003 »" in lignes
    assert "rédaction de la spécification seulement" in lignes


# Finitions : decisions corrompues, anomalies déjà acceptées comparées par signature complète en révision
@pytest.mark.parametrize("decisions", [
    ["x"], "accord", [{"verdict": "accord"}], [{"iteration": 1, "verdict": "accord"}, "x"],
    [{"iteration": 1, "verdict": "oui"}], {"verdict": "accord"}, 3])
def test_decisions_corrompues_donnent_une_erreur_lisible(tmp_path, decisions):
    etat = approuve(tmp_path) | {"decisions": decisions}
    meta, dossier = origine(tmp_path, etat=etat)
    with pytest.raises(ValueError, match="version approuvée invalide"):
        cas_de_revision(meta, dossier, "abc", DEMANDE)
    cas = CAS | {"revision": {"depuis": "abc", "demande": DEMANDE, "etat": etat}}   # cas bricolé, sans cas_de_revision
    res = construire_graphe(llm_tentateur(), tmp_path / "rev").invoke(
        {"cas": cas, "max_corrections": 3}, {"configurable": {"thread_id": "dc"}})
    assert res["statut"] == "echec" and "illisible" in res["journal"][-1] and "Traceback" not in res["journal"][-1]


@pytest.mark.parametrize("revision", ["texte", ["x"], {"demande": "x" * 12, "etat": "pas un objet"},
                                      {"demande": "x" * 12, "etat": ["x"]}])
def test_revision_mal_formee_echoue_sans_exception(tmp_path, revision):
    res = construire_graphe(llm_tentateur(), tmp_path / "rev").invoke(
        {"cas": CAS | {"revision": revision}, "max_corrections": 3}, {"configurable": {"thread_id": "mf"}})
    assert res["statut"] == "echec" and "mal formée" in res["journal"][-1]


def boucle_sur(etat: dict, fonction: str) -> dict:
    """Copie de l'état dont l'échange EXC-002 relie une fonction à elle-même (BOUCLE, règle Capella DCOM_23)."""
    etat = copy.deepcopy(etat)
    exc = next(x for x in etat["echanges"] if x["id"] == "EXC-002")
    exc["source_fct"] = exc["cible_fct"] = fonction
    return etat


def controle_de(etat: dict, courant: dict, importe: dict | None = None, revision: bool = True) -> dict:
    from orchestration import noeuds
    champs = ("capacites", "fonctions", "echanges", "chaines")
    entree = {"cas": CAS, "etat": etat, "corrections": 0, "max_corrections": 3, "importe": importe,
              "sortie_sa": json.dumps({k: courant[k] for k in champs}),
              "sortie_exigences": json.dumps({k: courant[k] for k in ("exigences", "liens", "contraintes")})}
    if revision:
        entree["version_precedente"] = etat
    return noeuds.controle(entree)


def boucles(maj: dict) -> list[dict]:
    return [a for a in maj["anomalies"] if a["code"] == "BOUCLE"]


def test_revision_nouvelle_boucle_meme_echange_autre_fonction_non_masquee(tmp_path):
    base = approuve(tmp_path)
    acceptee = boucle_sur(base, "FCT-001")   # défaut déjà présent dans la version approuvée et accepté
    autre = controle_de(acceptee, boucle_sur(base, "FCT-002"))
    (b,) = boucles(autre)
    assert b["element"] == "EXC-002" and b["preexistante"] is False   # même code et même élément, autre fonction
    assert "BOUCLE" in autre["retour"] and autre["corrections"] == 1   # les agents sont relancés
    # anomalie vraiment identique : reconnue, montrée sans boucle de correction
    identique = controle_de(acceptee, copy.deepcopy(acceptee))
    (b,) = boucles(identique)
    assert b["preexistante"] is True and "BOUCLE" not in identique["retour"] and "corrections" not in identique


def test_revision_s3_meme_signature_complete(tmp_path):
    base = approuve(tmp_path)
    for f in base["fonctions"]:
        f["uuid_capella"] = "u-" + f["id"]
    importe = boucle_sur(base, "FCT-001")   # le modèle importé portait déjà la boucle
    autre = controle_de(importe, boucle_sur(base, "FCT-002"), importe=importe)
    assert boucles(autre)[0]["preexistante"] is False and "BOUCLE" in autre["retour"]
    meme = controle_de(importe, copy.deepcopy(importe), importe=importe)
    assert boucles(meme)[0]["preexistante"] is True and "BOUCLE" not in meme["retour"]


def test_hors_revision_s3_garde_la_comparaison_code_element(tmp_path):
    base = approuve(tmp_path)
    for f in base["fonctions"]:
        f["uuid_capella"] = "u-" + f["id"]
    importe = boucle_sur(base, "FCT-001")
    maj = controle_de(importe, boucle_sur(base, "FCT-002"), importe=importe, revision=False)
    assert boucles(maj)[0]["preexistante"] is True and "BOUCLE" not in maj["retour"]   # comportement S3 historique


def test_revision_structure_reste_bloquante_meme_deja_presente(tmp_path):
    base = approuve(tmp_path)
    base["liens"].append({"exigence": "REQ-001", "fonction": "FCT-999"})   # REF_INCONNUE déjà dans la version d'origine
    maj = controle_de(base, copy.deepcopy(base))
    inconnue = [a for a in maj["anomalies"] if a["code"] == "REF_INCONNUE"]
    assert inconnue and all(a["niveau"] == "structure" for a in inconnue)
    assert "REF_INCONNUE" in maj["retour"] and maj["corrections"] == 1   # toujours corrigée


# Correctif 1 : la dernière proposition fait foi dans les prompts des DEUX agents, même après refus
def prompts_complets(llm, agent: str) -> list[str]:
    return [a["messages"][1].content for a in llm.appels if a["agent"] == agent]


def test_refus_dans_la_revision_garde_la_derniere_proposition_et_la_demande_initiale(tmp_path):
    etat = version_riche(tmp_path)
    ancien = next(e["texte"] for e in etat["exigences"] if e["id"] == "REQ-002")
    nouveau = "Le système doit suivre une trajectoire planifiée avec 1 m de marge."
    supprimee = "Le système doit rester sous 60 dB."
    ex = json.loads(reponse_exigences(etat, retirer=("REQ-006",)))   # supprime REQ-006 ...
    next(e for e in ex["exigences"] if e["id"] == "REQ-002")["texte"] = nouveau   # ... et modifie REQ-002
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_revisee())], "EXIGENCES": [json.dumps(ex)]})
    cas = CAS | {"revision": {"depuis": "abc", "demande": "Supprimer REQ-006 et préciser REQ-002", "etat": etat}}
    g = construire_graphe(llm, tmp_path / "rev")
    config = {"configurable": {"thread_id": "refus"}}
    p = g.invoke({"cas": cas, "max_corrections": 3}, config)["__interrupt__"][0].value
    assert [x["id"] for x in p["modifications"]["supprimes"]] == ["REQ-006"]
    premier_sa, premier_ex = prompts_complets(llm, "SA")[0], prompts_complets(llm, "EXIGENCES")[0]
    for prompt in (premier_sa, premier_ex):   # premier tour : la version approuvée
        assert supprimee in prompt and ancien in prompt
    g.invoke(Command(resume={"verdict": "refus", "commentaire": "Renommer FCT-001 en Piloter"}), config)
    for agent in ("SA", "EXIGENCES"):
        prompt = prompts_complets(llm, agent)[-1]   # TOUT le prompt, pas seulement après « Proposition précédente »
        assert len(prompts_complets(llm, agent)) >= 2
        assert supprimee not in prompt and ancien not in prompt          # ni supprimée ni ancien texte, nulle part
        assert "- REQ-006 :" not in prompt and '"id": "REQ-006"' not in prompt   # (la demande, elle, le nomme)
        assert f"- REQ-002 : {nouveau}" in prompt                          # texte modifié par la dernière proposition
        assert "Supprimer REQ-006 et préciser REQ-002" in prompt           # demande initiale conservée
        assert "Renommer FCT-001 en Piloter" in prompt                     # et la dernière correction
        assert "ne rétablis pas" in prompt or agent == "SA"


def test_prompts_de_revision_hors_revision_identiques():
    sa = '{"fonctions": [], "capacites": [], "chaines": []}'
    cas = {"scenario": "S2", "besoin": "b", "exigences_fournies": ["Le système doit x.", "Le système doit y."]}
    attendu = ("Exigences système fournies :\n- REQ-001 : Le système doit x.\n- REQ-002 : Le système doit y.\n")
    assert attendu in prompts.utilisateur_sa(cas) and attendu in prompts.utilisateur_exigences(cas, sa)
    for texte in (prompts.utilisateur_sa(cas, "r", {"fonctions": []}), prompts.utilisateur_exigences(cas, sa)):
        assert "Demande de révision initiale" not in texte and "dernière proposition" not in texte
        assert "RÉVISION" not in texte
    # `exigences` n'a aucun effet sans révision
    assert prompts.utilisateur_sa(cas, "r", None, None, [{"id": "REQ-009", "texte": "z"}]) == prompts.utilisateur_sa(
        cas, "r")


# Correctif 2 : rédaction seule, jamais de livrable sans prose
def revision_redaction(tmp_path, llm, nom="red-i"):
    etat = version_riche(tmp_path)
    g = construire_graphe(llm, tmp_path / nom)
    config = {"configurable": {"thread_id": nom}}
    g.invoke({"cas": cas_redaction(etat), "max_corrections": 3}, config)
    return g, config, etat


class LLMEnPanne(FauxLLM):
    """Panne réelle du fournisseur pour le rédacteur : llm.invoke lève, le nœud agent_documentaire s'exécute bien."""
    panne: bool = True

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.panne and agent_de(messages) == "DOCUMENTAIRE":
            self.appels.append({"agent": "DOCUMENTAIRE", "messages": messages})
            raise ConnectionError("503 fournisseur indisponible")
        return super()._generate(messages, stop, run_manager, **kwargs)


def test_redaction_erreur_llm_reste_interrompue_puis_reprise(tmp_path):
    complet = doc_complet(approuve_cache(), "Nouvelle introduction détaillée.")
    llm = LLMEnPanne(reponses={"DOCUMENTAIRE": [complet]})
    etat = version_riche(tmp_path)
    from interface import session as _s   # état d'un run interrompu lu comme le fait l'atelier
    g = construire_graphe(llm, tmp_path / "rev", checkpointer=_s._points(tmp_path))
    config = {"configurable": {"thread_id": "panne"}}
    g.invoke({"cas": cas_redaction(etat), "max_corrections": 3}, config)
    with pytest.raises(RedactionIndisponible, match="n'a pas répondu"):
        g.invoke(Command(resume={"verdict": "accord"}), config)
    assert [a["agent"] for a in llm.appels] == ["DOCUMENTAIRE"]            # l'erreur vient bien de llm.invoke
    instantane = g.get_state(config)
    assert instantane.next == ("agent_documentaire",)                      # interrompu : « Reprendre » possible
    assert not (tmp_path / "rev" / "specification.docx").exists()          # rien d'écrit par le rédacteur
    assert "Nouvelle introduction" not in (tmp_path / "rev" / "specification.md").read_text(encoding="utf-8")
    # le fournisseur revient : reprise du seul agent documentaire, sans nouvel accord ni appel des agents du modèle
    llm.panne = False
    res = g.invoke(None, config)
    assert res["statut"] == "exporte" and not g.get_state(config).next
    assert [a["agent"] for a in llm.appels] == ["DOCUMENTAIRE", "DOCUMENTAIRE"]
    texte = (tmp_path / "rev" / "specification.md").read_text(encoding="utf-8")
    assert "Nouvelle introduction détaillée." in texte and "Description de" in texte
    assert (tmp_path / "rev" / "specification.docx").is_file()


@pytest.mark.parametrize("reponse", ["{}", '{"introduction": "", "contexte": "", "capacites": []}', "pas du json",
                                     '{"introduction": "Seulement l\'intro."}'])
def test_redaction_vide_ou_incomplete_n_exporte_pas(tmp_path, reponse):
    llm = FauxLLM(reponses={"DOCUMENTAIRE": [reponse]})
    g, config, _ = revision_redaction(tmp_path, llm, "red-vide")
    with pytest.raises(RedactionIndisponible):
        g.invoke(Command(resume={"verdict": "accord"}), config)
    assert g.get_state(config).next == ("agent_documentaire",)
    assert "Seulement l'intro." not in (tmp_path / "red-vide" / "specification.md").read_text(encoding="utf-8")


def test_redaction_ne_perd_pas_silencieusement_un_paragraphe_non_vise(tmp_path):
    """Le rédacteur ne rend que ce que la demande vise : les capacités omises font échouer la rédaction seule."""
    partiel = json.dumps({"introduction": "Intro.", "contexte": "Contexte.",
                          "capacites": [{"id": "CAP-001", "description": "Seule la première."}]})
    g, config, _ = revision_redaction(tmp_path, FauxLLM(reponses={"DOCUMENTAIRE": [partiel]}), "red-part")
    with pytest.raises(RedactionIndisponible, match="CAP-002"):
        g.invoke(Command(resume={"verdict": "accord"}), config)
    assert g.get_state(config).next == ("agent_documentaire",)


def test_hors_redaction_seule_la_panne_du_redacteur_garde_le_repli(tmp_path):
    """Analyse ordinaire et révision du modèle : l'export réussit, spécification sans prose (comportement inchangé)."""
    reponses = {"SA": [json.dumps(SA)], "EXIGENCES": [json.dumps(EXIG)]}
    revisee = CAS | {"revision": {"depuis": "abc", "demande": "Renommer FCT-007", "etat": approuve(tmp_path),
                                  "specification_precedente": SPEC}}
    for nom, cas in (("ordinaire", CAS), ("revision-modele", revisee)):
        g = construire_graphe(LLMEnPanne(reponses=reponses), tmp_path / nom)
        config = {"configurable": {"thread_id": nom}}
        g.invoke({"cas": cas, "max_corrections": 3}, config)
        res = g.invoke(Command(resume={"verdict": "accord"}), config)
        assert res["statut"] == "exporte" and not g.get_state(config).next
        assert any("agent documentaire indisponible" in j for j in res["journal"])
        assert (tmp_path / nom / "specification.md").is_file()
