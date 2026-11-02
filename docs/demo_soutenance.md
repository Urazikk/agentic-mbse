# Démo de soutenance : check-list

Scénario S2 de bout en bout : des exigences données à l'interface, l'analyse SA et les exigences proposées par les
agents, la validation de l'ingénieur, l'export dans une copie Capella validée par Capella, la Spécification Système
en Word, puis l'ouverture du modèle dans Capella. Durée à l'écran : environ 5 minutes, dont 1 min 20 à 2 min de
travail des agents.

Mesures du 15/10 (Drone S2, codestral, jusqu'à la validation `capellac`, 5 runs) : 5 sur 5 exportés, 0 erreur
Capella (70 à 78 avertissements), 0 ou 1 correction automatique, 3 à 5 appels au LLM, 79 à 122 s par run.

## La veille

- [ ] `main` à jour : `git checkout main` puis `git pull`.
- [ ] Dépendances : `.venv\Scripts\python -m pip install -q -r requirements.txt -c constraints.txt`.
- [ ] `.venv\Scripts\python -m sf8.diagnostic --appel codestral` : toutes les lignes `[OK]`, appel réel réussi.
- [ ] `.env` : `MISTRAL_API_KEY`, `CAPELLA_HOME`, `CAPELLA_WORKSPACE` (chemin court, par exemple
      `C:\Users\<nom>\capella-workspace-70`).
- [ ] Workspace Capella nettoyé : supprimer les projets des répétitions (dans Capella : clic droit, Delete), pour que
      le projet de la démo soit seul dans l'explorateur.
- [ ] Une répétition complète, chronométrée, avec le vrai LLM, puis une avec le faux LLM (plan B).
- [ ] Garder les fichiers d'une répétition réussie (`sorties/<run>/`) : copie Capella, `specification.docx`.

## Juste avant

- [ ] **Capella fermé** : un Capella ouvert verrouille le workspace et l'import est refusé.
- [ ] Réseau vérifié (seul appel sortant : l'API Mistral).
- [ ] Lancer l'interface : `.venv\Scripts\python -m streamlit run interface/app.py`.
- [ ] Barre latérale : LLM `codestral`, Modèle Capella « modèle Capella vide », 3 tours de correction.
- [ ] Le texte de la démo prêt à coller :

```
Drone de surveillance autonome pour l'inspection de lignes électriques.
- Le système doit déterminer sa position avec une précision inférieure à 2 m.
- Le système doit suivre une trajectoire planifiée de façon autonome.
- Le système doit détecter un obstacle à plus de 20 m et l'éviter.
- Le système doit transmettre la vidéo à la station sol en temps réel.
- Le système doit revenir à son point de départ si la batterie passe sous 20 %.
```

## Déroulé

| Étape | Ce qu'on fait | Ce qu'on montre et dit |
|---|---|---|
| 1 | Coller le texte, Entrée | 5 exigences reconnues, scénario S2 |
| 2 | Attendre (1 min 20 à 2 min) | Le suivi en direct : agent SA, agent Exigences, contrôles SF3, correction automatique éventuelle |
| 3 | Lire la proposition | Capacités, fonctions (et sous-fonctions quand l'agent en propose), échanges, chaînes, exigences et leurs fonctions sources ; onglet « Schéma » |
| 4 | Optionnel : « Demander une correction » avec un commentaire | La boucle humaine : rien n'est écrit sans accord (critère 3) |
| 5 | « Valider et exporter » | Export dans une **copie**, import et validation par Capella (environ 1 min) : « 0 erreur » |
| 6 | Télécharger `specification.docx` et l'ouvrir | La prose de l'agent documentaire (marquée « à relire ») et les sections exactes : exigences mot pour mot, matrice de traçabilité |
| 7 | Capella s'ouvre sur le workspace ; déplier le projet, double-clic sur le `.aird` | System Analysis : fonctions, capacités, module « Exigences système (Agentic MBSE) » ; une exigence, onglet Requirements Allocation : lien « Fonction source » (critères 1 et 2) |

## Plan B

| Problème | Parade |
|---|---|
| API Mistral injoignable ou quota épuisé (429 persistant) | Barre latérale : LLM `faux`, même texte : réponses enregistrées, 0 erreur Capella, mêmes étapes à l'écran |
| Import refusé : « workspace utilisé » | Fermer Capella, puis « Réessayer l'import dans Capella » (les agents ne sont pas rappelés) |
| `export_incomplet` avec erreurs Capella | Montrer les fichiers d'une répétition réussie ; expliquer que la validation Capella fait partie des contrôles |
| Capella ne s'ouvre pas | L'ouvrir à la main sur le workspace : `& "<CAPELLA_HOME>\capella.exe" -data "<CAPELLA_WORKSPACE>"` |
| Interface bloquée | Ligne de commande : `.venv\Scripts\python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --modele cas/modeles/vide/empty.aird` |

## Limites connues, à dire si on nous les demande

- L'`.aird` n'est pas mis à jour : la copie n'a aucun diagramme (les éléments sont dans le modèle, l'ingénieur crée
  ses diagrammes dans Capella).
- Avertissements Capella restants : réalisation en LA et missions (hors périmètre SA), DCOV_07 sur une capacité
  dont toutes les fonctions sont au Système.
- S3 (compléter un modèle) est moins mûr que S2. IFE S3 avec codestral, 5 runs du 06/10, avant le message
  `ECHANGE_FONCTION_MERE` du 15/10 : plafond de 3 corrections atteint à chaque run, 5 anomalies
  `ELEMENT_IMPORTE_MODIFIE` restantes par run (modifications d'éléments importés, que l'export n'applique pas),
  un run sur 5 avec 32 `ECHANGE_FONCTION_MERE`, 4 min 30 par run en moyenne
  (`docs/benchmark_2026-10-06/regression_d5f0f6b_*`).
- SF3 ne contrôle pas la continuité des chaînes fonctionnelles (le modèle IFE officiel a des chaînes discontinues).
- Résultats variables d'un run à l'autre avec codestral : les chiffres cités sont mesurés sur 5 runs
  (`docs/benchmark_2026-10-06/`).
- Installation par un tiers hors de l'équipe pas encore faite (critère 4).
