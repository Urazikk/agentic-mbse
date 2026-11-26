"""Dépôt d'un document dans l'interface (interface.document) : PDF, Word et texte construits dans le test."""
import io
from types import SimpleNamespace
import docx
import pytest
from interface import document, session


def pdf(pages: list[list[str]]) -> bytes:
    """PDF texte minimal (Helvetica, WinAnsi : accents compris), une ligne imprimée par élément."""
    objets = ["<< /Type /Catalog /Pages 2 0 R >>", "",
              "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    enfants = []
    for lignes in pages:
        flux = "BT /F1 10 Tf 14 TL 40 800 Td " + " ".join(
            "(" + l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") Tj T*" for l in lignes) + " ET"
        objets.append(f"<< /Length {len(flux.encode('cp1252'))} >>\nstream\n{flux}\nendstream")
        objets.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {len(objets)} 0 R "
                      "/Resources << /Font << /F1 3 0 R >> >> >>")
        enfants.append(f"{len(objets)} 0 R")
    objets[1] = f"<< /Type /Pages /Kids [{' '.join(enfants)}] /Count {len(enfants)} >>"
    sortie, positions = io.BytesIO(), []
    sortie.write(b"%PDF-1.4\n")
    for n, objet in enumerate(objets, 1):
        positions.append(sortie.tell())
        sortie.write(f"{n} 0 obj\n{objet}\nendobj\n".encode("cp1252"))
    debut = sortie.tell()
    sortie.write(f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n".encode())
    sortie.write("".join(f"{p:010d} 00000 n \n" for p in positions).encode())
    sortie.write(f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\nstartxref\n{debut}\n%%EOF\n".encode())
    return sortie.getvalue()


def pdf_mot_a_mot(elements: list[tuple[float, float, str]]) -> bytes:
    """PDF construit comme ceux de Google Docs (Skia) : repère de la page retourné (« 1 0 0 -1 0 842 cm »), chaque mot
    et chaque espace dans son propre objet texte. (Le mot par ligne du vrai PDF vient aussi de sa police CID, non
    reproduite ici.) Police à chasse fixe déclarée (/Widths) pour que les positions soient exactes."""
    flux = ["1 0 0 -1 0 842 cm"]
    for x0, y, texte in elements:
        x = x0
        for mot in texte.split(" "):
            m = mot.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            flux.append(f"BT /F1 10 Tf 1 0 0 -1 {x:.1f} {842 - y} Tm ({m}) Tj ET")
            flux.append(f"BT /F1 10 Tf 1 0 0 -1 {x + len(mot) * 5:.1f} {842 - y} Tm ( ) Tj ET")
            x += (len(mot) + 1) * 5
    return _assembler(["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [5 0 R] /Count 1 >>",
                       "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding "
                       f"/FirstChar 32 /LastChar 255 /Widths [{' '.join(['500'] * 224)}] >>",
                       _flux("\n".join(flux)),
                       "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
                       "/Resources << /Font << /F1 3 0 R >> >> >>"])


def _flux(contenu: str) -> str:
    return f"<< /Length {len(contenu.encode('cp1252'))} >>\nstream\n{contenu}\nendstream"


def _assembler(objets: list[str]) -> bytes:
    sortie, positions = io.BytesIO(), []
    sortie.write(b"%PDF-1.4\n")
    for n, objet in enumerate(objets, 1):
        positions.append(sortie.tell())
        sortie.write(f"{n} 0 obj\n{objet}\nendobj\n".encode("cp1252"))
    debut = sortie.tell()
    sortie.write(f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n".encode())
    sortie.write("".join(f"{p:010d} 00000 n \n" for p in positions).encode())
    sortie.write(f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\nstartxref\n{debut}\n%%EOF\n".encode())
    return sortie.getvalue()


def test_pdf_google_docs_mot_a_mot_et_tableau_d_exigences():
    """Régression du 30/09 (expression de besoin exportée de Google Docs) : le mode par défaut de pypdf rendait un
    mot par ligne ; chaque mot devenait un paragraphe, « doit » seul une exigence, et les nombres seuls étaient
    retirés comme numéros de page. Le mode « layout » reconstruit les lignes, et une rangée de tableau dont les
    cellules tiennent sur deux lignes redevient une ligne « cellule : cellule : niveau »."""
    donnees = pdf_mot_a_mot([
        (40, 800, "2. Synthèse des exigences"),
        (40, 770, "Caractéristique"), (220, 770, "Besoin spécifié"), (420, 770, "Niveau"),
        (40, 740, "Temps de réaction"), (220, 740, "< 3,5 secondes (de la"), (420, 740, "Critique"),
        (220, 728, "détection au tir)"),
        (40, 700, "Altitude d'interception"), (220, 700, "20 m à 6 000 m"), (420, 700, "Impératif"),
        (40, 660, "Le système doit détecter, poursuivre et détruire :"),
        (60, 646, "\u2022 Missiles de croisière à basse altitude."),   # puce « • » (Google Docs : « ● »)
        (60, 632, "\u2022 Drones d'attaque de classe 2 et 3."),
        (40, 600, "Référence du projet : EBC-2026")])
    texte = document.extraire("ebc.pdf", donnees)
    assert texte.splitlines() == [
        "2. Synthèse des exigences", "Caractéristique : Besoin spécifié : Niveau",
        "Temps de réaction : < 3,5 secondes (de la détection au tir) : Critique",
        "Altitude d'interception : 20 m à 6 000 m : Impératif",
        "Le système doit détecter, poursuivre et détruire :",
        "- Missiles de croisière à basse altitude.", "- Drones d'attaque de classe 2 et 3.",
        "Référence du projet : EBC-2026"]
    cas = session.cas_depuis_document(texte)
    assert cas["exigences_fournies"] == [
        "Temps de réaction : < 3,5 secondes (de la détection au tir) : Critique",
        "Altitude d'interception : 20 m à 6 000 m : Impératif",
        "Le système doit détecter, poursuivre et détruire : Missiles de croisière à basse altitude.",
        "Le système doit détecter, poursuivre et détruire : Drones d'attaque de classe 2 et 3."]
    assert "Caractéristique : Besoin spécifié : Niveau" in cas["besoin"] and "EBC-2026" in cas["besoin"]


def test_phrase_avec_doit_isolee_de_son_paragraphe():
    cas = session.cas_depuis_document(
        "Le présent document définit le besoin (SHORAD / C-RAM). Face aux menaces, le système doit intercepter "
        "rapidement. L'objectif est de protéger les sites.\nEBC-SHORAD-2026\nEX-4 Autonomie de 30 min au moins")
    assert cas["exigences_fournies"] == ["Face aux menaces, le système doit intercepter rapidement.",
                                         "EX-4 Autonomie de 30 min au moins"]
    assert cas["besoin"] == ("Le présent document définit le besoin (SHORAD / C-RAM). L'objectif est de protéger "
                             "les sites. EBC-SHORAD-2026")   # identifiant seul (référence de projet) : besoin


def test_pdf_exigences_coupees_sur_deux_lignes_puis_cas_s2():
    donnees = pdf([["Cahier des charges : drone d'inspection de ponts",
                    "",
                    "1. Contexte",
                    "Le client exploite un réseau de ponts routiers et souhaite réduire le coût des inspections,",
                    "aujourd'hui faites par nacelle.",
                    "",
                    "EX-01 Le système doit voler au moins 30 minutes avec la charge utile de prise de vues",
                    "embarquée.",
                    "• Le système doit transmettre les images à l'opérateur en temps réel.",
                    "- Le système doit rester opérationnel sur toute la plage de températures ambiantes, de",
                    "-10 °C à 40 °C sans dégradation des performances de vol ni de la qualité des images.",
                    "1"],
                   ["Le système ne doit pas survoler la circulation routière pendant une inspection.",
                    "Page 2 / 2"]])
    texte = document.extraire("cdc.pdf", donnees)
    assert texte.splitlines() == [
        "Cahier des charges : drone d'inspection de ponts",
        "1. Contexte",
        "Le client exploite un réseau de ponts routiers et souhaite réduire le coût des inspections, aujourd'hui "
        "faites par nacelle.",
        "EX-01 Le système doit voler au moins 30 minutes avec la charge utile de prise de vues embarquée.",
        "- Le système doit transmettre les images à l'opérateur en temps réel.",
        "- Le système doit rester opérationnel sur toute la plage de températures ambiantes, de -10 °C à 40 °C "
        "sans dégradation des performances de vol ni de la qualité des images.",
        "Le système ne doit pas survoler la circulation routière pendant une inspection."]
    cas = session.cas_depuis_document(texte)
    assert cas["scenario"] == "S2" and len(cas["exigences_fournies"]) == 4
    assert cas["exigences_fournies"][0].startswith("EX-01 ")   # identifiant du client gardé
    assert cas["exigences_fournies"][1] == "Le système doit transmettre les images à l'opérateur en temps réel."
    assert cas["besoin"].startswith("Cahier des charges") and "1. Contexte" in cas["besoin"]   # titre : pas exigence


def test_mot_coupe_en_fin_de_ligne_recolle():
    texte = document.en_paragraphes("Le système doit enregistrer chaque inspection avec sa date et sa fonc-\n"
                                    "tion.\nLa suite reste un autre paragraphe du document inspecté.")
    assert texte.splitlines()[0].endswith("sa date et sa fonction.")


def test_word_listes_et_tableau():
    d = docx.Document()
    d.add_heading("Besoin", level=1)
    d.add_paragraph("Surveiller un parking de 200 places et guider les conducteurs\nvers une place libre.")
    d.add_paragraph("Le système doit détecter l'occupation de chaque place.", style="List Bullet")
    d.add_paragraph("Affichage à l'entrée du parking", style="List Number")
    tableau = d.add_table(rows=2, cols=3)
    for cellule, t in zip(tableau.rows[0].cells, ["ID", "Exigence", "Priorité"]):
        cellule.text = t
    for cellule, t in zip(tableau.rows[1].cells, ["PK-7", "Le système doit signaler une panne de capteur.", "Haute"]):
        cellule.text = t
    tampon = io.BytesIO()
    d.save(tampon)
    texte = document.extraire("besoin.docx", tampon.getvalue())
    assert texte.splitlines() == [
        "Besoin", "Surveiller un parking de 200 places et guider les conducteurs vers une place libre.",
        "- Le système doit détecter l'occupation de chaque place.", "- Affichage à l'entrée du parking",
        "ID : Exigence : Priorité", "PK-7 : Le système doit signaler une panne de capteur. : Haute"]
    cas = session.cas_depuis_document(texte)
    assert cas["exigences_fournies"] == ["Le système doit détecter l'occupation de chaque place.",
                                         "PK-7 : Le système doit signaler une panne de capteur. : Haute"]
    assert "Affichage à l'entrée du parking" in cas["besoin"]   # liste descriptive : pas une exigence


def test_document_sans_exigence_ou_d_une_phrase_donne_s1():
    assert session.cas_depuis_document("Un drone qui doit inspecter des ponts.") == {
        "scenario": "S1", "besoin": "Un drone qui doit inspecter des ponts."}
    assert session.cas_depuis_document("Contexte\nUn parking intelligent.")["scenario"] == "S1"


@pytest.mark.parametrize("nom, donnees, attendu", [
    ("scan.pdf", pdf([[]]), "pas de texte"),
    ("abime.pdf", b"%PDF-1.4 rien", "PDF illisible"),
    ("abime.docx", b"pas un zip", "Word illisible"),
    ("ancien.doc", b"\xd0\xcf", ".docx"),
    ("image.png", b"\x89PNG", "non pris en charge"),
    ("vide.txt", b"  \n", "vide"),
])
def test_document_illisible_message_clair(nom, donnees, attendu):
    with pytest.raises(document.DocumentIllisible, match=attendu):
        document.extraire(nom, donnees)


def test_texte_cp1252_accepte():
    assert document.extraire("notes.txt", "Le système doit être léger.".encode("cp1252")) == \
        "Le système doit être léger."


class Fichier:
    def __init__(self, nom, donnees):
        self.name, self._donnees = nom, donnees

    def getvalue(self):
        return self._donnees


def test_lire_la_saisie_texte_tape_puis_documents():
    saisie = SimpleNamespace(text="Priorité à la sécurité.", audio=None,
                             files=[Fichier("a.txt", "Le système doit A.".encode()),
                                    Fichier("b.md", "Le système doit B.".encode())])
    doc, erreur = document.lire(saisie)
    assert erreur is None and doc == {"noms": ["a.txt", "b.md"], "tape": "Priorité à la sécurité.",
                                      "texte": "Priorité à la sécurité.\nLe système doit A.\nLe système doit B."}
    assert document.lire(SimpleNamespace(text="ok", audio=None, files=[])) == (None, None)
    assert document.lire("ok") == (None, None)
    assert document.lire(None) == (None, None)


def test_lire_la_saisie_refuse_un_document_trop_long_ou_illisible(monkeypatch):
    monkeypatch.setattr(document, "LIMITE_CARACTERES", 20)
    doc, erreur = document.lire(SimpleNamespace(text="", files=[Fichier("a.txt", b"Le systeme doit " * 5)]))
    assert doc is None and "trop long" in erreur
    doc, erreur = document.lire(SimpleNamespace(text="", files=[Fichier("x.doc", b"")]))
    assert doc is None and ".docx" in erreur


def test_cahier_des_charges_colle_dans_le_chat():
    """07/10 : un cahier des charges collé dans le chat donnait ses titres numérotés comme exigences (REQ-001
    « Contexte et Objectifs Opérationnels ») et perdait son tableau, collé à raison d'une cellule par ligne."""
    import pathlib
    texte = pathlib.Path("tests/donnees/cdc_shorad_colle.txt").read_text(encoding="utf-8")
    cas = session.cas_depuis_message(texte)
    exigences = cas["exigences_fournies"]
    assert cas["scenario"] == "S2" and len(exigences) == 11
    assert "Altitude d'interception : 20 m à 6 000 m : Impératif" in exigences   # « 20 m » n'est pas un titre
    assert sum(e.startswith("Le système intercepteur doit être capable de détecter") for e in exigences) == 4
    assert not any("Contexte et Objectifs" in e or "Intégration et Déploiement" in e for e in exigences)
    assert "Rechargement : Procédure de rechargement rapide" in cas["besoin"]   # l'agent Exigences le reprend


@pytest.mark.parametrize("nom", ["cahier_des_charges_aida.pdf", "cahier_des_charges_aida.docx"])
def test_cahier_aida_de_la_demo_lu_mot_pour_mot(nom):
    """Recette du 24/11 : le PDF du cahier AIDA donnait bien 27 exigences, mais REQ-001, 016 et 027 étaient coupées
    (paragraphe ouvert après « : » ou « ; », ou sur une ligne de PDF plus courte) et leur suite partait dans le
    besoin. Les 27 textes doivent être ceux de cas/definitions/aida_s2.json, identifiant du client en tête."""
    import json
    import pathlib
    import re
    racine = pathlib.Path(__file__).resolve().parent.parent
    attendues = json.loads((racine / "cas/definitions/aida_s2.json").read_text(encoding="utf-8"))["exigences_fournies"]
    chemin = racine / "docs" / "demo" / nom
    cas = session.cas_depuis_document(document.extraire(nom, chemin.read_bytes()))
    lues = [re.sub(r"^REQ-\d+ : ", "", e) for e in cas["exigences_fournies"]]
    assert lues == attendues
    assert "des différents points d'inspection" not in cas["besoin"] and "commandes de lacet" not in cas["besoin"]


def test_exigence_sans_point_final_ne_prend_pas_la_ligne_suivante():
    """Recollage seulement après « : », « ; » ou « , » : une rangée sans point final reste seule."""
    cas = session.cas_depuis_document("SYS-01 Le drone doit voler 30 minutes\n"
                                      "le système devra aussi résister à la pluie.")
    assert cas["exigences_fournies"] == ["SYS-01 Le drone doit voler 30 minutes",
                                         "le système devra aussi résister à la pluie."]


def test_liste_numerotee_d_exigences_reste_un_message():
    """Une liste numérotée courte, sans titres, garde les règles du chat (chaque numéro est une exigence)."""
    cas = session.cas_depuis_message("Drone.\n1. voler\n2. filmer\n3. revenir à la base")
    assert cas["exigences_fournies"] == ["voler", "filmer", "revenir à la base"]
    assert session.rangees_collees(["Masse", "< 2 kg", "Impératif"]) == ["Masse : < 2 kg : Impératif"]
