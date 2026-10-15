# Benchmark de la chaîne (20261006_1524)

| Cas | Fournisseur | Validation atteinte | Appels | Tokens (entrée + sortie) | Corrections | Réparations | Anomalies restantes | Anomalies fréquentes | Exigences liées | F1 fonctions | F1 liens | Durée (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| aida_s2 | codestral | 2/3 | 6 | 131661 | 3 | 21.5 | 38.5 | REF_INCONNUE x152, ECHANGE_FONCTION_MERE x40, EXIGENCE_ORPHELINE x14 | 0.73 | 0.53 | 0.47 | 363.33 |
| aida_liens | codestral | 2/3 | 3 | 43408 | 1 | 0.5 | 0 | EXIGENCE_ORPHELINE x3, REF_INCONNUE x3 | 1.0 | 0.97 | 0.89 | 137.27 |

Échecs (anomalies restantes après la dernière correction) :
- aida_s2 / codestral / run 3 : CAPACITE_SANS_CHAINE x1 ; REF_INCONNUE x152
- aida_liens / codestral / run 1 : EXIGENCE_ORPHELINE x3 ; REF_INCONNUE x3
