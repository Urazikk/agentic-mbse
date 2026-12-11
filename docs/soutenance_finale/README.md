# Documentation de la soutenance finale (16/12/2026)

Sources Markdown, schéma et PDF des documents à déposer (convention `AAAAMMJJ-<n° projet>-#<n° document>.pdf`).
Les 15 documents des trois séquences sont à déposer (1xx séquence 1, 2xx séquence 2, 3xx séquence finale).

| N° | Document | Limite |
|---|---|---|
| 101 | [Architecture fonctionnelle finale](101_architecture_fonctionnelle_finale.md) | 2 pages |
| 102 | [Architecture technique et état de l'art composant](102_architecture_technique_initiale.md) (séquence 1 ; Big Picture : `architecture_initiale.png`) | 2 pages |
| 103 | Support de la soutenance 1 : PDF d'origine à placer en `103_support_soutenance1.pdf` (recopié tel quel) | 10 diapositives |
| 204 | [Spécifications techniques et exigences testables](204_exigences_testables.md) (séquence 2) | 2 pages |
| 205 | [Plan de validation et protocole de test](205_plan_de_validation.md) (séquence 2) | 2 pages |
| 206 | [Choix des composants et preuves](206_choix_composants.md) (séquence 2, évolution jusqu'au 08/12) | 3 pages |
| 207 | [Journal des risques techniques actualisé](207_journal_des_risques.md) | 2 pages |
| 208 | [Architecture technique finale](208_architecture_technique_finale.md) (schéma : `architecture_finale.png`) | 2 pages |
| 209 | Support de la soutenance 2 : `../soutenance2/pdf/support_soutenance2.pdf`, recopié tel quel | 10 diapositives |
| 310 | [Cahier de recette et matrice de conformité](310_cahier_de_recette.md) | 3 pages |
| 311 | [Indicateurs de performance et objectifs](311_indicateurs.md) | 1 page |
| 312 | [Qualité technique et intégration](312_qualite_integration.md) | 2 pages |
| 313 | [Kit de transmission](313_kit_de_transmission.md) (+ `README.md` du dépôt) | 4 pages |
| 314 | [Fiche des scénarios de démonstration](314_scenarios_demo.md) | 2 pages |
| 315 | [Support de soutenance](315_support_soutenance.md) (diapositives séparées par `---slide---`) | 10 diapositives |

Régénérer les PDF avec le vrai numéro de projet et la date de rédaction (pandoc, pypdf et Chrome requis) :

```bash
python docs/soutenance_finale/construire_pdf.py --projet "#PFE27-T-3499" --date 20261211
```

```bash
python docs/soutenance_finale/schema_architecture_finale.py docs/soutenance_finale/architecture_finale.png
```

```bash
python docs/soutenance_finale/schema_architecture_initiale.py docs/soutenance_finale/architecture_initiale.png
```

Le script vérifie la limite de pages de chaque document. Numéro de projet : `#PFE27-T-3499`. Dépôt sur la plateforme au plus tard le vendredi 11/12/2026 ; un document
modifié se régénère à la date du jour (la date la plus récente fait foi).
