"""SF5 : agent documentaire (Spécification Système) : prose du LLM contrôlée, sections exactes écrites par le code."""
import json
import pathlib
from langgraph.types import Command
from orchestration.faux_llm import REPONSES, FauxLLM, depuis_fichier
from orchestration.graphe import construire_graphe
from sf3.etat import EtatSRD
from sf5 import documentaire

CAS = json.loads(pathlib.Path("cas/definitions/drone_s2_provisoire.json").read_text(encoding="utf-8"))
DRONE = json.loads((REPONSES / "drone_s2.json").read_text(encoding="utf-8"))
CONFIG = {"configurable": {"thread_id": "t"}}


def etat_drone() -> EtatSRD:
    return EtatSRD.model_validate({"scenario": "S2", "besoin": CAS["besoin"], **DRONE["SA"][0],
                                   **DRONE["EXIGENCES"][-1]})


def exporter(llm, tmp_path):
    g = construire_graphe(llm, tmp_path)
    g.invoke({"cas": CAS}, CONFIG)
    return g.invoke(Command(resume={"verdict": "accord", "commentaire": ""}), CONFIG)


def test_redaction_controlee():
    srd = etat_drone()
    brut = {"introduction": "Le drone réalise FCT-001 et FCT-404.", "contexte": "x" * 3000,
            "capacites": [{"id": "CAP-001", "description": "Inspection par la chaîne CHN-001."},
                          {"id": "CAP-999", "description": "Capacité inventée."}, "pas un objet"]}
    r, notes = documentaire.valider_redaction(brut, srd)
    assert r == {"introduction": "", "contexte": "", "capacites": {"CAP-001": "Inspection par la chaîne CHN-001."}}
    assert any("FCT-404" in n for n in notes) and any("trop long" in n for n in notes)
    assert documentaire.valider_redaction(None, srd)[0]["capacites"] == {}


def test_sections_exactes_ecrites_par_le_code():
    srd = etat_drone()
    spec = documentaire.specification(srd, [], {"introduction": "", "contexte": "", "capacites": {}})
    for e in srd.exigences:   # exigences mot pour mot, avec leurs fonctions sources
        assert f"| **{e.id}** | {e.texte} |" in spec
    assert "## 7. Matrice de traçabilité" in spec and "| FCT-001 Déterminer la position | REQ-001 |" in spec
    assert "| Opérateur | Afficher la vidéo, Planifier la mission |" in spec
    assert "Planifier la mission → Suivre la trajectoire planifiée" in spec
    assert "Rédigé par l'agent documentaire" not in spec   # sans prose : textes génériques
    assert "Aucune : la proposition validée ne portait aucune anomalie SF3." in spec


def test_specification_redigee_apres_l_export(tmp_path):
    llm = depuis_fichier(REPONSES / "drone_s2.json")
    res = exporter(llm, tmp_path)
    spec = (tmp_path / "specification.md").read_text(encoding="utf-8")
    assert "# Spécification Système : " in spec and "inspection de lignes électriques" in spec
    assert spec.count("Rédigé par l'agent documentaire (faux)") == 4   # introduction, contexte, 2 capacités
    assert [a["agent"] for a in llm.appels][-1] == "DOCUMENTAIRE"
    # l'agent ne reçoit que l'état approuvé, sans uuid
    assert "uuid_capella" not in llm.appels[-1]["messages"][1].content
    assert res["journal"][-1] == "SF5 : agent documentaire : spécification rédigée (4 paragraphe(s) sur 4)"
    assert res["consommation"][-1]["agent"] == "DOCUMENTAIRE"


def test_llm_indisponible_specification_quand_meme(tmp_path):
    class LLMEnPanne(FauxLLM):
        def _generate(self, messages, *a, **kw):
            if "agent documentaire" in messages[0].content:
                raise ConnectionError("API injoignable")
            return super()._generate(messages, *a, **kw)
    llm = LLMEnPanne(reponses={k: [json.dumps(r, ensure_ascii=False) for r in DRONE[k]] for k in ("SA", "EXIGENCES")})
    res = exporter(llm, tmp_path)
    assert res["statut"] == "exporte"
    assert "indisponible (ConnectionError)" in res["journal"][-1]
    spec = (tmp_path / "specification.md").read_text(encoding="utf-8")
    assert "## 5. Exigences système" in spec and "Rédigé par l'agent documentaire" not in spec
