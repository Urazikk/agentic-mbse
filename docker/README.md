# Agentic MBSE en web app (Docker)

Pour un déploiement chez l'industriel : l'application tourne dans un conteneur sur un serveur, les ingénieurs
l'ouvrent dans leur navigateur. Rien n'est installé sur leurs postes. C'est la même interface que l'application
de bureau (Atelier MBSE V2, dossier `studio/`), lancée en **mode serveur**.

## Démarrer en 3 commandes

```bash
cp docker/mbse.env.exemple docker/mbse.env
```

```bash
docker compose up -d --build
```

```bash
docker compose ps
```

Ouvrir `http://<serveur>:8080`. Sans LLM configuré, les **trois exemples enregistrés** (S1, S2, S3) se
déroulent de bout en bout sans clé ni réseau : proposition, relecture, accord, livrables.

## Réglages (`docker/mbse.env`)

| Variable | Rôle |
|---|---|
| `MBSE_HOTES` | Noms d'hôte et port vus par les navigateurs, séparés par des virgules (`mbse.intranet:8080`). Une requête vers un autre nom est refusée (protection DNS rebinding). Vide : tout nom accepté. |
| `MBSE_UTILISATEUR`, `MBSE_MOT_DE_PASSE` | Authentification HTTP Basic de toute l'application, sauf `/api/health`. Facultative si un proxy ou le SSO protège déjà l'accès. |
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
docker build --secret id=ca,src=autorite-entreprise.pem -t agentic-mbse .
```

Le certificat est un secret BuildKit : il n'est pas copié dans l'image. Sans accès à Internet, construire l'image
ailleurs puis la transférer (`docker save agentic-mbse | gzip > agentic-mbse.tar.gz`, puis `docker load`).

## Ce que le conteneur fait et ne fait pas

- Moteur identique à l'application de bureau : LangGraph, contrôles SF3, accord humain obligatoire avant tout
  export, écriture sur une copie du modèle Capella, livrables à télécharger (Word, Markdown, JSON, image, zip du
  modèle Capella).
- Données (analyses, historique, exports) dans le volume `mbse-donnees` (`/donnees`), utilisateur sans droits
  (uid 10001). Sauvegarder ce volume suffit pour tout conserver.
- **Capella n'est pas dans l'image** : la copie produite est téléchargée en zip puis importée par l'ingénieur dans
  son Capella. La validation par `capellac` reste celle de l'application de bureau.
- Un seul moteur par conteneur : les analyses de tous les utilisateurs passent l'une après l'autre et l'historique
  est commun. Adapté à une équipe pour un pilote, pas à un service multi-équipes.
- Pas de dictée vocale (Voxtral de Mistral : elle ferait sortir la voix du réseau).

## Vérifié le 03/12/2026

- Image `python:3.12-slim`, 980 Mo, construite derrière un proxy TLS avec `--secret id=ca`.
- Conteneur : état `healthy`, `/api/config` refusé sans identifiants (401), accepté avec.
- Trois exemples enregistrés de bout en bout par l'API HTTP : 3 exportés en 9 s.
- Analyse réelle S2 (5 exigences de drone) avec une API compatible OpenAI imposée par l'environnement
  (Gemini 3.5 Flash-Lite pour l'essai) : proposition en 34 s, 0 anomalie, accord, export complet en 52 s,
  4 appels, 15 000 tokens.
- Interface ouverte dans Chromium avec authentification : réglages verrouillés affichés, aucune erreur console.

Tests automatiques : `tests/test_studio_serveur.py` (mode serveur, hôtes, authentification, LLM imposé,
trois démos).
