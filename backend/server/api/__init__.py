"""Routes HTTP, un fichier par prefixe d'URL.

| Fichier | Prefixe | Role |
| --- | --- | --- |
| ``system.py`` | ``/api/health`` | etat du service |
| ``auth_api.py`` | ``/api/auth`` | connexion JSON + jeton (front separe, appli mobile) |
| ``auth.py`` | ``/login``, ``/register``, ``/logout`` | formulaires HTML et session |
| ``pages.py`` | ``/``, ``/video``, ``/studio``, ``/offres``... | pages HTML |
| ``media.py`` | ``/api/videos``, ``/api/images``, ``/videos``... | fichiers medias |
| ``kling.py`` | ``/kling`` | acces direct a l'API Kling |
| ``video_edits.py`` | ``/api/video-edits`` | edition video IA (plan, travaux) |
| ``prompts.py`` | ``/api/prompt`` | tri, prompt engineering, chatbot |
| ``proxy.py`` | ``/api/llm`` | proxy multi-fournisseurs LLM |
| ``plans.py`` | ``/api/plans`` | offres et demande Studio |
| ``emoji.py`` | ``/api/emoji`` | studio emoji |
| ``admin.py`` | ``/admin``, ``/api/admin`` | console d'administration |
| ``schemas.py`` | | corps de requete et reponses types (Pydantic) |

Les pages HTML (``pages.py``, ``auth.py``, ``/admin``) sont exclues du contrat
d'API ``/api/openapi.json`` : il ne decrit que le JSON consomme par un front.
"""

from fastapi import APIRouter


def all_routers(with_pages: bool = True) -> list[APIRouter]:
    """Routeurs de l'application, dans l'ordre d'enregistrement.

    ``with_pages=False`` (front compile servi par ``FRONTEND_DIST_DIR``) retire les
    pages Jinja et les formulaires de connexion : le front gere ces adresses.
    """
    from server.api import (
        admin,
        auth,
        auth_api,
        emoji,
        kling,
        media,
        pages,
        plans,
        prompts,
        proxy,
        system,
        video_edits,
    )

    html = [auth.router, pages.router, admin.page_router] if with_pages else []
    api = [
        module.router for module in (media, kling, proxy, emoji, prompts, video_edits, plans, admin)
    ]
    return [system.router, auth_api.router, *html, *api]
