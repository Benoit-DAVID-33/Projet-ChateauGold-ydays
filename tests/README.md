# Tests — GOLD FX / Château Gold

Tous les tests sont dans ce dossier. Ils sont écrits avec **pytest**, et les tests E2E utilisent **Playwright**.

```
tests/
├── conftest.py              # fixtures partagées (données isolées, client connecté, pont vers l'API externe)
├── requirements-test.txt    # dépendances de test
├── unit/                    # fonctions isolées, aucun réseau
│   ├── test_app_helpers.py      # allowed_file, is_image/is_video, load/save_users, login_required
│   ├── test_kling_api.py        # JWT, construction des requêtes et payloads Kling (requests simulé)
│   └── test_external_api.py     # routes /process-query et /process-video
├── integration/             # routes Flask + fichiers + services branchés ensemble
│   ├── test_auth_flow.py        # inscription, connexion, déconnexion, users.json
│   ├── test_pages.py            # pages protégées et rendu des templates
│   ├── test_media.py            # upload, lecture, suppression, conversion WebM→MP4
│   ├── test_external_api_proxy.py  # app.py ↔ external_api.py (sans lancer le port 5001)
│   ├── test_kling_routes.py     # routes /kling/* (Kling simulé, aucun crédit consommé)
│   └── test_contact.py          # formulaire de contact (Flask-Mail simulé)
└── e2e/                     # vrai serveur et vrai navigateur (Chromium)
    ├── conftest.py              # démarre l'appli sur un port libre avec des données temporaires
    └── test_user_journeys.py    # connexion, inscription, navigation, upload d'image, déconnexion
```

Les tests **n'écrivent jamais dans `backend/data/`** : chaque test travaille dans un dossier temporaire.

## Installation (une seule fois)

Depuis la racine du projet, avec l'environnement virtuel activé :

```bash
pip install -r tests/requirements-test.txt
python -m playwright install chromium
```

## Lancer les tests

```bash
pytest                       # tout
pytest tests/unit            # unitaires seulement
pytest tests/integration     # intégration seulement
pytest tests/e2e             # E2E seulement
pytest -m "not e2e"          # tout sauf E2E (rapide, ne demande pas de navigateur)
pytest --cov=backend --cov-report=term-missing   # avec la couverture de code
pytest tests/e2e --headed --slowmo 500           # E2E avec le navigateur visible
```

## Bugs connus documentés par les tests

Ces tests sont marqués `xfail(strict=True)` : ils échouent tant que le bug existe. Quand le bug est corrigé, le test passe et pytest le signale : il faut alors retirer le marqueur `xfail`.

| Test | Bug |
| --- | --- |
| `test_auth_flow.py::test_login_next_param_does_not_redirect_to_external_site` | Redirection ouverte : `/login?next=https://site-externe` redirige hors du site après la connexion. |
| `test_media.py::test_delete_requires_login` | `POST /delete/<fichier>` supprime un fichier sans être connecté (même problème pour `/send-to-api` et `/api/convert-webm-to-mp4`). |
| `test_media.py::test_convert_returns_mp4_when_ffmpeg_succeeds` | Sous Windows, la conversion WebM→MP4 renvoie toujours 500 : le MP4 est supprimé dans le `finally` alors que `send_file` l'a encore ouvert (WinError 32). Sous Linux (Docker, Render), la conversion fonctionne. |

Autre comportement documenté : `test_send_query_with_existing_media_uses_process_video` montre que `/send-query-to-api` avec un média renvoie 500, parce que l'API de démo renvoie un fichier et non du JSON.

## Rapport d'exécution — 09/12/2026

Environnement : Windows 11, Python 3.12.10, pytest 9.2.0, Chromium (Playwright).

```
collected 156 items
tests\e2e\test_user_journeys.py ..........
tests\integration\test_auth_flow.py ..............x
tests\integration\test_contact.py ......
tests\integration\test_external_api_proxy.py ...........
tests\integration\test_kling_routes.py ..................
tests\integration\test_media.py .................x..x
tests\integration\test_pages.py ...................
tests\unit\test_app_helpers.py ..........................
tests\unit\test_external_api.py .........
tests\unit\test_kling_api.py .....................
153 passed, 3 xfailed in 13.59s
```

**Comment lire ce résultat** : `.` = test réussi, `x` = échec attendu (bug connu, voir le tableau ci-dessus), `F` = échec inattendu, `E` = erreur dans la préparation du test. Il n'y a ici aucun `F` ni aucun `E`.

| Catégorie | Tests | Résultat |
| --- | --- | --- |
| Unitaires | 56 | 56 réussis |
| Intégration | 90 | 87 réussis, 3 bugs connus |
| E2E | 10 | 10 réussis |
| **Total** | **156** | **153 réussis, 3 bugs connus** |

Couverture du code : `app.py` 93 %, `external_api.py` 97 %, `kling_api.py` 96 %.

**Conclusion** : sur tout ce qui est testé, l'application se comporte comme attendu. Les connexions, l'upload, les pages, les routes Kling et l'API externe fonctionnent. Trois bugs restent à corriger par l'équipe de développement :

1. **Sécurité : redirection ouverte.** Après la connexion, `/login?next=https://site-externe` envoie l'utilisateur vers un site extérieur, ce qui peut servir au phishing.
2. **Sécurité : suppression sans authentification.** `POST /delete/<fichier>` supprime un fichier sans être connecté.
3. **Windows : conversion WebM → MP4.** Elle renvoie toujours une erreur 500. Les déploiements sous Linux (Docker, Render) ne sont pas concernés.

Quand un de ces bugs sera corrigé, son test passera et pytest l'affichera en échec `XPASS(strict)`. Il faudra alors retirer le marqueur `xfail` de ce test.
