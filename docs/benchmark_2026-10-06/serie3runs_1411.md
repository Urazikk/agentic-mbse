# Benchmark de la chaîne (20261006_1411)

| Cas | Fournisseur | Validation atteinte | Appels | Tokens (entrée + sortie) | Corrections | Réparations | Anomalies restantes | Anomalies fréquentes | Exigences liées | F1 fonctions | F1 liens | Durée (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| drone_s2_provisoire | codestral | 2/3 | 4 | 17498 | 1 | 0 | 0 | CHAINE_ECHANGE_HORS x1 | 1.0 | - | - | 64.23 |
| ife_s1 | codestral | 3/3 | 2 | 9530 | 0 | 0 | 0 | - | 1.0 | 0.13 | - | 37.93 |
| ife_s3 | codestral | 1/3 | 6 | 91950 | 3 | 0 | 7 | CHAINE_ECHANGE_HORS x67, ELEMENT_IMPORTE_MODIFIE x15, ECHANGE_FONCTION_MERE x7 | 1.0 | 0.49 | - | 304.47 |
| aida_s1 | codestral | 1/3 | 6 | 27149 | 3 | 0 | 1 | CHAINE_ECHANGE_HORS x6, FONCTION_ORPHELINE x4, CHAINE_SANS_ECHANGE x1 | 1.0 | 0.18 | - | 125.6 |
| aida_s2 | codestral | 2/3 | 4.5 | 95722 | 2 | 3.5 | 11 | CHAINE_ECHANGE_HORS x33, EXIGENCE_FOURNIE_MODIFIEE x15, EXIGENCE_ORPHELINE x5 | 0.9 | 0.2 | 0.1 | 453.3 |
| aida_s3 | codestral | 1/3 | 2 | 16370 | 0 | 0 | 0 | CHAINE_ECHANGE_HORS x11, CHAINE_COURTE x1 | 1.0 | 0.73 | - | 164.03 |
| aida_liens | codestral | 2/3 | 4.5 | 68300 | 2 | 1 | 0 | REF_INCONNUE x1 | 1.0 | 0.93 | 0.82 | 196.97 |

Échecs (anomalies restantes après la dernière correction) :
- drone_s2_provisoire / codestral / run 3 : CHAINE_ECHANGE_HORS x1
- ife_s3 / codestral / run 2 : CHAINE_ECHANGE_HORS x66 ; CHAINE_SANS_ECHANGE x2 ; ELEMENT_IMPORTE_MODIFIE x5
- ife_s3 / codestral / run 3 : CHAINE_ECHANGE_HORS x1 ; CHAINE_SANS_ECHANGE x2 ; ECHANGE_FONCTION_MERE x7 ; ELEMENT_IMPORTE_MODIFIE x5
- aida_s1 / codestral / run 1 : CHAINE_ECHANGE_HORS x2 ; FONCTION_ORPHELINE x4
- aida_s1 / codestral / run 3 : CHAINE_ECHANGE_HORS x4
- aida_s2 / codestral / run 2 : CHAINE_ECHANGE_HORS x33
- aida_s3 / codestral / run 2 : CHAINE_ECHANGE_HORS x3
- aida_s3 / codestral / run 3 : CHAINE_COURTE x1 ; CHAINE_ECHANGE_HORS x8
- aida_liens / codestral / run 2 : REF_INCONNUE x1
