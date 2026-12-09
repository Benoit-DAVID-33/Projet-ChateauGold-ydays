# Brancher un front séparé (Angular, appli mobile) sur le backend

Le backend FastAPI expose une **API JSON** complète sous `/api`. Un front séparé
(Angular, React, Vue, appli Capacitor iOS/Android) s'y branche sans rien modifier côté
serveur. Les pages Jinja existantes continuent de fonctionner en parallèle.

## 1. Le contrat d'API

| Ressource | Où |
| --- | --- |
| Documentation interactive | `http://localhost:5000/api/docs` |
| Contrat OpenAPI (serveur lancé) | `http://localhost:5000/api/openapi.json` |
| Contrat OpenAPI (fichier, sans serveur) | `backend/docs/openapi.json` |

Le fichier `docs/openapi.json` est régénéré par `python scripts/export_openapi.py` ;
un test vérifie qu'il correspond toujours aux routes. Chaque opération a un nom stable
(`login`, `upload_video`, `create_edit_job`, `edit_job_status`…), ce qui donne des méthodes lisibles dans
un client généré, par exemple :

```bash
npx openapi-typescript ../backend/docs/openapi.json -o src/app/api/schema.d.ts
```

Les pages HTML (`/`, `/studio`, `/login`…) ne figurent pas dans le contrat : il ne
décrit que le JSON.

## 2. Connexion

| Appel | Corps | Réponse |
| --- | --- | --- |
| `POST /api/auth/register` | `{username, email, password}` | `201` + jeton + profil |
| `POST /api/auth/login` | `{username, password}` | `200` + jeton + profil |
| `GET /api/auth/me` | — | profil `{username, email, is_admin}` |
| `POST /api/auth/logout` | — | `204` (ferme la session cookie) |

Réponse de connexion :

```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 604800,
  "user": {"username": "romain", "email": "romain@example.com", "is_admin": false}
}
```

Ensuite, **chaque appel** envoie l'en-tête `Authorization: Bearer <access_token>`
(un intercepteur HTTP côté front suffit). Toutes les routes protégées l'acceptent, y
compris celles qui existaient avant (`/api/video-edits`, `/api/prompt`…).

- Jeton expiré ou invalide : réponse `401` avec `WWW-Authenticate: Bearer`. Le front
  renvoie alors vers son écran de connexion.
- Déconnexion : le front efface le jeton (il n'est stocké nulle part côté serveur).
- Changer `SECRET_KEY` invalide tous les jetons émis.

## 3. Format des erreurs

Toutes les erreurs ont la même forme, quel que soit le code HTTP :

```json
{"error": "Identifiants incorrects", "message": "Identifiants incorrects", "detail": "..."}
```

`message` est une phrase en français, prête à afficher à l'utilisateur. Pour une
erreur de validation (`422`), `message` vaut par exemple `"email : String should match
pattern…"` et `detail` contient la liste complète des champs en défaut.

## 4. Médias

| Appel | Rôle |
| --- | --- |
| `GET /api/videos` | liste (`items`, du plus récent au plus ancien) |
| `POST /api/videos` | import, multipart avec le champ `file` → `201 {filename, url, size_mb}` |
| `DELETE /api/videos/{filename}` | suppression → `204` |
| `GET` / `POST /api/images`, `DELETE /api/images/{filename}` | idem pour les images |
| `GET /videos/{filename}`, `GET /images/{filename}` | lecture du fichier (balise `<video>`) |

Un nom déjà pris n'écrase rien : `plan.mp4` devient `plan-1.mp4`. Taille maximale :
`MAX_UPLOAD_MB` (500 Mo par défaut), réponse `413` au-delà.

## 5. Développement local

Lancer le backend (port 5000), puis le front sur son propre serveur de développement.

**Option A : passer par un proxy** (recommandé, aucun réglage CORS). Le serveur de
développement du front relaie `/api`, `/videos` et `/images` vers le backend. Avec
Angular, fichier `proxy.conf.json` :

```json
{
  "/api": {"target": "http://localhost:5000", "secure": false},
  "/videos": {"target": "http://localhost:5000", "secure": false},
  "/images": {"target": "http://localhost:5000", "secure": false}
}
```

puis `ng serve --proxy-config proxy.conf.json`. Le front appelle alors des adresses
relatives (`/api/...`).

**Option B : appel direct** de `http://localhost:5000/api/...`. Les origines
`http://localhost:4200` et `http://127.0.0.1:4200` sont autorisées par défaut
(`CORS_ORIGINS`).

## 6. Mise en ligne

**Option 1 : un seul serveur.** Compiler le front, puis indiquer son dossier :

```
FRONTEND_DIST_DIR=C:\chemin\vers\front\dist\goldfx\browser
```

Le backend sert alors le front :
- l'API reste sous `/api` ;
- toute autre adresse (`/studio`, `/offres`…) renvoie `index.html`, et le front gère la
  navigation ;
- les fichiers à empreinte (`main-AB12CD34.js`) sont mis en cache un an ;
- les pages Jinja sont désactivées.

Pas de CORS à régler dans ce mode.

**Option 2 : deux serveurs** (front sur un hébergement statique). Mettre l'adresse
exacte du front dans `CORS_ORIGINS`, par exemple
`CORS_ORIGINS=https://app.goldfx.fr`.

## 7. Appli mobile (Capacitor)

Les origines des applis Capacitor sont autorisées par défaut :
`capacitor://localhost` (iOS) et `https://localhost` (Android). L'appli utilise la
connexion par jeton (section 2), jamais le cookie, et appelle l'adresse publique de
l'API (HTTPS obligatoire).

## 8. Réglages (`.env`)

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `CORS_ORIGINS` | dev Angular + Capacitor | origines autorisées, séparées par des virgules (vide = CORS désactivé) |
| `API_TOKEN_TTL_SECONDS` | `604800` (7 jours) | durée de validité du jeton |
| `FRONTEND_DIST_DIR` | vide | dossier du front compilé à servir |
| `SECRET_KEY` | — | signe les sessions **et** les jetons (obligatoire en production) |
| `MAX_UPLOAD_MB` | `500` | taille maximale d'un import |
