# Agentic MBSE en web app (Docker)

Pour un déploiement chez l'industriel : l'application tourne dans un conteneur sur un serveur, les ingénieurs
l'ouvrent dans leur navigateur. Rien n'est installé sur leurs postes. C'est **la même image** que la version Docker
du poste de travail (`compose.yaml`, paquet `V2/docker/`, Hugo), lancée en **mode serveur** par
`compose.serveur.yaml` : accès depuis le réseau, identifiants, LLM interne imposé.

| | Docker sur le poste (`compose.yaml`, `V2/docker/`) | Web app sur un serveur (`compose.serveur.yaml`) |
|---|---|---|
| Accès | ce poste seulement (`127.0.0.1:18742`) | le réseau (`http://<serveur>:8080`) |
| Authentification | aucune (poste personnel) | HTTP Basic, ou proxy/SSO en amont |
| LLM | clé saisie dans Réglages | LLM interne imposé, réglages verrouillés |
| Pour qui | essai, professeur, poste isolé | équipe chez Thales, sans rien installer sur les postes |

Hébergement de la web app : HTTPS, proxy inverse, SSO et sauvegarde du volume sont à la charge de Thales. Le conteneur
sert du HTTP simple : **en HTTP Basic sans HTTPS devant lui, le mot de passe circule en clair sur le réseau.**

## Installer le paquet prêt à l'emploi (recommandé)

Télécharger `Atelier-MBSE-Serveur-Docker-linux-amd64.zip` depuis la
[version 2.3](https://github.com/Urazikk/agentic-mbse/releases/tag/v2.3.0-preview.1), l'extraire sur le serveur,
puis suivre son `LISEZMOI.md` : `sha256sum -c SHA256SUMS.txt`, `./demarrer-serveur.sh` (crée `mbse.env` et s'arrête
tant qu'il n'a pas d'identifiants), adapter `mbse.env`, relancer. Aucun Git, Python ni registre : l'image est dans le paquet. `smoke_serveur.py` vérifie l'installation
(identifiants, hôtes, trois exemples jusqu'à l'export). Le paquet est construit et vérifié par le workflow
`studio-docker.yml` (`python V2/docker/paquet_docker.py --serveur`).

## Ou construire depuis le dépôt (3 commandes)

```bash
cp docker/mbse.env.exemple docker/mbse.env
```

Renseigner `MBSE_UTILISATEUR` et `MBSE_MOT_DE_PASSE` dans `docker/mbse.env` (sinon le conteneur refuse de démarrer),
puis :

```bash
docker compose -f compose.serveur.yaml up -d --build
```

```bash
docker compose -f compose.serveur.yaml ps
```

Ouvrir `http://<serveur>:8080`. Sans LLM configuré, les **trois exemples enregistrés** (S1, S2, S3) se
déroulent de bout en bout sans clé ni réseau : proposition, relecture, accord, livrables.

## Réglages (`docker/mbse.env`)

| Variable | Rôle |
|---|---|
| `MBSE_PORT` | Port publié sur le serveur (8080 par défaut), variable de l'hôte ou du `.env` de compose. |
| `MBSE_HOTES` | Noms d'hôte et port vus par les navigateurs, séparés par des virgules (`mbse.intranet:8080`). Une requête vers un autre nom est refusée (protection DNS rebinding). Vide : tout nom accepté. |
| `MBSE_UTILISATEUR`, `MBSE_MOT_DE_PASSE` | Authentification HTTP Basic de toute l'application, sauf `/api/health`. Obligatoire : sans elle, le serveur refuse de démarrer. |
| `MBSE_AUTH_AMONT` | `1` seulement si un proxy ou le SSO de l'entreprise contrôle déjà l'accès : démarrage sans identifiants, avec un avertissement dans le journal. |
| `MBSE_LLM_URL` | API du LLM interne, compatible OpenAI (Chat Completions, réponses JSON), par exemple `https://llm.intranet/v1`. HTTPS obligatoire hors du conteneur. |
| `MBSE_LLM_MODELE` | Nom du modèle sur cette API. |
| `MBSE_LLM_CLE` ou `MBSE_LLM_CLE_FICHIER` | Clé de l'API, facultative (passerelle sans clé). Préférer le fichier (secret Docker). Jamais renvoyée à l'interface ni écrite dans le volume. |
| `MBSE_LLM_NOM` | Libellé affiché (défaut : « LLM interne »). |
| `MBSE_REGLAGES_VERROUILLES` | `1` par défaut avec `MBSE_LLM_URL` : l'interface ne propose que la démo et ce LLM, aucun texte ne peut partir vers un autre service. |
| `SSL_CERT_FILE` | Autorité de certification interne, montée dans le conteneur, si le LLM utilise un certificat de l'entreprise. |

Le LLM imposé se vérifie dans **Réglages > Tester la connexion** : un petit appel sans donnée métier.

## Construire derrière un proxy d'entreprise

Si le proxy inspecte le HTTPS, `pip` doit connaître son autorité pendant la construction seulement :

```bash
docker build --secret id=ca,src=autorite-entreprise.pem -t atelier-mbse-v2:docker-preview .
```

```bash
docker compose -f compose.serveur.yaml up -d
```

Le certificat est un secret BuildKit : il n'est pas copié dans l'image. Sans accès à Internet, construire l'image
ailleurs puis la transférer (`docker save atelier-mbse-v2:docker-preview | gzip > atelier.tar.gz`, puis `docker load`).

## Ce que le conteneur fait et ne fait pas

- Moteur identique à l'application de bureau : LangGraph, contrôles SF3, accord humain obligatoire avant tout
  export, écriture sur une copie du modèle Capella, livrables à télécharger (Word, Markdown, JSON, image, zip du
  modèle Capella).
- Données (analyses, historique, exports) dans le volume `atelier-mbse-serveur-data` (`/data`), utilisateur sans
  droits (uid 10001), système de fichiers en lecture seule, aucune capacité Linux (durcissement de l'image de Hugo).
  Sauvegarder ce volume suffit pour tout conserver.
- **Capella n'est pas dans l'image** : la copie produite est téléchargée en zip puis importée par l'ingénieur dans
  son Capella. La validation par `capellac` reste celle de l'application de bureau.
- Un seul moteur par conteneur : les analyses de tous les utilisateurs passent l'une après l'autre et l'historique
  est commun. Adapté à une équipe pour un pilote, pas à un service multi-équipes.
- Réglages verrouillés (`MBSE_REGLAGES_VERROUILLES=1`, défaut avec `MBSE_LLM_URL`) : les consignes des agents sont
  figées aussi (`/sa ajoute`, `/sa reinitialiser` refusés, consultation permise) ; sur un serveur partagé, une
  consigne ajoutée changerait les analyses de tous. Au démarrage, le journal du conteneur avertit si `MBSE_HOTES` est
  vide avec `MBSE_AUTH_AMONT=1` (protection laissée au proxy ou au SSO) ; sans identifiants ni `MBSE_AUTH_AMONT=1`,
  il refuse de démarrer.
- Pas de dictée vocale (Voxtral de Mistral : elle ferait sortir la voix du réseau).

## Vérifié le 03/12/2026 (première image) et le 04/12/2026 (image commune)

- 03/12 : image `python:3.12-slim`, 980 Mo, construite derrière un proxy TLS avec `--secret id=ca`.
- Conteneur : état `healthy`, `/api/config` refusé sans identifiants (401), accepté avec.
- Trois exemples enregistrés de bout en bout par l'API HTTP : 3 exportés en 9 s.
- Analyse réelle S2 (5 exigences de drone) avec une API compatible OpenAI imposée par l'environnement
  (Gemini 3.5 Flash-Lite pour l'essai) : proposition en 34 s, 0 anomalie, accord, export complet en 52 s,
  4 appels, 15 000 tokens.
- Interface ouverte dans Chromium avec authentification : réglages verrouillés affichés, aucune erreur console.

Tests automatiques : `tests/test_studio_serveur.py` (mode serveur, hôtes, authentification, LLM imposé,
trois démos) et `tests/test_studio_docker.py` (mode Docker du poste).
