"""Connexion en JSON pour un front separe (``/api/auth``).

| Methode | Chemin | Role |
| --- | --- | --- |
| POST | ``/login`` | identifiants -> jeton d'acces + profil |
| POST | ``/register`` | cree le compte et connecte directement (jeton + profil) |
| GET | ``/me`` | profil de l'utilisateur connecte |
| POST | ``/logout`` | ferme la session cookie (le jeton s'oublie cote client) |

Le jeton se renvoie a chaque appel : ``Authorization: Bearer <access_token>``.
La connexion ouvre aussi la session cookie : un front servi par ce meme serveur
peut donc se passer du jeton. Les formulaires HTML restent dans ``auth.py``.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from starlette.concurrency import run_in_threadpool

from server import config
from server.accounts import users
from server.api.schemas import AuthResponse, LoginRequest, RegisterRequest, UserProfile
from server.core import tokens
from server.core.auth_deps import require_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _profile(username: str) -> UserProfile:
    return UserProfile(
        username=username,
        email=users.get_email(username),
        is_admin=username in config.ADMIN_USERS,
    )


def _signed_in(request: Request, username: str) -> AuthResponse:
    request.session["username"] = username
    token, ttl = tokens.issue(username)
    return AuthResponse(access_token=token, expires_in=ttl, user=_profile(username))


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, request: Request):
    """Verifie les identifiants et renvoie un jeton d'acces."""
    username = payload.username.strip()
    if not await run_in_threadpool(users.authenticate, username, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants incorrects",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _signed_in(request, username)


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request):
    """Cree le compte puis connecte l'utilisateur (pas de seconde etape de connexion)."""
    username = payload.username.strip()
    ok, message = await run_in_threadpool(
        users.create_user, username, payload.email.strip(), payload.password
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
    return _signed_in(request, username)


@router.get("/me", response_model=UserProfile)
async def me(username: str = Depends(require_user)):
    """Profil de l'utilisateur connecte (401 si le jeton est absent ou expire)."""
    return _profile(username)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request):
    """Ferme la session cookie. Un jeton n'est pas stocke : le front l'efface simplement."""
    request.session.pop("username", None)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
