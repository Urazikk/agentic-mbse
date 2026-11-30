import json
import pathlib
import pytest
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, FauxLLM, depuis_fichier
from orchestration.graphe import agent_responsable, construire_graphe

CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))
SA_OK = json.dumps(DRONE["SA"][0])
EXIG_OK = json.dumps(DRONE["EXIGENCES"][1])
CONFIG = {"configurable": {"thread_id": "t"}}


def lancer(llm, tmp_path, cas=CAS, max_corrections=3, **kw):
    g = construire_graphe(llm, tmp_path / "sortie", **kw)
    return g, g.invoke({"cas": cas, "max_corrections": max_corrections}, CONFIG)


def reprendre(g, verdict, commentaire=""):
    return g.invoke(Command(resume={"verdict": verdict, "commentaire": commentaire}), CONFIG)


def prompts(llm, agent):
    return [a["messages"][1].content for a in llm.appels if a["agent"] == agent]


def prompts_sa(llm):
    return prompts(llm, "SA")


def test_s2_bout_en_bout(tmp_path):
    llm = depuis_fichier(REPONSES / "drone_s2.json")
    g, res = lancer(llm, tmp_path)
    assert "__interrupt__" in res
    res = reprendre(g, "accord")
    assert res["statut"] == "exporte"
    etat = json.loads((tmp_path / "sortie" / "etat_approuve.json").read_text(encoding="utf-8"))
    assert {l["exigence"] for l in etat["liens"]} == {r["id"] for r in etat["exigences"]}
    assert etat["decisions"][-1]["verdict"] == "accord"
    assert "REQ-005" in (tmp_path / "sortie" / "specification.md").read_text(encoding="utf-8")


def test_anomalie_exigence_relance_seulement_agent_exigences(tmp_path):
    llm = depuis_fichier(REPONSES / "drone_s2.json")   # 1re réponse Exigences : REQ-005 orpheline
    _, res = lancer(llm, tmp_path)
    exig = prompts(llm, "EXIGENCES")
    assert len(prompts_sa(llm)) == 1 and len(exig) == 2
    assert "EXIGENCE_ORPHELINE" in exig[1] and "Proposition précédente" in exig[1]
    assert res["__interrupt__"][0].value["anomalies"] == []


def test_anomalie_sa_relance_les_deux_agents(tmp_path):
    sa_vide = json.loads(SA_OK)
    sa_vide["capacites"][1]["fonctions"] = []           # CAP-002 vide
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_vide), SA_OK], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path)
    assert len(prompts_sa(llm)) == 2 and len(prompts(llm, "EXIGENCES")) == 2
    assert "CAPACITE_VIDE" in prompts_sa(llm)[1]
    assert res["__interrupt__"][0].value["anomalies"] == []


def test_s1_sur_un_seul_niveau_corrige_par_l_agent_sa(tmp_path):
    """Recette Windows du 24/11 : en S1, SA sur un seul niveau. La consigne S1 demande les sous-fonctions, et une SA
    plate renvoie l'agent SA à la correction avec le contrôle DECOMPOSITION_ABSENTE."""
    cas = {"scenario": "S1", "besoin": CAS["besoin"]}
    deux_niveaux = json.loads(SA_OK)
    deux_niveaux["fonctions"].append({"id": "FCT-010", "nom": "Lire le récepteur GNSS", "parent": "FCT-007"})
    deux_niveaux["fonctions"].append({"id": "FCT-011", "nom": "Filtrer la position", "parent": "FCT-007"})
    llm = FauxLLM(reponses={"SA": [SA_OK, json.dumps(deux_niveaux)], "EXIGENCES": [EXIG_OK]})
    lancer(llm, tmp_path, cas=cas, max_corrections=1)
    sa = prompts_sa(llm)
    assert "décompose chaque fonction principale" in sa[0]   # consigne S1
    assert len(sa) == 2 and "DECOMPOSITION_ABSENTE" in sa[1]


def test_correction_sa_sans_echanges_de_chaine(tmp_path):
    """Les échanges d'une chaîne sont déduits par le code : la proposition renvoyée à l'agent SA ne les montre pas
    (06/10 : ils alourdissaient ses corrections, SA de 150 à 200 fonctions sur AIDA S2)."""
    sa_vide = json.loads(SA_OK)
    sa_vide["capacites"][1]["fonctions"] = []
    llm = FauxLLM(reponses={"SA": [json.dumps(sa_vide), SA_OK], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path)
    precedent = json.loads(prompts_sa(llm)[1].split("Proposition précédente :\n")[1].split("\n")[0])
    assert precedent["chaines"] and all("echanges" not in ch for ch in precedent["chaines"])
    assert all(ch["echanges"] for ch in res["__interrupt__"][0].value["etat"]["chaines"])   # l'état les garde


@pytest.mark.parametrize("element, agent", [
    ("REQ-001", "agent_exigences"), ("CTR-001", "agent_exigences"), ("sortie_exigences", "agent_exigences"),
    ("liens.0.fonction", "agent_exigences"), ("FCT-003", "agent_sa"),
    ("sortie_sa", "agent_sa"), ("fonctions.2.id", "agent_sa"),
])
def test_agent_responsable(element, agent):
    assert agent_responsable({"element": element}) == agent


def test_aucune_ecriture_sans_accord(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    g, res = lancer(llm, tmp_path, max_corrections=0)
    assert "__interrupt__" in res and not (tmp_path / "sortie").exists()
    res = reprendre(g, "refus", "pas convaincu")
    assert res["statut"] == "refuse" and not (tmp_path / "sortie").exists()


def test_refus_puis_accord(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    g, _ = lancer(llm, tmp_path)
    reprendre(g, "refus", "ajouter une fonction de communication")
    res = reprendre(g, "accord")
    assert res["statut"] == "exporte"
    assert "ajouter une fonction de communication" in prompts_sa(llm)[1]
    etat = json.loads((tmp_path / "sortie" / "etat_approuve.json").read_text(encoding="utf-8"))
    assert [d["verdict"] for d in etat["decisions"]] == ["refus", "accord"]


def test_json_invalide_persistant_echoue(tmp_path):
    llm = FauxLLM(reponses={"SA": ["pas du json"], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path, max_corrections=2)
    assert res["statut"] == "echec" and "__interrupt__" not in res
    assert len(prompts_sa(llm)) == 3 and not (tmp_path / "sortie").exists()


def test_reference_inconnue_persistante_echoue_sans_export(tmp_path):
    """Cas réel ministral-8b (24/09) : échange vers une fonction inexistante jamais corrigé. Avant, l'humain
    pouvait l'approuver et l'export Capella plantait ; désormais la chaîne s'arrête en échec."""
    sa = json.loads(SA_OK)
    sa["echanges"][0]["cible_fct"] = "FCT-999"
    llm = FauxLLM(reponses={"SA": [json.dumps(sa)], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path, max_corrections=1)
    assert res["statut"] == "echec" and "__interrupt__" not in res
    assert not (tmp_path / "sortie").exists()


def test_tracabilite_restante_soumise_a_l_humain(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [json.dumps(DRONE["EXIGENCES"][0])]})
    _, res = lancer(llm, tmp_path, max_corrections=1)
    codes = {a["code"] for a in res["__interrupt__"][0].value["anomalies"]}
    assert codes == {"EXIGENCE_ORPHELINE"}


def test_verdict_invalide(tmp_path):
    g, _ = lancer(FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]}), tmp_path)
    with pytest.raises(ValueError):
        reprendre(g, "peut-être")


@pytest.mark.parametrize("cas, statut", [
    ({"scenario": "S1", "besoin": "  "}, "echec"),
    ({"scenario": "S2", "besoin": "x"}, "echec"),
    ({"scenario": "S9"}, "echec"),
])
def test_qualification(tmp_path, cas, statut):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path, cas=cas)
    assert res["statut"] == statut and llm.appels == []


def test_noeud_remplacable(tmp_path):
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [EXIG_OK]})
    remplace = {"agent_exigences": lambda e: {"sortie_exigences": EXIG_OK, "journal": ["autre agent"]}}
    _, res = lancer(llm, tmp_path, remplacements=remplace)
    assert "autre agent" in res["journal"]
    with pytest.raises(KeyError):
        construire_graphe(llm, tmp_path, remplacements={"inconnu": lambda e: {}})


def test_s1_consigne_seule(tmp_path):
    llm = depuis_fichier(REPONSES / "ife_s1.json")
    cas = json.loads(pathlib.Path("cas/definitions/ife_s1.json").read_text(encoding="utf-8"))
    g, res = lancer(llm, tmp_path, cas=cas)
    premier = llm.appels[0]["messages"][1].content
    assert "Scénario S1" in premier and "déduis du seul besoin" in premier
    assert res["__interrupt__"][0].value["anomalies"] is not None
    res = reprendre(g, "accord")
    assert res["statut"] == "exporte"


def test_consommation_par_appel(tmp_path):
    llm = depuis_fichier(REPONSES / "drone_s2.json")
    _, res = lancer(llm, tmp_path)
    conso = res["consommation"]
    assert [c["agent"] for c in conso] == ["SA", "EXIGENCES", "EXIGENCES"]
    assert all(c["estime"] and c["entree"] > 0 and c["sortie"] > 0 for c in conso)


def test_consommation_mesuree_si_fournie():
    from langchain_core.messages import AIMessage, HumanMessage
    from orchestration.noeuds import appeler

    class LLMMesure:
        def invoke(self, messages):
            return AIMessage(content='{"a": 1}', usage_metadata={"input_tokens": 120, "output_tokens": 30,
                                                                 "total_tokens": 150})
    texte, conso = appeler(LLMMesure(), [HumanMessage("x")], "SA")
    assert texte == '{"a": 1}' and conso == {"agent": "SA", "entree": 120, "sortie": 30, "estime": False}


def test_contraintes_dans_specification_et_catalogue():
    from orchestration.noeuds import specification_markdown
    from orchestration.prompts import catalogue_fonctions
    from sf3.etat import EtatSRD
    srd = EtatSRD.model_validate({
        "scenario": "S2", "capacites": [{"id": "CAP-001", "nom": "Voler", "fonctions": ["FCT-001"]}],
        "fonctions": [{"id": "FCT-001", "nom": "Décoller"}],
        "chaines": [{"id": "CHN-001", "nom": "Vol", "fonctions": ["FCT-001"], "capacite": "CAP-001"}],
        "contraintes": [{"id": "CTR-001", "nom": "Masse", "texte": "Masse < 2 kg.", "origine": "REQ-001",
                         "elements": ["Systeme", "CAP-001"]}]})
    spec = specification_markdown(srd)
    assert "## Contraintes" in spec and "CTR-001" in spec and "CAP-001 Voler" in spec
    assert "CHN-001 Vol (décrit CAP-001)" in spec
    assert "CHN-001 : Vol" in catalogue_fonctions(srd.model_dump_json())


def test_catalogue_fonction_sans_allocation_est_du_systeme():
    """allouee_a absent (valeur par défaut "Systeme") : la fonction est une source possible, pas une fonction
    d'acteur à ne pas relier."""
    from orchestration.prompts import catalogue_fonctions
    cat = catalogue_fonctions(json.dumps({"fonctions": [
        {"id": "FCT-001", "nom": "Voler"}, {"id": "FCT-002", "nom": "Piloter", "allouee_a": "Télépilote"},
        {"id": "FCT-003", "nom": "Filmer", "allouee_a": "System"}]}))
    systeme, acteurs = cat.split("Fonctions des acteurs")[:2]
    assert "FCT-001" in systeme and "FCT-003" in systeme and "FCT-002" not in systeme
    assert "FCT-002 : Piloter [Télépilote]" in acteurs and "FCT-001" not in acteurs


def test_sa_emballee_deballee_et_sa_vide_bloquee(tmp_path):
    """{"modele_sa": {...}} : déballé et journalisé. Sans aucune clé attendue : FORMAT sur sortie_sa, donc l'agent SA
    (et non le seul agent Exigences) est relancé. Une SA sans fonction du Système est bloquante (S1 vide)."""
    llm = FauxLLM(reponses={"SA": [json.dumps({"modele_sa": json.loads(SA_OK)})], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path)
    assert res["__interrupt__"][0].value["anomalies"] == []
    assert any("imbriqué déballé" in l for l in res["journal"])
    llm = FauxLLM(reponses={"SA": ['{"reponse": "ok", "modele": {}}', SA_OK], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path / "b")
    assert len(prompts_sa(llm)) == 2 and "clés attendues absentes" in prompts_sa(llm)[1]
    vide = FauxLLM(reponses={"SA": ['{"capacites": [], "fonctions": [], "echanges": [], "chaines": []}'],
                            "EXIGENCES": ['{"exigences": [], "liens": [], "contraintes": []}']})
    _, res = lancer(vide, tmp_path / "c", cas={"scenario": "S1", "besoin": "drone"}, max_corrections=1)
    assert res["statut"] == "echec" and "__interrupt__" not in res


def test_uuid_fourni_par_le_llm_ignore(tmp_path):
    """Seul le modèle importé (S3) donne un uuid Capella : un uuid recopié par le LLM ferait reprendre à l'export
    un autre élément du modèle au lieu de créer le nouveau."""
    sa = json.loads(SA_OK)
    sa["fonctions"][0]["uuid_capella"] = "uuid-recopie"
    sa["fonctions"][0]["source"] = "import"
    llm = FauxLLM(reponses={"SA": [json.dumps(sa)], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path)
    f = res["__interrupt__"][0].value["etat"]["fonctions"][0]
    assert f["uuid_capella"] is None and f["source"] == "agent"


def test_textes_des_exigences_fournies(tmp_path):
    """S2 : une reformulation légère est remplacée par le texte fourni ; un texte réécrit est signalé à l'agent."""
    exig = json.loads(EXIG_OK)
    fournies = CAS["exigences_fournies"]
    exig["exigences"][0]["texte"] = fournies[0].rstrip(".") + " !"
    exig["exigences"][1]["texte"] = "Le système doit préparer le café."
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [json.dumps(exig), EXIG_OK]})
    _, res = lancer(llm, tmp_path)
    assert any("rétabli(s) mot pour mot" in l for l in res["journal"])
    exigences_prompts = prompts(llm, "EXIGENCES")
    assert "EXIGENCE_FOURNIE_MODIFIEE" in exigences_prompts[1] and "REQ-002" in exigences_prompts[1]
    etat = res["__interrupt__"][0].value["etat"]
    assert [r["texte"] for r in etat["exigences"]][:2] == fournies[:2]


def test_refus_apres_budget_epuise_relance_les_agents(tmp_path):
    """SF3 a consommé toutes les corrections automatiques : le refus de l'ingénieur relance tout de même les
    agents, avec un nouveau cycle ; sa demande est rappelée pendant les corrections qui suivent."""
    orpheline = json.dumps(DRONE["EXIGENCES"][0])   # exigence sans lien : correction demandée à chaque tour
    llm = FauxLLM(reponses={"SA": [SA_OK], "EXIGENCES": [orpheline]})
    g, res = lancer(llm, tmp_path, max_corrections=1)
    assert "__interrupt__" in res
    avant = len(llm.appels)
    res = reprendre(g, "refus", "ajouter le retour au point de départ")
    assert "__interrupt__" in res and len(llm.appels) > avant
    assert "Rappel de la demande de l'ingénieur" in prompts(llm, "EXIGENCES")[-1]
    assert "ajouter le retour au point de départ" in prompts(llm, "EXIGENCES")[-1]
    res = reprendre(g, "refus", "encore")
    assert res["statut"] == "refuse"   # deux refus pour max_corrections=1 : borne atteinte


def test_defaut_de_structure_preexistant_corrige(tmp_path):
    """S3 : un défaut de traçabilité du modèle d'entrée est montré sans boucle, mais un défaut de structure (ici un
    échange vers une fonction absente) ne peut pas être écrit dans Capella : l'agent doit le corriger."""
    importe = json.loads(SA_OK) | {"scenario": "S3", "besoin": "drone"}
    importe["echanges"][0]["cible_fct"] = "FCT-999"
    entree = tmp_path / "entree.json"
    entree.write_text(json.dumps(importe), encoding="utf-8")
    llm = FauxLLM(reponses={"SA": [json.dumps(importe)], "EXIGENCES": [EXIG_OK]})
    _, res = lancer(llm, tmp_path, cas={"scenario": "S3", "besoin": "drone", "modele_entree": str(entree)},
                    max_corrections=1)
    assert res["statut"] == "echec" and "__interrupt__" not in res
    assert "REF_INCONNUE" in prompts_sa(llm)[1]


def test_anomalies_acceptees_gardees_dans_la_specification(tmp_path):
    """Valider malgré des anomalies SF3 les accepte : la spécification exportée en garde la trace (élément et nom),
    le journal le signale ; sans anomalie, la spécification le dit aussi."""
    from orchestration.noeuds import export, specification_markdown
    from sf3.etat import EtatSRD
    srd = EtatSRD.model_validate({
        "scenario": "S2", "fonctions": [{"id": "FCT-001", "nom": "Détecter"}, {"id": "FCT-002", "nom": "Suivre",
                                                                               "parent": "FCT-001"}],
        "echanges": [{"id": "EXC-001", "nom": "Piste", "source_fct": "FCT-001", "cible_fct": "FCT-002"}],
        "decisions": [{"iteration": 1, "verdict": "accord", "commentaire": "ok"}]})
    anomalie = {"niveau": "tracabilite", "code": "ECHANGE_FONCTION_MERE", "element": "EXC-001",
                "message": "FCT-001 est décomposée : relie l'échange à une sous-fonction", "preexistante": False}
    maj = export({"etat": srd.model_dump(mode="json"), "anomalies": [anomalie], "journal": []}, tmp_path)
    spec = (tmp_path / "specification.md").read_text(encoding="utf-8")
    assert "## Anomalies acceptées à la validation" in spec
    assert "- [ECHANGE_FONCTION_MERE] EXC-001 Piste : FCT-001 est décomposée" in spec
    assert any("1 anomalie acceptée à la validation, listée dans" in ligne for ligne in maj["journal"])
    assert "Aucune : la proposition validée ne portait aucune anomalie SF3." in specification_markdown(srd, [])
    assert "Anomalies acceptées" not in specification_markdown(srd)   # aperçu (run.py) : pas de section
