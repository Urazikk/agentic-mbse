# Atelier MBSE : web app sur un serveur (paquet Docker)

Pour un déploiement en entreprise : l'application tourne dans un conteneur sur un serveur Linux, les ingénieurs
l'ouvrent dans leur navigateur. Rien n'est installé sur leurs postes. Aucun Git, Python ni registre d'images n'est
nécessaire : l'image est dans ce paquet.

## Prérequis

- Serveur Linux x86-64 avec Docker Engine et le greffon `docker compose` (v2).
- Un port libre (8080 par défaut, variable `MBSE_PORT`).
- Pour de vraies analyses : un LLM interne compatible OpenAI (Chat Completions, réponses JSON). Sans lui, seuls les
  trois exemples enregistrés (S1, S2, S3) sont disponibles, sans clé ni réseau.

## Installer

1. Extraire tout le paquet dans un dossier du serveur.
2. Vérifier les empreintes : `sha256sum -c SHA256SUMS.txt`.
3. Lancer `./demarrer-serveur.sh`. Au premier lancement, `mbse.env` est créé depuis `mbse.env.exemple`.
4. Adapter `mbse.env` (tableau ci-dessous), puis relancer `./demarrer-serveur.sh`.
5. Ouvrir `http://<nom du serveur>:8080` depuis un poste.

Arrêter : `./arreter-serveur.sh` (les données restent dans le volume `atelier-mbse-serveur-data`).
Mettre à jour : extraire le nouveau paquet à côté, y recopier `mbse.env`, relancer `./demarrer-serveur.sh`.

## Réglages (`mbse.env`)

| Variable | Rôle |
|---|---|
| `MBSE_HOTES` | Noms d'hôte et port vus par les navigateurs, séparés par des virgules (`mbse.intranet:8080`). Une requête vers un autre nom est refusée. Par défaut : le serveur lui-même seulement. |
| `MBSE_UTILISATEUR`, `MBSE_MOT_DE_PASSE` | Identifiants HTTP Basic de toute l'application. Facultatifs si un proxy ou le SSO protège déjà l'accès. |
| `MBSE_LLM_URL` | API du LLM interne, par exemple `https://llm.intranet/v1`. HTTPS obligatoire hors du serveur. |
| `MBSE_LLM_MODELE` | Nom du modèle sur cette API. |
| `MBSE_LLM_CLE` ou `MBSE_LLM_CLE_FICHIER` | Clé de l'API, facultative. Jamais renvoyée à l'interface ni écrite dans le volume. |
| `MBSE_LLM_NOM` | Libellé affiché (défaut : « LLM interne »). |
| `MBSE_REGLAGES_VERROUILLES` | `1` par défaut : l'interface ne propose que les exemples et ce LLM, aucun texte ne part ailleurs. |

Le LLM se vérifie dans **Réglages > Tester la connexion** (petit appel sans donnée métier).

Autorité de certification interne pour le HTTPS du LLM : monter le fichier dans le conteneur et le désigner, par un
fichier `compose.override.yaml` à côté du paquet, puis lancer avec
`docker compose -f compose.serveur.dist.yaml -f compose.override.yaml up -d --no-build` :

```yaml
services:
  atelier:
    volumes:
      - ./autorite-interne.pem:/certs/autorite-interne.pem:ro
    environment:
      SSL_CERT_FILE: /certs/autorite-interne.pem
```

## Ce que fait la web app, et ses limites

- Même moteur que l'application de bureau : propositions des agents, contrôles automatiques, accord humain
  obligatoire avant tout export, écriture sur une copie du modèle, livrables à télécharger (modèle Capella en ZIP,
  spécification Word et Markdown, schéma, état JSON).
- Capella n'est pas dans le conteneur : l'ingénieur importe le ZIP dans son Capella 7.0 (File > Import > Existing
  Projects into Workspace > Select archive file) et l'y valide.
- Conteneur durci : sans root (uid 10001), système de fichiers en lecture seule, aucune capacité Linux.
- Un moteur par conteneur : les analyses passent l'une après l'autre et l'historique est commun à tous les
  utilisateurs. Adapté à un pilote d'équipe.
