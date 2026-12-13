# Atelier MBSE V2 — version Docker 2.4

Image Linux amd64 `atelier-mbse-v2:2.4.0` : le moteur V2 et son interface web, sans Python à installer sur le poste. Visée : **Windows 10/11 x64 avec Docker Desktop en mode conteneurs Linux** (WSL 2).
La version Docker est testée en conteneur Linux amd64 sur Mac Apple Silicon (émulation).
Le double-clic du lanceur sur un vrai poste Windows reste à confirmer ; les résultats CI sont indiqués séparément.

## Pour le professeur qui dispose déjà de Docker

1. Extraire entièrement le ZIP reçu dans un dossier.
2. Double-cliquer **Demarrer-Atelier-MBSE-Docker.cmd**.
3. Choisir **Explorer l’exemple** pour essayer sans clé API.

Le lanceur vérifie l’empreinte du fichier, charge l’image du paquet même si une ancienne V2 existe,
puis ouvre l’application quand elle est prête. Aucun Git, Python, compte de registre ou compilation n’est nécessaire.
Conserver le ZIP extrait pour les prochains démarrages.

### Mettre à jour depuis une version précédente (2.3 ou antérieure)

1. Arrêter l'ancienne version avec **son** `Arreter-Atelier-MBSE-Docker.cmd` (ou `arreter-docker.sh`). Ne rien supprimer :
   ni `-v`, ni `docker volume rm`.
2. Télécharger le paquet de la [release 2.4](https://github.com/Urazikk/agentic-mbse/releases/tag/v2.4.0) et
   l'extraire **dans un autre dossier**, en conservant l'ancien comme solution de secours.
3. Double-cliquer le nouveau `Demarrer-Atelier-MBSE-Docker.cmd` : il vérifie l'empreinte, charge l'image
   `atelier-mbse-v2:2.4.0` et recrée le service. Le volume `atelier-mbse-v2-data` est le même : historique,
   analyses et clé API saisie dans Réglages sont retrouvés. L'ancienne image reste disponible sur le disque.

## Ce qui marche, ce qui ne marche pas

| Fonction | Docker |
|---|---|
| Démo hors ligne (S1, S2 et S3 enregistrés, sans clé API) | oui |
| Besoin réel via l'API de **votre** fournisseur LLM (clé saisie dans Réglages) | oui |
| Pause humaine, accord ou refus, historique des analyses | oui |
| Livrables : modèle Capella en ZIP, Word, Markdown, image PNG, état JSON | oui (export par capellambse) |
| Rapport d'usage pour l'équipe | oui |
| Vérification du modèle par Capella, ouverture dans Capella | **non** : pas de Capella dans le conteneur |

Pour vérifier le modèle : télécharger l'archive ZIP, l'importer dans Capella 7.0 sur le poste
(File > Import > Existing Projects into Workspace > Select archive file), puis valider le modèle.
Capella 7.0.1 ou plus récent affiche « Wrong model version detected » : c'est attendu (modèle enregistré en 7.0.0, pour rester ouvrable dans Capella 7.0.0). Clic droit sur le projet, Migration > Migrate Project toward current version, puis ouvrir le `.aird`.
L'interface l'indique (`capabilities.capella_native = false`) et l'API répond 409 `capella_unavailable_docker`.

## Prérequis

- Docker Desktop installé et démarré (« Engine running »), mode **Linux containers**. Les scripts ne l'installent
  pas et ne changent aucun réglage du poste.
- Port `18742` libre sur le poste (modifiable, voir plus bas).

## Démarrer et arrêter

**Windows** : double-cliquer `Demarrer-Atelier-MBSE-Docker.cmd`. Le script vérifie Docker, lance
`docker compose up -d`, attend que le moteur soit prêt (3 minutes au plus) puis ouvre
<http://127.0.0.1:18742/>. Pour arrêter : `Arreter-Atelier-MBSE-Docker.cmd` (`docker compose down`, **sans** `-v` :
les données restent).

**macOS / Linux** : `sh demarrer-docker.sh` et `sh arreter-docker.sh`.

Les scripts choisissent le bon fichier :

- dans le **dépôt** (`V2/docker/`, avec `Dockerfile` et `compose.yaml` deux dossiers au-dessus) : l'image est
  construite depuis les sources (`docker compose up --build -d`) ;
- dans le **paquet extrait** : `compose.dist.yaml`, sans construction (`--no-build`) ; l’empreinte est vérifiée et `docker load -i atelier-mbse-v2-image.tar.gz` recharge
  systématiquement la version du paquet, puis Compose recrée le conteneur si l’image a changé, en conservant ses données.
  Si cette version tourne déjà, elle reste en service : ouvrir le raccourci ne coupe pas une analyse.

À la main, depuis le paquet extrait :

```
docker load -i atelier-mbse-v2-image.tar.gz
docker compose -f compose.dist.yaml up -d --no-build
docker compose -f compose.dist.yaml down
```

Depuis le dépôt : `docker compose up --build -d` puis `docker compose down`.

Avant de charger l'image, vérifier le paquet : `certutil -hashfile atelier-mbse-v2-image.tar.gz SHA256` (Windows)
ou `shasum -a 256 -c SHA256SUMS.txt` (macOS, Linux), à comparer à `SHA256SUMS.txt`.

## Données, clés et sécurité

- Analyses, réglages et clé API vivent dans le volume Docker nommé **`atelier-mbse-v2-data`** (`/data` dans le
  conteneur), distinct de l'application V2 de bureau et de la V1. `down` le garde ; seul
  `docker volume rm atelier-mbse-v2-data` (ou `down -v`) efface tout.
- L'image ne contient ni clé, ni `.env`, ni workspace Capella, ni donnée d'analyse. Les scripts posent
  `COMPOSE_DISABLE_ENV_FILE=1` : aucun fichier `.env` n'est lu.
- Le port n'est publié que sur `127.0.0.1` du poste : l'interface n'est pas joignable depuis le réseau. Le serveur
  n'accepte que les en-têtes `Host`/`Origin` `127.0.0.1:18742` et `localhost:18742` et garde son jeton CSRF.
- Conteneur non root (uid 10001), système de fichiers en lecture seule (`/tmp` en mémoire), toutes les capacités
  Linux retirées, `no-new-privileges`. Seul appel sortant : le LLM choisi dans Réglages.

## Autre port

Si `18742` est occupé : `set ATELIER_MBSE_PORT=18743` (Windows) ou `export ATELIER_MBSE_PORT=18743`, puis relancer
le script. Le serveur n'accepte alors que ce port (le même nombre doit servir au démarrage et à l'arrêt).

## Smoke (équipe)

`python smoke_docker.py` (paquet : `--compose compose.dist.yaml`, dépôt : depuis la racine
`python V2/docker/smoke_docker.py`) lance un projet compose séparé, sur un port libre et un volume jetable :
santé, refus Host/Origin/CSRF externes, démo, accord, export, téléchargement des livrables, refus Capella 409,
rapport d'usage, arrêt sans `-v` puis redémarrage et historique retrouvé. Il n'efface jamais
`atelier-mbse-v2-data`.

## Limites connues

- Sur Mac Apple Silicon, l'image amd64 tourne en émulation : plus lente, utile pour les essais seulement.
- Diagrammes natifs Capella ([SAB] et [SDFB]) écrits dans la copie, comme dans l'application de bureau ; libellés
  peu lisibles avec le thème sombre de Capella (réserve D5). Pas d'import direct.
- Ollama sur le poste n'est pas joignable depuis le conteneur par `localhost` : non pris en charge en Docker.

## Construire un paquet (équipe)

Après commit et vérification de l’interface : `ATELIER_MBSE_REVISION=$(git rev-parse HEAD) docker compose build`.
Puis `python V2/docker/paquet_docker.py --sortie build/docker-livraison-unique`.
Le constructeur refuse une image autre que linux/amd64, un code suivi modifié ou une révision d’image différente
du commit. `manifest.json` indique le commit et l’identifiant d’image ; SHA256SUMS.txt couvre les fichiers.

Références : [Docker Desktop Windows](https://docs.docker.com/desktop/setup/install/windows-install/) et
[publication locale des ports](https://docs.docker.com/engine/network/port-publishing/).
