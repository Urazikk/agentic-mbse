# Scénarios du faux LLM (cas drone S2)

Pour tester la chaîne sans clé API. Chaque fichier donne les réponses successives des agents SA et
Exigences ; la dernière est répétée si l'agent est rappelé plus souvent.

| Fichier | Ce qu'il vérifie | Résultat attendu |
|---|---|---|
| `s2_valide.json` | JSON valide du premier coup | 2 appels, 0 correction, 0 réparation |
| `s2_forme.json` | erreurs de forme corrigibles (texte autour du JSON, `FCT-1`, `name`, `text`, « System », liens imbriqués) | 2 appels, 0 correction, réparations journalisées |
| `s2_exigence_orpheline.json` | exigence REQ-005 sans fonction au 1er passage | boucle SF3 : seul l'agent Exigences est relancé, 1 correction |
| `s2_refus_puis_correction.json` | refus de l'ingénieur, puis proposition corrigée (FCT-010 ajoutée) | à lancer avec `--decisions` ci-dessous |

```
C=cas/definitions/drone_s2_provisoire.json
S=orchestration/reponses_faux_llm/scenarios
python -m orchestration.run --cas $C --llm faux --reponses $S/s2_valide.json --auto accord
python -m orchestration.run --cas $C --llm faux --reponses $S/s2_forme.json --auto accord
python -m orchestration.run --cas $C --llm faux --reponses $S/s2_exigence_orpheline.json --auto accord
python -m orchestration.run --cas $C --llm faux --reponses $S/s2_refus_puis_correction.json \
    --decisions "refus:ajouter l'enregistrement des données de vol,accord"
```
La fin de chaque run affiche le bilan : tours de correction et nombre de réparations automatiques.
