"""Modeles Pydantic : validation et typage des corps de requete JSON.

Pydantic v2 (coeur Rust) valide et borne les entrees avant tout appel reseau,
ce qui evite les payloads malformes ou abusifs.
"""

from typing import Literal

from pydantic import BaseModel, Field


class QueryPayload(BaseModel):
    """Corps de /send-query-to-api."""

    query: str = Field(default="", max_length=4000)
    filename: str | None = None


class KlingImageRequest(BaseModel):
    """Corps de /kling/generate-image."""

    prompt: str = Field(min_length=1, max_length=4000)
    negative_prompt: str = Field(default="", max_length=4000)
    aspect_ratio: str = Field(default="16:9", max_length=10)
    n: int = Field(default=1, ge=1, le=4)


class KlingVideoRequest(BaseModel):
    """Corps de /kling/generate-video."""

    prompt: str = Field(min_length=1, max_length=4000)
    duration: str = Field(default="5", max_length=5)
    aspect_ratio: str = Field(default="16:9", max_length=10)
    mode: str = Field(default="std", max_length=10)


class KlingImageToVideoRequest(BaseModel):
    """Corps de /kling/image-to-video."""

    image_url: str = Field(min_length=1, max_length=4000)
    prompt: str = Field(default="", max_length=4000)
    duration: str = Field(default="5", max_length=5)
    mode: str = Field(default="std", max_length=10)


class OmniVideoRequest(BaseModel):
    """Corps de /kling/omni-video."""

    prompt: str = Field(min_length=1, max_length=4000)
    filename: str = Field(default="", max_length=512)
    mode: str = Field(default="pro", max_length=10)
    refer_type: str = Field(default="base", max_length=20)
    duration: str = Field(default="5", max_length=5)
    aspect_ratio: str | None = Field(default=None, max_length=10)
    # Conversion automatique du prompt (None = valeur de PROMPT_AUTO_ENHANCE).
    auto_prompt: bool | None = None


class LLMGenerateRequest(BaseModel):
    """Corps de /api/llm/generate (proxy multi-fournisseurs)."""

    capability: Literal["text", "image", "video"] = "text"
    prompt: str = Field(min_length=1, max_length=4000)
    options: dict = Field(default_factory=dict)


class EmojiPlanRequest(BaseModel):
    """Corps de /api/emoji/plan (studio emoji)."""

    prompt: str = Field(default="", max_length=500)
    emojis: list[str] = Field(default_factory=list, max_length=50)
    width: int = Field(default=960, ge=1, le=8192)
    height: int = Field(default=540, ge=1, le=8192)
    size: int = Field(default=112, ge=8, le=1200)
    rotation: int = Field(default=0, ge=-360, le=360)
    opacity: int = Field(default=100, ge=1, le=100)
    quantity: int = Field(default=1, ge=1, le=200)
    placement: Literal["random", "center"] = "random"
    seed: int | None = None


class PromptEnhanceRequest(BaseModel):
    """Corps de /api/prompt/enhance (prompt engineering video-to-video)."""

    text: str = Field(min_length=1, max_length=1000)
    model: Literal["kling", "runway", "luma", "decart", "seedance", "xai", "wan", "generic"] = (
        "kling"
    )
    use_llm: bool = False


QualityKey = Literal["draft", "standard", "pro", "4k"]


class TimelineEdit(BaseModel):
    """Une modification placee sur la timeline (moment explicite optionnel)."""

    instruction: str = Field(min_length=1, max_length=600)
    start: float | None = Field(default=None, ge=0, le=36000)
    end: float | None = Field(default=None, ge=0, le=36000)


class VideoEditRequest(BaseModel):
    """Corps de /api/video-edits (aperçu ou lancement d'un montage)."""

    filename: str = Field(min_length=1, max_length=512)
    instructions: str = Field(default="", max_length=2000)
    edits: list[TimelineEdit] = Field(default_factory=list, max_length=20)
    quality: QualityKey = "standard"
    model: str = Field(default="auto", max_length=40)
    use_llm: bool = False


class ChatTurn(BaseModel):
    """Un message de la conversation avec l'assistant de prompt."""

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class PromptChatRequest(BaseModel):
    """Corps de /api/prompt/chat."""

    messages: list[ChatTurn] = Field(min_length=1, max_length=40)
    model: Literal["kling", "runway", "luma", "decart", "seedance", "xai", "wan", "generic"] = (
        "kling"
    )
    use_llm: bool = True


class TriageRequest(BaseModel):
    """Corps de /api/prompt/triage."""

    text: str = Field(min_length=1, max_length=2000)


class UpgradeRequestBody(BaseModel):
    """Corps de /api/plans/upgrade-request."""

    plan: Literal["studio"] = "studio"
    message: str = Field(default="", max_length=1000)


class SetPlanBody(BaseModel):
    """Corps de /api/admin/users/{username}/plan."""

    plan: Literal["free", "studio"]


# --- Front separe (application web, appli mobile) : contrat JSON type ---------------


class LoginRequest(BaseModel):
    """Corps de POST /api/auth/login."""

    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class RegisterRequest(BaseModel):
    """Corps de POST /api/auth/register."""

    username: str = Field(min_length=3, max_length=40)
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=200)


class UserProfile(BaseModel):
    """Utilisateur connecte, tel que le front l'affiche."""

    username: str
    email: str
    is_admin: bool


class AuthResponse(BaseModel):
    """Reponse de connexion / inscription : jeton a renvoyer dans ``Authorization``."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Duree de validite du jeton, en secondes")
    user: UserProfile


class MediaFile(BaseModel):
    """Fichier media stocke sur le serveur."""

    filename: str
    url: str
    size_mb: float


class MediaList(BaseModel):
    """Liste de medias, du plus recent au plus ancien."""

    items: list[MediaFile]


class HealthResponse(BaseModel):
    """Etat du service (sonde de disponibilite)."""

    status: Literal["ok"] = "ok"
    version: str
