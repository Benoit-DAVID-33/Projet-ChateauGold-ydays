"""Etat du service (``/api/health``) : sonde pour l'hebergeur et pour le front."""

from fastapi import APIRouter

from server import config
from server.api.schemas import HealthResponse

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def health():
    """Repond tant que le serveur fonctionne (sans authentification ni acces disque)."""
    return HealthResponse(version=config.APP_VERSION)
