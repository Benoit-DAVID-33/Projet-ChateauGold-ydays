"""Dependances d'authentification partagees par les routeurs.

Deux facons d'etre connecte, acceptees partout :

- le **cookie de session** (pages Jinja, front servi par ce meme serveur) ;
- le **jeton** ``Authorization: Bearer <jeton>`` (front separe, appli mobile),
  delivre par ``POST /api/auth/login`` (voir ``server.core.tokens``).
"""

from fastapi import HTTPException, Request, status


class NotAuthenticated(Exception):
    """Levee sur les routes de page : declenche une redirection vers /login."""


def bearer_token(request: Request) -> str | None:
    """Jeton de l'en-tete ``Authorization: Bearer ...``, ou None."""
    scheme, _, value = request.headers.get("authorization", "").partition(" ")
    value = value.strip()
    return value if scheme.lower() == "bearer" and value else None


def current_username(request: Request) -> str | None:
    """Retourne l'utilisateur connecte (session, sinon jeton valide d'un compte existant)."""
    username = request.session.get("username")
    if username:
        return username
    token = bearer_token(request)
    if token is None:
        return None
    from server.accounts import users
    from server.core import tokens

    username = tokens.verify(token)
    return username if username and users.user_exists(username) else None


def require_user(request: Request) -> str:
    """Dependance des routes API : 401 si non authentifie."""
    username = current_username(request)
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return username


def require_user_page(request: Request) -> str:
    """Dependance des routes de page : redirige vers /login si non authentifie."""
    username = current_username(request)
    if not username:
        raise NotAuthenticated()
    return username


def require_admin(request: Request) -> str:
    """Dependance des actions d'administration : le compte doit figurer dans ADMIN_USERS."""
    from server import config

    username = require_user(request)
    if username not in config.ADMIN_USERS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Action réservée aux administrateurs (ADMIN_USERS)",
        )
    return username
