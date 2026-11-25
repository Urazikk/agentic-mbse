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
    assert res["fichiers"][-1] == str(tmp_path / "specification.docx")


def test_specification_word_meme_contenu(tmp_path):
    """Word : titres, tableaux à en-tête répété, gras des identifiants, prose et exigences identiques au Markdown."""
    from docx import Document
    srd = etat_drone()
    redaction = {"introduction": "Introduction rédigée.", "contexte": "", "capacites": {"CAP-001": "Inspection."}}
    contenu = documentaire.blocs(srd, [], redaction, "faux")
    documentaire.word(contenu, tmp_path / "spec.docx", titre=contenu[0][2])
    doc = Document(str(tmp_path / "spec.docx"))
    titres = [p.text for p in doc.paragraphs if p.style.name.startswith(("Title", "Heading"))]
    assert titres[0] == contenu[0][2] and "5. Exigences système" in titres and "7. Matrice de traçabilité" in titres
    assert "Introduction rédigée." in [p.text for p in doc.paragraphs]
    exigences = next(t for t in doc.tables if t.rows[0].cells[0].text == "Exigence")
    assert [r.cells[1].text for r in exigences.rows[1:]] == [e.texte for e in srd.exigences]
    premiere = exigences.rows[1].cells[0].paragraphs[0].runs[0]
    assert premiere.text == "REQ-001" and premiere.bold
    assert exigences.rows[0]._tr.trPr.xml.count("tblHeader") == 1
    assert doc.core_properties.author == "Agentic MBSE"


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


def test_caracteres_interdits_en_xml_retires_du_word(tmp_path):
    """Un caractère de contrôle (saut de page d'un PDF déposé, sortie du LLM) faisait lever python-docx : pas de
    spécification Word. Il est retiré du Word seulement (titre, paragraphes, cellules, propriétés)."""
    from docx import Document
    srd = etat_drone()
    srd.exigences[0].texte = "Le système doit\x0c déterminer sa position\x00."
    redaction = {"introduction": "Intro\x0b rédigée.", "contexte": "", "capacites": {}}
    contenu = documentaire.blocs(srd, [], redaction, "faux")
    documentaire.word(contenu, tmp_path / "spec.docx", titre="Drone\x1f")
    doc = Document(str(tmp_path / "spec.docx"))
    exigences = next(t for t in doc.tables if t.rows[0].cells[0].text == "Exigence")
    assert exigences.rows[1].cells[1].text == "Le système doit déterminer sa position."
    assert "Intro rédigée." in [p.text for p in doc.paragraphs] and doc.core_properties.title == "Drone"


def test_echec_du_word_sans_perdre_l_export(tmp_path, monkeypatch):
    """Recette du 24/11 (« Valider et exporter » KO sur la spécification Word) : une erreur pendant l'écriture du
    Word arrêtait le run après l'export. Elle est journalisée, l'export et specification.md restent."""
    def word_en_panne(*a, **kw):
        raise ValueError("All strings must be XML compatible")
    monkeypatch.setattr(documentaire, "word", word_en_panne)
    res = exporter(depuis_fichier(REPONSES / "drone_s2.json"), tmp_path)
    assert res["statut"] == "exporte"
    assert any(l.startswith("SF5 : spécification Word non écrite (ValueError") for l in res["journal"])
    assert not (tmp_path / "specification.docx").exists() and (tmp_path / "specification.md").is_file()
    assert not any(f.endswith(".docx") for f in res["fichiers"])


def test_largeurs_colonnes_word():
    """Identifiants sur une ligne (« REQ-001 » coupé en deux le 07/10), le reste de la page pour le texte."""
    lignes = [["Exigence", "Texte", "Fonctions sources"],
              ["**REQ-001**", "Le système doit déterminer sa position avec une précision inférieure à 2 m.",
               "FCT-001 Déterminer la position"]]
    l = documentaire.largeurs_colonnes(lignes, 16000, 210, 500)
    assert l[0] == 8 * 210 + 500 and sum(l) <= 16000 and l[1] > l[2] > l[0]
