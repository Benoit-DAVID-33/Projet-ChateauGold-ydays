"""Application FastAPI GOLD FX (ASGI) - point d'assemblage.

Carte rapide du paquet ``server`` (un dossier = une responsabilite) :

- ``config``          : configuration (variables d'environnement, chemins).
- ``api/``            : routes HTTP, un fichier par prefixe d'URL (+ ``schemas``).
- ``core/``           : briques transverses (cache, clients HTTP, auth, templates).
- ``accounts/``       : utilisateurs, offres (gratuite / Studio) et quotas d'usage.
- ``db/``             : persistance SQLAlchemy (modeles, repository, seed).
- ``integrations/``   : clients d'API externes (Kling, API de traitement, SMTP).
- ``media/``          : fichiers medias et operations FFmpeg.
- ``prompts/``        : tri des demandes, jargon cinema, prompt engineering, chatbot.
- ``proxy/``          : routeur multi-fournisseurs LLM (gratuits par defaut).
- ``video_editing/``  : edition video par IA (catalogue, routage, plan, travaux).
- ``emoji/``          : studio emoji backend.

Ce module assemble le tout : middleware (session, cache, gzip, limite d'upload,
CORS), fichiers statiques, gestionnaires d'exceptions, routeurs et, si
``FRONTEND_DIST_DIR`` est renseigne, le front compile (voir ``core/spa.py``).

Brancher un front separe (Angular, appli mobile) : ``docs/integration_front.md``.
"""

import logging
import threading
from collections.abc import Sequence
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from server import config
from server.api import all_routers
from server.core.auth_deps import NotAuthenticated
from server.core.caching import (
    CompressibleStaticFiles,
    SelectiveGZipMiddleware,
    StaticCacheMiddleware,
)
from server.core.request_context import RequestContextMiddleware
from server.core.spa import mount_spa, resolve_dist
from server.integrations import kling_api, processing_api
from server.integrations.kling_api import KlingError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("goldfx")


def _warm_database() -> None:
    """Initialise la base en arriere-plan (l'import SQLAlchemy est ainsi differe)."""
    from sqlalchemy.exc import SQLAlchemyError

    try:
        from server import db

        db.init_db()
    except (OSError, SQLAlchemyError):
        logger.exception("Initialisation de la base de donnees échouée")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Cycle de vie : prepare la base en arriere-plan et ferme les clients HTTP."""
    logger.info("GOLD FX demarre (API externe : %s)", config.API_BASE_URL)
    threading.Thread(target=_warm_database, name="db-warmup", daemon=True).start()
    yield
    from server.core.http_clients import close_all
    from server.video_editing import service

    await service.shutdown()
    await kling_api.aclose()
    await processing_api.aclose()
    await close_all()


_API_DESCRIPTION = """
API de GOLD FX : edition video par IA au moment pres.

**Connexion** : `POST /api/auth/login` renvoie un `access_token` a envoyer ensuite
dans l'en-tete `Authorization: Bearer <access_token>` (ou session cookie si le front
est servi par ce serveur).

**Erreurs** : toujours du JSON `{"error": ..., "message": ..., "detail": ...}` ;
`message` est une phrase lisible, prete a afficher.
"""


def _operation_id(route: APIRoute) -> str:
    """Identifiant d'operation = nom de la fonction (methodes lisibles dans un client genere)."""
    return route.name


def _error_body(message: str, detail) -> dict:
    return {"error": message, "message": message, "detail": jsonable_encoder(detail)}


def _validation_message(errors: Sequence[Any]) -> str:
    """Premiere erreur de validation, en clair : « champ : probleme »."""
    if not errors:
        return "Requête invalide"
    first = errors[0]
    field = ".".join(str(part) for part in first.get("loc", ()) if part not in {"body", "query"})
    return f"{field} : {first.get('msg', 'valeur invalide')}" if field else first.get("msg", "")


def create_app() -> FastAPI:
    """Construit et configure l'application FastAPI (middleware, routeurs, erreurs)."""
    app = FastAPI(
        title="GOLD FX",
        version=config.APP_VERSION,
        description=_API_DESCRIPTION,
        generate_unique_id_function=_operation_id,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        SessionMiddleware,
        secret_key=config.SECRET_KEY,
        session_cookie=config.SESSION_COOKIE_NAME,
        max_age=config.SESSION_MAX_AGE,
        same_site="lax",
        https_only=config.SESSION_HTTPS_ONLY,
    )
    app.add_middleware(StaticCacheMiddleware, max_age=config.STATIC_CACHE_SECONDS)
    if config.ENABLE_GZIP:
        app.add_middleware(SelectiveGZipMiddleware, minimum_size=config.GZIP_MINIMUM_SIZE)
    app.add_middleware(RequestContextMiddleware)

    @app.middleware("http")
    async def limit_upload_size(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if (
            content_length
            and content_length.isdigit()
            and int(content_length) > config.MAX_UPLOAD_BYTES
        ):
            return JSONResponse(
                {"error": f"Fichier trop volumineux (max {config.MAX_UPLOAD_MB} Mo)"},
                status_code=413,
            )
        return await call_next(request)

    # CORS en dernier = enveloppe exterieure : meme un refus 413 ou 401 porte les
    # en-tetes attendus par le navigateur d'un front servi depuis une autre adresse.
    if config.CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.CORS_ORIGINS,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
            expose_headers=["X-Request-ID", "Server-Timing", "Content-Disposition"],
            max_age=600,
        )

    app.mount(
        "/static",
        CompressibleStaticFiles(directory=str(config.STATIC_DIR)),
        name="static",
    )

    @app.exception_handler(NotAuthenticated)
    async def _not_authenticated(request: Request, _exc: NotAuthenticated):
        return RedirectResponse(f"/login?next={quote(str(request.url))}", status_code=303)

    @app.exception_handler(KlingError)
    async def _kling_error(_request: Request, exc: KlingError):
        logger.warning("Erreur API Kling (%s) : %s", exc.code, exc.message)
        return JSONResponse(
            {"error": exc.message, "message": exc.message, "code": exc.code},
            status_code=exc.http_status,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_request: Request, exc: StarletteHTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "Requête refusée"
        return JSONResponse(
            _error_body(message, exc.detail), status_code=exc.status_code, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, exc: RequestValidationError):
        return JSONResponse(
            _error_body(_validation_message(exc.errors()), exc.errors()), status_code=422
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, _exc: Exception):
        logger.exception("Erreur non gérée sur %s", request.url.path)
        return JSONResponse({"error": "Erreur interne du serveur"}, status_code=500)

    dist = resolve_dist(config.FRONTEND_DIST_DIR)
    for router in all_routers(with_pages=dist is None):
        app.include_router(router)
    if dist is not None:
        mount_spa(app, dist)  # en dernier : ne capte que les adresses non prises
        logger.info("Front compile servi depuis %s", dist)

    return app
