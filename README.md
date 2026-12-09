# GOLD FX

Application web d'édition et de génération de médias assistée par IA :

- upload d'images et de vidéos (glisser-déposer) ;
- annotation : formes, lignes, texte, dessin, objets 3D, calques et chronologie ;
- export annoté en PNG ou en MP4 ;
- **Atelier** en trois colonnes sur le modèle de Stable Diffusion WebUI : outils, prompt et
  paramètres ; canevas ; sorties et historique ;
- génération **Kling AI** : texte vers image, texte vers vidéo, image vers vidéo, Omni-Video ;
- **Workflow** : graphe de nœuds sur le modèle de ComfyUI, enregistré par utilisateur ;
- envoi à un service de traitement externe.

Version 2 : refonte complète de l'application Flask d'origine. La correspondance fonctionnalité
par fonctionnalité et la reprise des comptes sont décrites dans
[docs/MIGRATION.md](docs/MIGRATION.md).

## Stack

| Couche | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 et Alembic, Pydantic 2, Argon2id, httpx |
| Frontend | React 19, TypeScript strict, Vite, TanStack Query, Zustand, React Flow, CSS Modules |
| Données | PostgreSQL 16 (SQLite en développement et en test), fichiers sur volume |
| Exploitation | images Docker multi-étapes non-root, nginx, Docker Compose, GitHub Actions |
| Qualité | ruff, mypy strict, pytest ; eslint, tsc, vitest ; Playwright ; pre-commit |

## Installation avec Docker (recommandée)

Seul prérequis : [Docker Desktop](https://www.docker.com/products/docker-desktop/) sous Windows
ou macOS, Docker Engine et Compose sous Linux. Il n'y a rien d'autre à installer sur le poste :
ni Python, ni Node, ni `make`. Le frontend est compilé et la base PostgreSQL est créée dans
les conteneurs.

Les commandes ci-dessous fonctionnent telles quelles dans PowerShell, cmd et bash, depuis la
racine du dépôt. Les cibles `make` indiquées entre parenthèses n'en sont que des raccourcis
(Linux et macOS).

### 1. Configurer

```bash
cp .env.example .env                 # PowerShell : Copy-Item .env.example .env
```

Dans `.env`, renseigner au minimum :

| Variable | Valeur |
|---|---|
| `POSTGRES_PASSWORD` | mot de passe de la base (sinon Compose refuse de démarrer) |
| `GOLDFX_SECRET_KEY` | 32 caractères aléatoires au minimum (sinon l'API refuse de démarrer) |
| `GOLDFX_KLING_ACCESS_KEY`, `GOLDFX_KLING_SECRET_KEY` | facultatif : sans ces clés, la génération Kling est indisponible |

Pour générer une valeur aléatoire sans rien installer :

```bash
docker run --rm python:3.12-slim-bookworm python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Les autres variables sont décrites dans [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

### 2. Démarrer

```bash
docker compose up -d --build         # (make up)
```

Le premier lancement prend quelques minutes (construction des images). L'application répond
ensuite sur http://localhost:8080. Les tables sont créées automatiquement au démarrage de
l'API.

### 3. Reprendre les comptes de la version 1 (facultatif)

Une fois l'application démarrée, avec le chemin **absolu** du `users.json` de la version 1 :

```bash
docker compose run --rm -v "/chemin/absolu/users.json:/tmp/users.json:ro" api goldfx import-users /tmp/users.json
# (make import-users FILE=chemin/users.json)
```

Sous Windows, le chemin s'écrit `C:\...\users.json`. Les utilisateurs gardent leur mot de passe.

### Commandes courantes

| Action | Commande |
|---|---|
| état des conteneurs | `docker compose ps` |
| suivre les journaux | `docker compose logs -f --tail=100` (`make logs`) |
| arrêter | `docker compose down` (`make down`) |
| mettre à jour après un `git pull` | `docker compose up -d --build` |
| tout effacer, base et médias compris | `docker compose down -v` |

### Développer dans Docker

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build      # (make up-dev)
```

| Service | Adresse |
|---|---|
| application | http://localhost:8080 |
| API en rechargement à chaud, documentation | http://localhost:8000/api/docs |
| emails du formulaire de contact (Mailpit) | http://localhost:8025 |
| PostgreSQL, pour un outil SQL | `localhost:5432` |

Le code de l'API est monté dans le conteneur : une modification de `backend/src` est prise en
compte immédiatement. Le frontend, lui, est compilé dans l'image : après une modification de
`frontend/`, reconstruire le conteneur `web` :

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build web
```

### Dépannage

| Symptôme | Solution |
|---|---|
| `required variable POSTGRES_PASSWORD is missing a value` | renseigner `POSTGRES_PASSWORD` dans `.env` |
| erreur 502 sur http://localhost:8080 après un redémarrage de l'API | `docker compose restart web` |
| `relation "users" does not exist` à l'import des comptes | démarrer d'abord l'application (étape 2) |
| `make` introuvable (Windows) | utiliser les commandes `docker compose` ci-dessus |

## Installation sur le poste (sans Docker)

Réservée au développement de l'interface (rechargement instantané du frontend) et aux
contrôles de qualité. Prérequis : [uv](https://docs.astral.sh/uv/), Node 22, ffmpeg et `make`
(Linux, macOS, ou Git Bash et WSL sous Windows : le `Makefile` utilise bash).

```bash
make install
make dev-api      # API sur :8000 (SQLite, rechargement à chaud), documentation sur /api/docs
make dev-web      # frontend sur :5173, /api relayé vers :8000
```

Sous Windows, un antivirus qui inspecte le HTTPS (Norton, Avast...) peut faire échouer `uv`
(`invalid peer certificate: UnknownIssuer`) ou faire planter Python au démarrage
(`OPENSSL_Applink`) : dans le terminal, définir `UV_NATIVE_TLS=1` et supprimer la variable
`SSLKEYLOGFILE`.

### Commandes de développement

```bash
make help         # liste complète
make check        # lint, typage et tests (backend et frontend)
make e2e          # parcours de bout en bout dans Chromium
make openapi      # régénère le contrat OpenAPI et les types TypeScript
```

## Organisation du dépôt

```
backend/             API FastAPI : domaine, application, infrastructure, api
frontend/            SPA React : app, pages, features (atelier, workflow, editor...), shared
e2e/                 tests de bout en bout (Playwright) et faux serveur Kling
docs/                documentation (voir l'index ci-dessous)
compose.yaml         stack de production (db, api, web)
compose.dev.yaml     surcouche de développement
.github/workflows/   intégration continue
```

## Documentation

L'index complet est dans [docs/README.md](docs/README.md).

| Pour | Lire |
|---|---|
| utiliser l'application | [Guide utilisateur](docs/GUIDE_UTILISATEUR.md) |
| développer | [Guide développeur](docs/GUIDE_DEVELOPPEUR.md), [Architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [CONTRIBUTING](CONTRIBUTING.md) |
| déployer et exploiter | [Exploitation](docs/EXPLOITATION.md), [Configuration](docs/CONFIGURATION.md), [Sécurité](docs/SECURITE.md) |
| suivre l'évolution | [CHANGELOG](CHANGELOG.md), [Feuille de route IA](docs/ROADMAP_IA.md), [décisions d'architecture](docs/adr/) |
