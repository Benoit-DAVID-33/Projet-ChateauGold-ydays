"""Service d'un front compile (Angular, React, Vue...) par ce meme serveur.

Active par ``FRONTEND_DIST_DIR`` (dossier contenant ``index.html``). Regles :

- les adresses de l'API et des medias (``/api``, ``/videos``, ``/images``...) gardent
  la priorite ; une adresse d'API inconnue renvoie un 404 JSON, jamais la page ;
- un fichier present dans le dossier est servi tel quel ; un nom contenant une
  empreinte (``main-AB12CD34.js``) est mis en cache un an, les autres sont revalides ;
- toute autre adresse renvoie ``index.html`` : la navigation est geree par le front
  (``/studio``, ``/offres``... fonctionnent apres un rechargement de page).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

logger = logging.getLogger("goldfx")

# Prefixes qui ne doivent jamais retomber sur index.html.
RESERVED_PREFIXES = (
    "api/",
    "videos/",
    "images/",
    "static/",
    "kling/",
    "delete/",
    "send-to-api/",
)
_FINGERPRINT = re.compile(
    r"[.-][A-Za-z0-9]{8,}\.(?:js|mjs|css|woff2?|ttf|svg|png|jpe?g|webp|avif)$"
)
_IMMUTABLE = "public, max-age=31536000, immutable"
_REVALIDATE = "no-cache"


def resolve_dist(raw: str) -> Path | None:
    """Dossier du front s'il est utilisable (contient index.html), sinon None."""
    if not raw:
        return None
    folder = Path(raw).expanduser().resolve()
    if (folder / "index.html").is_file():
        return folder
    logger.warning("FRONTEND_DIST_DIR ignore : pas de index.html dans %s", folder)
    return None


def _cache_control(path: Path) -> str:
    return _IMMUTABLE if _FINGERPRINT.search(path.name) else _REVALIDATE


def mount_spa(app: FastAPI, dist: Path) -> None:
    """Ajoute la route « tout le reste » qui sert le front (a enregistrer en dernier)."""
    index = dist / "index.html"

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_front(full_path: str):
        if full_path.startswith(RESERVED_PREFIXES) or full_path in {"api", "upload"}:
            raise HTTPException(status_code=404, detail="Ressource introuvable")
        if full_path:
            candidate = (dist / full_path).resolve()
            if dist in candidate.parents and candidate.is_file():
                return FileResponse(candidate, headers={"Cache-Control": _cache_control(candidate)})
        return FileResponse(index, headers={"Cache-Control": _REVALIDATE})
