---
titre: Spécifications techniques et exigences testables
numero: 204
date: 11/12/2026
---

Séquence 2 (prototypage), état historique au 04/11/2026 : les 24 exigences ci-dessous sont conservées telles quelles et reprises, avec leur statut final, dans le cahier de recette (310). Sujet Thales : une chaîne d'agents LLM qui produit l'analyse
système ARCADIA (couche SA), les exigences système et la spécification système, sous le contrôle de l'ingénieur.

Origine : **CdC** = cahier des charges Thales ou cadrage du tuteur (28/09) ; **Équipe** = déduite par notre analyse
(justification donnée). Priorité : **D** = indispensable à la démonstration de décembre ; **S** = souhaitable ;
**H** = hors périmètre.

## Exigences fonctionnelles

| ID | Le système doit... | Critère mesurable | Origine | Prio. |
|---|---|---|---|---|
| EF-01 | produire une SA (capacités, fonctions sur deux niveaux, échanges, chaînes, allocation au Système ou à un acteur) à partir d'une liste d'exigences (S2) | 5 runs sur 5 atteignent la validation humaine sur Drone S2 et AIDA S2 | CdC | D |
| EF-02 | produire une SA à partir d'une consigne seule (S1) | 5 runs sur 5 atteignent la validation sur IFE S1 et AIDA S1 | CdC | S |
| EF-03 | compléter un modèle SA existant (S3) sans supprimer aucun élément importé | 0 anomalie `ELEMENT_IMPORTE_SUPPRIME` à l'export ; IFE S3 validé par Capella | CdC | S |
| EF-04 | relier chaque exigence à au moins une fonction source | 100 % des exigences exportées ont un lien « Fonction source » (critère de réussite 2) | CdC | D |
| EF-05 | proposer des liens exigence-fonction justes | F1 des liens ≥ 0,90 sur `aida_liens` (27 exigences réelles, 17 notées) | Équipe : sans seuil, le critère 2 serait satisfait par des liens faux | D |
| EF-06 | écrire les exigences non fonctionnelles en « Constraints » Capella allouées | 100 % des CTR exportées ont au moins un élément contraint | CdC (28/09) | S |
| EF-07 | ne rien écrire dans un modèle sans accord explicite de l'ingénieur | aucun chemin du graphe vers l'export sans accord ; refus de tout accord scripté en import direct | CdC (critère 3) | D |
| EF-08 | écrire le modèle dans une copie, et dans le projet de l'ingénieur seulement après sauvegarde complète | modèle d'origine identique octet pour octet après un run ; sauvegarde présente avant tout import direct | CdC | D |
| EF-09 | produire un modèle que Capella 7.0 rouvre sans erreur | 0 erreur nouvelle à la validation `capellac` (règles Capella), sur 5 runs | CdC (critère 1) | D |
| EF-10 | ne créer aucun élément LA ou PA | 0 élément ajouté hors SA (`sf5.verification`) | CdC (tuteur) | D |
| EF-11 | produire la spécification système depuis l'état approuvé, exigences reprises mot pour mot | `specification.md` et `.docx` produits même si le LLM échoue ; texte des exigences identique | CdC | D |
| EF-12 | corriger lui-même les défauts détectés avant de solliciter l'ingénieur | ≤ 3 tours de correction automatique par cycle | Équipe : sans borne, coût et durée non maîtrisés | D |
| EF-13 | illustrer la SA par des schémas (architecture, une vue par chaîne) dans la spécification | 1 schéma d'architecture + 1 par chaîne dans `.md` et `.docx` | Mentor (16/10) | S |
| EF-14 | créer les diagrammes natifs [SAB] et [SDFB] dans la copie Capella | ouverts dans Capella 7.0 sans erreur (8 points, `verification_capella.md` §6) | Mentor (16/10) | S |

## Exigences non fonctionnelles

| ID | Exigence | Critère mesurable | Origine | Prio. |
|---|---|---|---|---|
| ENF-01 Performance | un run S2 complet (agents, contrôles, export, validation Capella) tient dans le temps d'une démonstration | < 3 min par run hors temps de décision humaine | Équipe : 10 min de démo au total | D |
| ENF-02 Coût | fonctionner avec une offre LLM gratuite | 0 € de dépense LLM ; budget projet ≤ 200 € TTC | CdC (budget) | D |
| ENF-03 Sécurité | aucun flux sortant autre que l'appel au LLM | 0 autre requête réseau (polices, télémétrie) au chargement de l'interface | Équipe : données d'ingénierie Thales | D |
| ENF-04 Confidentialité | n'envoyer au LLM que des cas publics | cas utilisés : IFE (Capella), AIDA (CC BY-SA), drone de l'équipe | Équipe : pas de donnée Thales sur une API publique | D |
| ENF-05 Interopérabilité | modèle compatible Capella 7.0 avec l'add-on Requirements | ouverture sans « viewpoint missing » ; liens visibles dans Requirements Allocation | CdC | D |
| ENF-06 Disponibilité | démontrable sans réseau | démo complète avec le faux LLM, 0 erreur Capella | Équipe : quota gratuit non garanti | D |
| ENF-07 Robustesse | une interruption ne fait pas perdre le travail des agents | reprise d'un run en pause sans nouvel appel au LLM | Équipe : décision humaine parfois différée | S |
| ENF-08 Installation | un tiers installe et lance la démo hors ECE | une commande (`installer.ps1` / `installer.sh`), < 30 min, sans aide | CdC (critère 4) | D |
| ENF-09 Matériel | tourner sur un poste ingénieur standard | Python 3.11 à 3.13, aucun GPU ; import automatique dans Capella sous Windows | Équipe | D |
| ENF-10 Disponibilité | prévenir l'ingénieur avant que le quota gratuit ne bloque | consommation et limite affichées, alerte à 80 % et 95 % | Équipe : blocage 429 sans prévenir | S |

## Hors périmètre (assumé)

Couches LA et PA ; diagrammes Capella autres que [SAB] et [SDFB] (l'ingénieur crée ses vues) ; import
automatique dans Capella sous Linux et macOS ; contrôle du sens métier (niveau 3), laissé à la relecture humaine.

## Note de mise à jour (11/12/2026)

Depuis cette version : deux exigences ajoutées, ENF-11 (application clé en main) et ENF-12 (web app Docker), suivies
dans le 310 ; l'import dans Capella sur Mac ARM, hors périmètre au 04/11, existe dans la V2. Portée d'EF-07 :
l'accord est donné par l'ingénieur en usage interactif ; la ligne de commande permet un accord scripté
(`--auto accord`, démos et CI) qui écrit sur une copie, et le refuse en import direct (`--en-place`).
