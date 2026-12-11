---
titre: Fiche des scénarios de démonstration
numero: 314
date: 11/12/2026
---

Soutenance du **16/12/2026 à 17 h 30**, EM126 Eiffel 1 : 45 minutes de présentation et démonstration, puis 15 minutes de questions. Les parcours ci-dessous sont **prévus** ; leur réussite en direct reste à constater.

**Configuration à figer avant la répétition.** Windows avec Capella 7.0.1 et Requirements ; application V2 et clé personnelle du fournisseur choisi. Noter le tag ou commit, le modèle exact et le poste. La release `v2.3.0-preview.1` ne comprend pas la génération pas à pas : ne pas la promettre avec ce paquet. Docker produit un ZIP à ouvrir dans Capella sur le poste, sans validation `capellac` dans le conteneur. Secours : Mac ARM avec version vérifiée la veille (le DMG 2.1 publié ne propose que le drone).

**Statuts annoncés au jury.** *Direct* : manipulation exécutée sur place ; *réponses enregistrées* : moteur exécuté en direct avec un faux LLM ; *archive* : capture ou rapport d'un essai passé ; *tiers* : LLM et Capella. Une archive ou une démo hors ligne ne démontre pas la qualité du LLM actuel.

| # | Manipulation et objectif | Couverture | Résultat à observer et preuve à garder | Secours annoncé |
|---|---|---|---|---|
| D1 | **S2 nominal, en direct.** Saisir les 5 exigences publiques du drone ; lancer, relire, approuver, exporter et ouvrir la copie Capella. | SF1–7 ; EF-01/04/07/08/09/11 ; ENF-01 | État approuvé exporté, spécification et liens présents ; relever le rapport Capella, ses erreurs **et avertissements**. Objectif : moins de 180 s hors relecture, jusqu'à la validation Capella. | Démo drone à réponses enregistrées, puis ouverture de sa copie. Conserver les captures avant séance. |
| D2 | **Refus commenté, en direct avant l'accord de D1.** Demander une correction de la proposition, puis la relire. | SF2/4 ; EF-07 | Le commentaire et la nouvelle proposition sont visibles ; aucun export du modèle avant accord. | Rejeu CLI `s2_refus_puis_correction.json` ; accord donné manuellement. |
| D3 | **Contrôles SF3.** Lire le journal réel de D1 ; montrer une réparation de forme dans un rejeu préparé. Expliquer un refus Capella archivé. | SF3/6 ; EF-04/09/12 | Distinguer **DCOM_20** (échange sur fonction décomposée, essai du 15/10) et **DCOM_23** (boucle sur une fonction, 29/11). Afficher la provenance de chaque archive. | `s2_forme.json` pour la réparation. Rapport Capella à récupérer avant séance ; sinon expliquer la réserve sans prétendre le montrer. |
| D4 | **S3, en direct si le temps le permet.** Déposer une copie publique préparée ; lancer le calcul avant la séance si nécessaire (S3 peut dépasser 3 min). | SF1/3/5 ; EF-03 | Comparer éléments importés avant/après ; montrer les modifications signalées et non appliquées. | Démo IFE S3 à réponses enregistrées : elle ne comporte pas le modèle Capella source complet, donc ne prouve pas sa réouverture. |
| D5 | **Sans réseau.** Dans « Nouvelle analyse », rejouer S1, S2 et S3 avec les réponses enregistrées. | SF8 ; ENF-06/11 | Trois parcours jusqu'aux livrables disponibles, aucun appel au fournisseur ; expliquer la limite Capella de la démo S3. | Démo préparée sur le second poste ; archive vidéo si les deux postes échouent. |
| D6 | **Docker serveur local, en direct.** Montrer l'authentification, les réglages verrouillés et une analyse. | SF8 ; ENF-12 | Refus sans identifiants ; seuls démo et fournisseur imposé sont proposés ; ZIP exporté. Annoncer le fournisseur réellement configuré (Gemini/Ollama, par exemple), **pas un LLM Thales**. | Réponses enregistrées dans le conteneur ; archive si Docker indisponible. Ne pas afficher les clés. |
| D7 | **Mesure en direct pendant D1.** Chronométrer génération, relecture et export séparément ; lire le compteur de tokens. | I1/5/6 | Sauver le rapport d'usage et les logs ; comparer uniquement des durées avec le même point d'arrêt. Un essai ne valide pas une campagne de cinq. | Tableau historique daté ; annoncer qu'aucune nouvelle mesure n'a été obtenue. |
| D8 | **Entrée du jury**, selon le temps et le quota. Exigences publiques tapées ou PDF déposé. | SF1–5 | Montrer proposition et anomalies sans garantir la réussite ni masquer les écarts ; refus possible par l'ingénieur. | Fournisseur de secours seulement si déjà configuré et testé. Sans quota : expliquer l'arrêt, ne pas présenter une réponse enregistrée comme une réponse à cette entrée. |

## Déroulé et parole de chacun

Cadrage et architecture : **10 min**. Démonstration : **20 min** (D1/D2 8 min : Simon et Gautier ; D3 4 min : Hugo et Simon ; D4 3 min : Oscar, résultat préparé si le calcul dépasse le créneau ; D5/D6 3 min : Mathis et Hugo ; D7 2 min : Nicolas, mesure commencée avec D1). Résultats, limites et transmission : **10 min**. Marge ou D8 : **5 min**. Questions : **15 min**. Répartition proposée, à confirmer en répétition ; chaque membre doit pouvoir expliquer son SF et le flux complet.

## Préparation et commandes de secours

- La veille : lancer D1 entièrement, ouvrir Capella sur un workspace de démonstration, tester D5 hors réseau et vérifier le conteneur sain. Sous Windows, préparer le mode serveur avec `compose.serveur.yaml` ; le lanceur serveur `.sh` exige un shell compatible. Préparer batterie, adaptateur vidéo et deuxième poste.
- Archiver hors secrets : version du code et du LLM, rapport d'usage, logs Capella, captures et copie exportée. Les rapports du 29/11 absents du dépôt doivent être récupérés avant de les annoncer comme preuves visibles.
- Utiliser uniquement des cas publics. La dictée envoie l'audio chez Mistral ; elle ne convient pas à des données confidentielles, même si le LLM d'analyse est local.

Depuis un environnement installé, pour le rejeu de réparation (sans accord automatique) :

```sh
python -m orchestration.run --cas cas/definitions/drone_s2_provisoire.json --llm faux --reponses orchestration/reponses_faux_llm/scenarios/s2_forme.json
```

Pour le refus commenté, remplacer le dernier chemin par `orchestration/reponses_faux_llm/scenarios/s2_refus_puis_correction.json` et suivre le scénario. Les jeux sont documentés dans `orchestration/reponses_faux_llm/scenarios/README.md` ; ils ne sont pas tous sélectionnables dans l'interface V2.
