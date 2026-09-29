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
