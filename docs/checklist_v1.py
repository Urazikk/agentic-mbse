# ruff: noqa
"""Checklist de recette de la version 1.0 (séance avec Oscar avant la remise au tuteur), en Word et en Markdown :
python docs/checklist_v1.py   (écrit docs/checklist_v1.docx et docs/checklist_v1.md)"""
import pathlib
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, Cm, RGBColor

ICI = pathlib.Path(__file__).parent
TITRE = "Agentic MBSE 1.0 : checklist de recette avant la remise au tuteur"
INTRO = ("Une ligne = une action et ce qu'on doit voir. Cocher OK, ou noter le problème (message exact, capture). "
         "B = bloquant pour la remise : un B en échec se corrige avant de livrer, ou s'annonce comme limite dans la "
         "note de livraison. Poste W = Windows avec Capella 7.0.1 et Requirements (Oscar), M = Mac (Simon). "
         "Partir d'un ZIP de main téléchargé le jour même, jamais d'un dossier de développement.")

SECTIONS = [
    ("1. Installation et lancement", [
        ("W", "B", "Télécharger le ZIP de main, l'extraire dans Documents, double-clic sur « Lancer Agentic MBSE.bat »",
         "SmartScreen contourné avec « Exécuter quand même » ; installation puis navigateur ouvert sur l'interface"),
        ("M", "B", "Même chose avec « Lancer Agentic MBSE.command »",
         "Blocage macOS levé par Réglages Système, Confidentialité et sécurité, « Ouvrir quand même » ; interface ouverte"),
        ("W M", "", "Noter le temps du double-clic à l'interface ouverte", "moins de 10 min au premier lancement"),
        ("W M", "", "Fermer, relancer le lanceur", "interface ouverte en moins d'une minute, sans réinstallation"),
        ("W", "", "Dans le dossier : python -m sf8.diagnostic (dans .venv)", "1re ligne « Agentic MBSE 1.0.0 », lignes [OK]"),
    ]),
    ("2. Clé API dans l'interface", [
        ("W", "B", "Premier lancement sans clé", "encart « Configurer l'accès au LLM » avec les étapes et « Ouvrir la console Mistral »"),
        ("W", "", "Coller une clé fausse, « Tester et enregistrer »", "message d'erreur clair, la clé n'apparaît nulle part"),
        ("W", "B", "Coller la vraie clé, « Tester et enregistrer »", "test réussi ; LLM codestral choisi ; .env contient la clé"),
        ("W", "", "Barre latérale, « Changer de clé », puis « Annuler »", "rien ne change, la clé reste valable"),
        ("M", "", "Sur un poste sans clé : « Continuer sans clé (faux LLM) »", "l'interface marche avec les réponses enregistrées"),
        ("W", "B", "Barre latérale avec codestral", "avertissement : ce qui est saisi part chez le fournisseur ; encart « Utilisation du LLM »"),
    ]),
    ("3. Analyse à partir d'exigences (S2)", [
        ("W", "B", "Déposer docs/demo/cahier_des_charges_aida.pdf avec le trombone",
         "bulle « 27 exigences », suivi des étapes en direct, proposition en 2 à 4 min"),
        ("W", "", "Déposer la version Word (.docx) du même cahier", "même résultat"),
        ("W", "", "Taper 5 exigences « - Le système doit ... » dans le chat", "scénario S2 reconnu"),
        ("W", "B", "Lire la proposition", "onglet Schéma lisible, tables (capacités, fonctions, exigences avec fonction source), anomalies groupées"),
        ("W", "B", "« Demander une correction » : « Ajoute une fonction d'alerte du télépilote », puis « Envoyer la correction »",
         "nouvelle proposition qui contient la fonction ; rien n'a été écrit dans Capella"),
        ("W", "B", "« Valider et exporter »", "bulle d'export, specification.docx s'ouvre (exigences mot pour mot, matrice, schémas)"),
        ("W", "", "« Télécharger la copie Capella (.zip) »", "le zip contient .aird, .capella, .afm, .project"),
        ("W", "", "Taper « oui ? » pendant une pause", "pris comme une question, jamais comme un accord"),
    ]),
    ("4. Analyse à partir d'un besoin seul (S1)", [
        ("W", "", "Taper 2 ou 3 phrases de besoin (ex. un drone de livraison)", "scénario S1, SA à deux niveaux, exigences proposées"),
        ("W", "", "Valider", "export et spécification comme en S2"),
    ]),
    ("5. Résultat dans Capella", [
        ("W", "B", ".env avec CAPELLA_HOME et CAPELLA_WORKSPACE, Capella fermé, refaire une analyse S2 jusqu'à l'export",
         "journal : « validation Capella : 0 erreur » ; Capella s'ouvre sur le workspace"),
        ("W", "B", "Dans Capella : la copie", "s'ouvre sans erreur ; fonctions SA sous Root System Function ; aucun élément LA ou PA ajouté"),
        ("W", "B", "Ouvrir une exigence, onglet Requirements Allocation", "lien « Fonction source » vers sa fonction"),
        ("W", "", "Capacités, chaînes, contraintes", "chaînes rattachées à leur capacité ; contraintes sous la SA"),
        ("W", "", "Laisser Capella ouvert et refaire un export", "verrou du workspace signalé ; « Réessayer l'import dans Capella » marche une fois Capella fermé"),
        ("W", "B", "Vérifier le modèle d'origine (cas/modeles/vide)", "inchangé : l'outil n'écrit que dans une copie"),
    ]),
    ("6. Diagrammes natifs dans Capella (essai)", [
        ("W", "", "CAPELLA_DIAGRAMMES=1 dans .env, refaire un export", "journal : diagrammes écrits dans la copie (essai)"),
        ("W", "", "Points D1 à D8 de docs/verification_capella.md, section 6", "8/8 : [SAB] et [SDFB] s'ouvrent, lisibles, sans erreur ; sinon on les laisse désactivés"),
    ]),
    ("7. Compléter son propre projet Capella (S3)", [
        ("W", "B", "Zipper le dossier tests/donnees/capella/test7_0 (projet public avec SA et 34 diagrammes) et le déposer avec le trombone", "projet reconnu, analyse S3 lancée"),
        ("W", "", "Déposer .aird, .capella et .afm ensemble", "même résultat"),
        ("W", "", "Déposer un .aird seul", "refus lisible : il manque le .capella ou le .afm"),
        ("W", "", "Déposer les 3 fichiers de tests/donnees/capella/library_project", "arrêt lisible : projet lié à une bibliothèque Capella, pas encore pris en charge"),
        ("W", "B", "Après un dépôt des 3 fichiers seuls : importer la copie dans Capella (File, Import, Existing Projects)", "import accepté (la copie a son .project)"),
        ("W", "B", "Valider, puis ouvrir la copie dans Capella", "éléments et diagrammes d'origine conservés, ajouts visibles, validation Capella sans erreur nouvelle, projet d'origine intact"),
        ("W", "", "Barre latérale « Ou votre projet Capella (.aird) » + « Import direct dans ce projet », sur une copie de test",
         "sauvegarde du projet créée avant écriture ; projet modifié ; F5 dans Capella"),
    ]),
    ("8. Adapter les agents (commandes du chat)", [
        ("W", "", "/aide", "liste des commandes"),
        ("W", "B", "/sa, /exigences, /documentaire", "rôle, réglages et consignes de chaque agent ; jamais lancé comme une analyse"),
        ("W", "B", "/sa ajoute : nommer les fonctions avec un verbe à l'infinitif, puis une analyse", "consigne appliquée (ligne au journal), visible dans /sa"),
        ("W", "", "/exigences ajoute : ..., puis /exigences reinitialiser", "retour aux consignes d'origine"),
        ("W", "", "Ouvrir orchestration/prompts.py", "les prompts de chaque agent y sont lisibles et commentés (pour aller plus loin)"),
    ]),
    ("9. Historique et reprise", [
        ("W", "", "Barre latérale « Historique »", "analyses du jour avec titre et statut"),
        ("W", "", "Cliquer une analyse passée", "conversation rouverte, sans nouvel appel au LLM"),
        ("W", "", "Renommer, puis Supprimer une analyse", "titre changé ; analyse retirée après confirmation"),
        ("W", "B", "Fermer le navigateur pendant une pause, relancer", "l'analyse en pause se retrouve et reste décidable"),
        ("W", "", "Recharger la page pendant le travail des agents", "« Réessayer : reprendre le travail des agents » fonctionne"),
        ("W", "", "« Nouvelle analyse »", "conversation vide"),
    ]),
    ("10. Données, quota et retour d'usage", [
        ("W", "B", "« Rapport d'usage pour l'équipe », « Préparer le rapport », « Voir ce qui sera envoyé »",
         "durées, corrections, statuts ; aucun besoin, nom ou texte d'exigence"),
        ("W", "", "« Télécharger le rapport (JSON) »", "fichier rapport_usage_agentic_mbse.json"),
        ("W", "", "python -m sf8.diagnostic --appel codestral", "appel réussi ; copier le bloc des en-têtes de limite pour l'équipe"),
        ("W", "", "Ligne sous la bulle « Cette analyse : n appels, x tokens »", "présente avec codestral"),
    ]),
    ("11. Plan B et cas difficiles", [
        ("M", "B", "Couper le Wi-Fi, LLM « faux », cas prêt drone_s2_provisoire, valider", "analyse et spécification complètes sans réseau"),
        ("W", "", "Dictée : icône micro, dicter 2 exigences", "texte transcrit dans la zone de saisie, jamais envoyé seul"),
        ("W", "", "Déposer un PDF scanné (image)", "refus lisible"),
        ("W", "", "Envoyer « merci » après un export", "rien n'est relancé"),
    ]),
    ("12. Documents remis au tuteur", [
        ("W M", "B", "Relire docs/livraison_tuteur.pdf", "à jour : dates, limites, rien de faux par rapport aux essais du jour"),
        ("W M", "B", "Relire docs/fiche_prise_en_main.pdf en suivant le parcours réel", "chaque étape correspond à l'écran"),
        ("W M", "", "Ouvrir docs/questionnaire_tuteur.docx et la vidéo", "lisibles"),
    ]),
]


def ecrire_markdown() -> None:
    lignes = [f"# {TITRE}", "", INTRO, ""]
    for nom, items in SECTIONS:
        lignes += [f"## {nom}", "", "| Poste | B | Action | Attendu | OK |", "|---|---|---|---|---|"]
        lignes += [f"| {p} | {b} | {a} | {e} | |" for p, b, a, e in items]
        lignes.append("")
    lignes += ["## Décision", "", "Remise au tuteur si toutes les lignes B sont OK, ou si chaque échec B est annoncé "
               "comme limite dans la note de livraison. Puis : tag v1.0.0 et release GitHub.", ""]
    (ICI / "checklist_v1.md").write_text("\n".join(lignes), encoding="utf-8")


def ecrire_word() -> None:
    d = docx.Document()
    for s in d.sections:
        s.left_margin = s.right_margin = Cm(1.5); s.top_margin = s.bottom_margin = Cm(1.4)
    d.styles["Normal"].font.name = "Calibri"; d.styles["Normal"].font.size = Pt(9.5)
    p = d.add_paragraph(); r = p.add_run(TITRE); r.bold = True; r.font.size = Pt(15)
    r.font.color.rgb = RGBColor(0x2B, 0x1A, 0x5E)
    d.add_paragraph(INTRO)
    largeurs = [Cm(1.2), Cm(0.7), Cm(7.6), Cm(7.0), Cm(1.5)]
    for nom, items in SECTIONS:
        p = d.add_paragraph(); r = p.add_run(nom); r.bold = True; r.font.size = Pt(11.5)
        r.font.color.rgb = RGBColor(0x00, 0x73, 0x7A); p.paragraph_format.space_before = Pt(8)
        t = d.add_table(rows=1, cols=5); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for c, texte in zip(t.rows[0].cells, ["Poste", "B", "Action", "Attendu", "OK"]):
            c.text = texte; c.paragraphs[0].runs[0].bold = True
        for p_, b, a, e in items:
            cel = t.add_row().cells
            for c, texte in zip(cel, [p_, b, a, e, "☐"]):
                c.text = texte
        for i, col in enumerate(t.columns):
            col.width = largeurs[i]
        for row in t.rows:
            for c, w in zip(row.cells, largeurs):
                c.width = w
    p = d.add_paragraph(); r = p.add_run("Décision"); r.bold = True; r.font.size = Pt(11.5)
    d.add_paragraph("Remise au tuteur si toutes les lignes B sont OK, ou si chaque échec B est annoncé comme limite dans "
                    "la note de livraison. Puis : tag v1.0.0 et release GitHub. Signé : ........  Date : ........")
    d.save(ICI / "checklist_v1.docx")


if __name__ == "__main__":
    ecrire_markdown()
    ecrire_word()
