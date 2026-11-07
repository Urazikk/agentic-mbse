# Agentic MBSE 1.0 : note de livraison au tuteur

Madame, Monsieur,

Voici la version 1.0 d'Agentic MBSE, l'outil que notre équipe de PFE (ECE Paris) développe sur le sujet que vous
nous avez proposé. Il produit une analyse système ARCADIA (couche SA), les exigences système reliées à leurs
fonctions et la spécification système, à partir d'un besoin, d'une liste d'exigences ou d'un modèle SA existant.
Rien n'est écrit dans un modèle sans votre accord, et l'écriture se fait dans une copie.

Nous vous la confions pour une raison précise : **savoir comment l'outil se comporte entre les mains d'un ingénieur
système**, et non plus seulement sur nos cas de test. Vos essais et vos retours nourriront notre soutenance finale
du 16/12.

## 1. Avant tout : vos données

L'outil envoie le texte que vous saisissez ou déposez à l'**API de Mistral** (offre gratuite, serveurs hors de
Thales). C'est son seul appel sortant ; l'interface le rappelle sous le choix du LLM.

- **N'utilisez aucune donnée Thales confidentielle avec Mistral** : prenez un cas public, un système inventé, ou un
  système réel décrit en termes génériques.
- Pour un cas interne, choisissez le LLM local **`ollama-qwen`** (Ollama installé sur votre poste, README section
  « Modèles locaux ») : rien ne sort du poste, mais les propositions sont nettement moins bonnes.
- Le rapport d'usage que nous vous demandons (section 4) ne contient aucun contenu : seulement des durées, des
  compteurs et des codes d'anomalie.

## 2. Démarrer (20 à 30 minutes)

Suivez `docs/fiche_prise_en_main.pdf` (2 pages) : télécharger le projet, double-cliquer sur `Lancer Agentic MBSE`
(`.bat` sous Windows, `.command` sur Mac), créer une clé Mistral gratuite et la coller dans l'interface. La vidéo
`docs/videos/agentic_mbse_presentation_musique.mp4` (1 min 42) montre le parcours. Sans clé, le LLM « faux » rejoue
des réponses enregistrées pour découvrir l'interface.

Pour que la copie soit importée et validée automatiquement dans Capella 7.0 (Windows), renseignez `CAPELLA_HOME` et
`CAPELLA_WORKSPACE` dans le fichier `.env` (README, section « Import automatique dans Capella »). Sinon, la copie est dans
`sorties/<analyse>/` et s'importe à la main (File, Import, Existing Projects).

## 3. Ce que nous vous proposons d'essayer

Trois essais d'une vingtaine de minutes chacun suffisent ; davantage nous aide encore.

1. **Des exigences** (scénario S2) : collez ou déposez (PDF, Word) une liste d'exigences système. Exemple prêt :
   `docs/demo/cahier_des_charges_aida.pdf` (drone AIDA, public).
2. **Un besoin seul** (S1) : décrivez le système en quelques phrases.
3. **Un modèle à compléter** (S3) : déposez un projet Capella non confidentiel (zip du dossier, ou `.aird` +
   `.capella` + `.afm`).

À chaque proposition, relisez-la comme vous le feriez pour un collègue : refusez avec une consigne en français
(« ajoute... », « la fonction X doit être allouée à... ») tant qu'elle ne vous convient pas, puis validez. Les
commandes `/sa` et `/exigences` montrent et ajustent les consignes des agents ; `/aide` les liste.

## 4. Ce que nous vous demandons en retour

- **Le rapport d'usage** : barre latérale, « Rapport d'usage pour l'équipe », « Préparer le rapport »,
  « Télécharger ». « Voir ce qui sera envoyé » en montre le contenu avant envoi. La case « Inclure mes demandes de
  correction » ajoute le texte de vos refus : à cocher seulement s'il ne cite rien de confidentiel.
- **Le questionnaire** `docs/questionnaire_tuteur.docx` (10 minutes).
- Si possible, **une copie Capella produite** par l'outil sur un cas public, telle que vous l'avez retouchée : elle
  nous montre ce qu'un ingénieur change après l'outil.

Idéalement **avant le 30/11**, pour que nous puissions en tenir compte avant la soutenance finale.

## 5. Ce que l'outil ne fait pas encore

- La couche SA seulement (cadrage du 28/09) : ni OA, ni LA, ni PA.
- Partant d'une simple consigne, la SA proposée reste éloignée d'une SA d'expert (F1 des fonctions 0,50 face au
  modèle AIDA officiel) ; les liens exigence-fonction sont bons quand la SA est donnée (F1 0,94). Votre relecture
  est indispensable : c'est précisément ce que nous voulons mesurer.
- L'import et la validation automatiques dans Capella sont testés sous Windows seulement.
- Un projet lié à une bibliothèque Capella (autre projet du workspace) n'est pas encore pris en charge : l'outil le
  dit et n'écrit rien.
- Les diagrammes Capella natifs sont en essai et désactivés par défaut ; des schémas sont fournis en images dans
  la spécification.
- Le quota de l'offre gratuite Mistral peut bloquer un temps ; l'interface affiche la consommation du mois.

## 6. En cas de problème

Lancez `python -m sf8.diagnostic` dans le dossier du projet (ou relisez la fiche, section « En cas de problème », et le README, « Problèmes fréquents ») et envoyez-nous
sa sortie. Contact : Simon Gallais (installation, SF8) pour l'équipe Agentic MBSE.

Merci pour votre temps et pour ce sujet.

L'équipe Agentic MBSE : Mathis Leitao, Hugo Bassaget, Simon Gallais, Gautier Deplanque, Oscar Schwartz, Nicolas
Cottez.
