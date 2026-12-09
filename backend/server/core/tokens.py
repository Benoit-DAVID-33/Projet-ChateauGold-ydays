"""Jetons d'acces pour un front separe (application web, appli mobile).

Un front servi depuis une autre adresse (Angular en developpement, appli Capacitor)
ne peut pas compter sur le cookie de session. Il recoit donc un jeton a la
connexion et l'envoie a chaque requete : ``Authorization: Bearer <jeton>``.

Jeton JWT signe HS256 avec ``SECRET_KEY`` : sujet = nom d'utilisateur, audience
fixe, expiration ``API_TOKEN_TTL_SECONDS``. Il n'est stocke nulle part cote
serveur ; la deconnexion consiste a l'oublier cote client. Changer ``SECRET_KEY``
invalide tous les jetons emis.
"""

from __future__ import annotations

import time

from server import config

_ALGORITHM = "HS256"
_AUDIENCE = "goldfx-api"


def issue(username: str) -> tuple[str, int]:
    """Cree un jeton pour ``username`` ; renvoie (jeton, duree de validite en secondes)."""
    import jwt  # import differe : PyJWT n'est utile qu'aux clients par jeton

    now = int(time.time())
    ttl = config.API_TOKEN_TTL_SECONDS
    payload = {"sub": username, "aud": _AUDIENCE, "iat": now, "exp": now + ttl}
    return jwt.encode(payload, config.SECRET_KEY, algorithm=_ALGORITHM), ttl


def verify(token: str) -> str | None:
    """Nom d'utilisateur du jeton s'il est valide (signature, audience, date), sinon None."""
    import jwt

    try:
        payload = jwt.decode(
            token,
            config.SECRET_KEY,
            algorithms=[_ALGORITHM],
            audience=_AUDIENCE,
            options={"require": ["sub", "exp", "aud"]},
        )
    except jwt.PyJWTError:
        return None
    subject = payload.get("sub")
    return subject if isinstance(subject, str) and subject else None
