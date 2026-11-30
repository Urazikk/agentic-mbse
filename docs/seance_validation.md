# Séance de validation avant la livraison au tuteur (version 1.0)

But : transformer « ça devrait marcher » en preuves, sur de vrais postes, avant de livrer l'outil au tuteur Thales.
Une séance d'environ 1 h 30 sous Windows (Oscar, et une personne hors de l'équipe pour la partie A), plus 20 min
sur le Mac de Simon. Chaque partie dit quoi faire, ce qui est attendu et quoi renvoyer. Remplir le tableau de
résultats en fin de document et le pousser dans le dépôt (ou l'envoyer à Simon) avec les fichiers demandés.

Prérequis : `main` à jour (version 1.0.0, affichée en première ligne de `python -m sf8.diagnostic`), une clé
Gemini personnelle (gratuite, aistudio.google.com) pour les parties C et E.

## A. Installation par une personne hors de l'équipe (critère 4) : 30 min, Windows

1. Lui remettre seulement `docs/fiche_prise_en_main.pdf` et le ZIP de `main` (GitHub : Code, Download ZIP).
2. Lancer un chronomètre. La personne suit la fiche seule : double-clic sur `Lancer Agentic MBSE.bat`, clé saisie
   dans l'interface (sa propre clé ou « Continuer sans clé »), une analyse du cas prêt `drone_s2_provisoire`, puis
   « Valider et exporter » et ouverture de `specification.docx`.
3. N'aider qu'en cas de blocage, et noter alors l'étape, le message exact et la solution.

Attendu : interface ouverte et spécification Word ouverte en moins de 30 min, sans aide. Renvoyer : temps total, nom
(ou « ami de Gautier »...), version de Windows et de Python, liste des blocages, et capture de la spécification.

## B. Même parcours sur Mac (Simon) : 15 min

Même chose avec `Lancer Agentic MBSE.command` sur un ZIP fraîchement téléchargé. Le blocage de macOS (« Apple n'a pas
pu confirmer... ») est attendu : la fiche donne la solution (Réglages Système, Confidentialité et sécurité, Ouvrir
quand même). Renvoyer : temps total et blocages.

## C. Régression de l'export Capella depuis le 15/10 (critère 1) : 25 min, Windows avec Capella

L'export a changé depuis la dernière validation (schémas, nom des copies, diagrammes en essai) : il faut la refaire.
`.env` contient `GEMINI_API_KEY`, `CAPELLA_HOME` et `CAPELLA_WORKSPACE` ; Capella est fermé (LLM par défaut :
`gemini-lite` depuis le 29/11 ; AIDA S2 exporté avec 0 erreur Capella ce jour-là).

```
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --auto accord --modele cas/modeles/vide/empty.aird
python -m orchestration.run --cas cas/definitions/aida_s2.json --auto accord --modele cas/modeles/vide/empty.aird
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux --auto accord --modele cas/modeles/vide/empty.aird
```

Attendu pour chacune : le journal contient « validation Capella : 0 erreur » et le statut est `exporte`. Renvoyer :
les trois lignes de résultat, la durée affichée, et `sorties/<run>/capella_*.log` en cas d'erreur.

## D. Diagrammes natifs dans Capella : 20 min, Windows avec Capella

Suivre `docs/verification_capella.md` section 6 (points D1 à D8, avec `CAPELLA_DIAGRAMMES=1` dans `.env`). Attendu :
8 points sur 8. Renvoyer : le tableau D1 à D8 rempli, une capture du [SAB] et du [SDFB], l'Error Log en cas de souci.
Si tout est bon, les diagrammes seront activés par défaut dans la version livrée.

## E. Mesures sur le code actuel : fait le 29/11 avec `gemini-lite`

Mistral n'a plus d'offre gratuite (402 sans facturation) : les mesures ont été faites le 29/11 avec `gemini-lite`,
devenu le LLM par défaut (17 analyses, toutes jusqu'à la validation ; `docs/benchmark_sans_mistral.md`). Pour les
refaire sur un autre poste :

```
python -m sf8.diagnostic --appel gemini-lite
python -m benchmark.graphe --fournisseurs gemini-lite --runs 5 --cas cas/definitions/aida_s2.json cas/definitions/aida_liens.json
```

La seconde commande tourne seule une quinzaine de minutes (10 analyses) et écrit un tableau dans
`benchmark/resultats/` : renvoyer le fichier `.md` produit. Attendu : 5/5 et 5/5 atteignent la validation, F1 des
liens proche de 0,92 sur `aida_liens` (29/11). Gemini n'envoie aucun en-tête de limite : la vérification des noms
d'en-têtes ne vaut que pour Mistral, avec une clé facturée (`--appel codestral`).

## F. Rapport d'usage : 2 min

Dans l'interface, barre latérale, « Rapport d'usage pour l'équipe », « Préparer le rapport », puis télécharger le
JSON. Attendu : les analyses de la séance y figurent, sans aucun contenu. C'est le fichier que le tuteur nous
renverra : vérifier qu'il se lit bien.

## Résultats à remplir

| Partie | Résultat | Durée | Blocages ou remarques |
|---|---|---|---|
| A. Installation par un tiers (Windows) | | | |
| B. Installation sur Mac | | | |
| C. Drone S2 gemini-lite, validation Capella | | | |
| C. AIDA S2 gemini-lite, validation Capella (0 erreur le 29/11) | | | |
| C. Drone S2 faux LLM, validation Capella | | | |
| D. Diagrammes natifs, points D1 à D8 | /8 | | |
| E. Mesures gemini-lite (fait le 29/11) | | | |
| E. Benchmark AIDA S2 et aida_liens | | | |
| F. Rapport d'usage | | | |
