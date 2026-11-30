# Agentic MBSE 1.0.0 : note de livraison au tuteur

Madame, Monsieur,

Voici la version 1.0.0 d'Agentic MBSE, l'outil que notre équipe de PFE (ECE Paris) développe sur le sujet que vous
nous avez proposé. Il produit une analyse système ARCADIA (couche SA), les exigences système reliées à leurs
fonctions et la spécification système, à partir d'un besoin, d'une liste d'exigences ou d'un modèle SA existant.
Rien n'est écrit dans un modèle sans votre accord, et l'écriture se fait dans une copie, sauf import direct demandé.

Nous vous la confions pour une raison précise : **savoir comment l'outil se comporte entre les mains d'un ingénieur
système**, et non plus seulement sur nos cas de test. Vos essais et vos retours nourriront notre soutenance finale
du 16/12.

## 1. Avant tout : vos données

Deux choses quittent votre poste, vers des serveurs hors de Thales :

- le texte que vous saisissez ou déposez, vers l'API du fournisseur du LLM choisi : **Google** (`gemini-lite`, par
  défaut), **Mistral** (`codestral`) ou **Groq** (`groq-gptoss`) ; l'interface le rappelle sous le choix du LLM ;
- l'audio de la **dictée** (bouton micro de la zone de saisie), transcrit par Voxtral de Mistral avec la même clé,
  **quel que soit le LLM choisi** (sans clé Mistral à facturation activée, la dictée est indisponible).

Ce que nous vous demandons :

- **N'utilisez aucune donnée Thales confidentielle avec un LLM en ligne** : prenez un cas public, un système
  inventé, ou un système réel décrit en termes génériques.
- Pour un cas interne, choisissez le LLM local **`ollama-qwen`** (Ollama installé sur votre poste, README section
  « Modèles locaux (Ollama) ») : le texte saisi ou déposé reste alors sur le poste, mais **ne dictez pas** : la
  dictée part chez Mistral même dans ce cas (l'interface le rappelle sous le choix du LLM). Nous n'avons pas mesuré la
  qualité des propositions avec ce modèle local.
- Le rapport d'usage que nous vous demandons (section 4) ne contient, par défaut, aucun contenu : seulement des
  durées, des compteurs et des codes d'anomalie. Le texte de vos demandes de correction n'y figure que si vous cochez
  l'option correspondante.

## 2. Démarrer (environ 15 minutes)

Suivez `docs/fiche_prise_en_main.pdf` (2 pages) : télécharger le projet, double-cliquer sur `Lancer Agentic MBSE`
(`.bat` sous Windows, `.command` sur Mac), créer une clé API et la coller dans l'interface.

**Changement de LLM.** Vous aviez demandé Mistral en priorité. Son offre gratuite « Experiment » n'existe plus
(constaté le 29/11) : l'API répond 402 tant que la facturation à l'usage n'est pas activée, et nous n'avons pas
de budget pour une API payante. Nous avons donc mesuré les offres gratuites : `gemini-lite` (Google, gemini-3.5-flash-lite, gratuit, sans
carte) fait au moins aussi bien que `codestral` sur nos cas de test (17 analyses, F1 des liens 0,92 contre 0,94 quand
la SA est donnée, F1 des fonctions 0,58 contre 0,50 depuis les 27 exigences AIDA), avec 2 à 6 fois moins de tokens ;
une analyse AIDA complète a été acceptée par Capella (0 erreur). C'est désormais le LLM par défaut et le premier
choix de l'encart de clé. Si Thales dispose d'un accès Mistral facturé, `codestral` reste disponible dans le même
encart. Comptez
environ 15 minutes la première fois, dont 3 à 10 minutes d'installation automatique. Le lanceur Windows a été
essayé en recette (avertissement SmartScreen : « Informations complémentaires » > « Exécuter quand même ») ; le
lanceur Mac n'a pas encore été essayé sur un vrai Mac. La vidéo
`docs/videos/agentic_mbse_presentation_musique.mp4` (1 min 42, avec musique) présente l'idée et le démarrage ;
tournée le 16/10, elle montre une interface dont quelques boutons ont changé depuis (la fiche montre l'écran
actuel). Sans clé, le LLM « faux » rejoue des réponses enregistrées pour découvrir l'interface.

**Résultat dans Capella.** Pour que la copie soit importée et validée automatiquement par Capella (Windows, testé avec
Capella 7.0.1 et l'add-on Requirements Viewpoint 0.14.0), renseignez `CAPELLA_HOME` et `CAPELLA_WORKSPACE` dans le
fichier `.env` (README, section « Import automatique dans Capella »). Sinon, téléchargez la copie depuis l'interface
(« Télécharger la copie Capella (.zip) ») et importez-la à la main : File > Import > General > Existing Projects into
Workspace, « Select archive file ».

**Import direct dans votre propre projet** (option, à essayer d'abord sur une copie de test du projet) : panneau de
gauche, « Ou votre projet Capella (.aird) », puis case « Import direct dans ce projet ». Avant de valider,
enregistrez et fermez ce projet dans Capella (la consigne s'affiche sous la case). Après votre accord, l'outil
sauvegarde tout le projet (`sorties/<analyse>/sauvegarde_<projet>_<date>`), puis l'écrit. La réponse affiche
« Votre projet modifié », la sauvegarde et la marche à suivre : dans Capella, sélectionner le projet puis F5
(File > Refresh), fermer et rouvrir le `.aird` ; si Capella propose de recharger, accepter, sans enregistrer
l'ancienne session (elle écraserait l'import) ; puis Validate Model.

## 3. Ce que nous vous proposons d'essayer

Trois essais d'une vingtaine de minutes chacun suffisent ; davantage nous aide encore.

1. **Des exigences** (scénario S2) : collez une liste d'exigences système, ou déposez un PDF ou un Word avec le
   **+** de la zone de saisie. Exemple prêt : `docs/demo/cahier_des_charges_aida.pdf` (ou `.docx`), drone AIDA,
   public : l'outil y reconnaît les 27 exigences.
2. **Un besoin seul** (S1) : décrivez le système en quelques phrases. La SA sur deux niveaux de fonctions est
   demandée et contrôlée depuis le 28/11 ; vérifiée le 29/11 avec `gemini-lite` (4 analyses AIDA et IFE en S1).
3. **Un modèle à compléter** (S3) : déposez un projet Capella non confidentiel (zip du dossier, ou `.aird` +
   `.capella` + `.afm` ensemble) avec le **+**. L'outil complète une copie ; votre projet n'est pas modifié.

À chaque proposition, relisez-la comme vous le feriez pour un collègue. Tant qu'elle ne vous convient pas :
**Demander une correction**, décrivez-la en français dans « Ce qu'il faut corriger » (« ajoute... », « la fonction X
doit être allouée à... »), puis **Envoyer la correction** ; le chat marche aussi. Puis **Valider et exporter**. Une
question (« oui ? ») n'est jamais prise pour un accord. Les commandes `/sa` et `/exigences` montrent et ajustent les
consignes des agents ; `/aide` les liste.

## 4. Ce que nous vous demandons en retour

- **Le rapport d'usage** : barre latérale, « Rapport d'usage pour l'équipe », « Préparer le rapport », puis
  « Télécharger le rapport (JSON) » (fichier `rapport_usage_agentic_mbse_<date>.json`). « Voir ce qui sera envoyé » en
  montre le contenu avant envoi. La case « Inclure mes demandes de correction » ajoute le texte de vos refus : à
  cocher seulement s'il ne cite rien de confidentiel. Secours, dans le dossier du projet :
  `.venv\Scripts\python -m sf8.rapport_usage` (Mac : `.venv/bin/python -m sf8.rapport_usage`), qui écrit
  `sorties/rapport_usage_<date>.json`.
- **Le questionnaire** `docs/questionnaire_tuteur.docx` (10 à 15 minutes).
- Si possible, **une copie Capella produite** par l'outil sur un cas public, telle que vous l'avez retouchée : elle
  nous montre ce qu'un ingénieur change après l'outil.

Idéalement **avant le 07/12**, pour que nous puissions en tenir compte avant la soutenance finale.

## 5. Ce que l'outil ne fait pas encore

- La couche SA seulement (cadrage du 28/09) : ni OA, ni LA, ni PA.
- La SA proposée par l'outil reste éloignée d'une SA d'expert : face au modèle AIDA officiel, F1 des fonctions 0,58
  à partir des 27 exigences (S2) et 0,53 à partir du seul besoin (S1). Les liens exigence-fonction sont bons quand
  la SA est donnée (F1 0,92). Mesures du 29/11 avec `gemini-lite` (5 analyses en S2, 2 en S1), sur le code livré.
  Votre relecture est indispensable : c'est précisément ce que nous voulons mesurer.
- S1 : SA à deux niveaux de fonctions demandée et contrôlée depuis le 28/11, vérifiée le 29/11 avec `gemini-lite`
  sur 4 analyses ; l'écart à une SA d'expert reste grand (F1 des fonctions 0,20 sur IFE).
- Import et validation automatiques dans Capella testés sous Windows seulement. Dernière validation par les règles
  de Capella (24/11) : 0 erreur, 38 avertissements.
- Import direct : le projet doit être fermé dans Capella pendant l'écriture, puis rechargé à la main (section 2).
- Un projet lié à une bibliothèque Capella (autre projet du workspace) n'est pas encore pris en charge : l'outil le
  dit et n'écrit rien.
- En S3, l'agent modifie parfois un élément importé : c'est signalé, et jamais appliqué à l'export.
- Les diagrammes Capella natifs sont en essai et restent désactivés par défaut. Plus aucun nom d'échange superposé
  (vérifié dans Capella le 29/11, y compris après F5), mais ces noms sont presque illisibles avec le thème sombre de
  Capella (30/11). Des schémas de la SA sont fournis en images dans la spécification.
- La dictée passe toujours par Mistral : elle demande une clé Mistral facturée, en plus de la clé Gemini (section 1).
- Mistral n'a plus d'offre gratuite ; les offres gratuites de Gemini et Groq ont un quota par jour qui peut bloquer
  jusqu'au lendemain. L'interface affiche la consommation du mois.

## 6. En cas de problème

Dans le dossier du projet, lancez `.venv\Scripts\python -m sf8.diagnostic` (Mac : `.venv/bin/python -m
sf8.diagnostic`) et envoyez-nous sa sortie ; sa première ligne donne la version (« Agentic MBSE 1.0.0 »). Voir
aussi la fiche, section « En cas de problème », et le README, « Problèmes fréquents ». Contact : Simon Gallais
(installation), **[adresse e-mail à compléter avant l'envoi]**.

Merci pour votre temps et pour ce sujet.

L'équipe Agentic MBSE : Mathis Leitao, Hugo Bassaget, Simon Gallais, Gautier Deplanque, Oscar Schwartz, Nicolas
Cottez.
