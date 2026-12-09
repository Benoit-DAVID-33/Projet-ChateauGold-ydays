"""Tests unitaires du client Kling AI (backend/kling_api.py).

Aucun appel réseau : `requests.request` est remplacé par un faux.
"""
import jwt
import pytest
import requests

import kling_api

pytestmark = pytest.mark.unit


class FakeResponse:
    def __init__(self, status_code=200, payload=None, content_type="application/json"):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.headers = {"content-type": content_type}

    def json(self):
        return self._payload


@pytest.fixture
def kling_env(monkeypatch):
    monkeypatch.setenv("KLING_ACCESS_KEY", "ak-test")
    monkeypatch.setenv("KLING_SECRET_KEY", "sk-test")
    monkeypatch.setenv("KLING_API_BASE_URL", "https://kling.example")


@pytest.fixture
def fake_request(monkeypatch, kling_env):
    """Capture les appels HTTP et renvoie une réponse configurable."""
    calls = []
    state = {"response": FakeResponse(payload={"code": 0, "data": {"task_id": "t1"}})}

    def _request(method, url, headers=None, timeout=None, **kwargs):
        calls.append({"method": method, "url": url, "headers": headers, "timeout": timeout, **kwargs})
        if isinstance(state["response"], Exception):
            raise state["response"]
        return state["response"]

    monkeypatch.setattr(kling_api.requests, "request", _request)
    return calls, state


# --- configuration & JWT ----------------------------------------------------

def test_get_config_defaults(monkeypatch):
    for var in ("KLING_ACCESS_KEY", "KLING_SECRET_KEY", "KLING_API_BASE_URL"):
        monkeypatch.delenv(var, raising=False)
    assert kling_api._get_config() == {
        "base_url": "https://api.klingai.com",
        "access_key": "",
        "secret_key": "",
    }


def test_get_config_reads_environment(kling_env):
    cfg = kling_api._get_config()
    assert cfg == {"base_url": "https://kling.example", "access_key": "ak-test", "secret_key": "sk-test"}


def test_jwt_token_is_signed_with_secret_and_contains_claims(kling_env):
    token = kling_api.generate_jwt_token()
    claims = jwt.decode(token, "sk-test", algorithms=["HS256"])

    assert claims["iss"] == "ak-test"
    assert claims["exp"] - claims["iat"] == 3600 + 10
    assert claims["nbf"] < claims["exp"]
    assert claims["jti"].startswith("idt")


def test_jwt_token_rejected_with_wrong_secret(kling_env):
    token = kling_api.generate_jwt_token()
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, "mauvais-secret", algorithms=["HS256"])


# --- kling_request ----------------------------------------------------------

def test_kling_request_builds_url_and_auth_header(fake_request):
    calls, _ = fake_request
    kling_api.kling_request("GET", "/v1/foo", headers={"X-Custom": "1"})

    call = calls[0]
    assert call["method"] == "GET"
    assert call["url"] == "https://kling.example/v1/foo"
    assert call["headers"]["Authorization"].startswith("Bearer ")
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["headers"]["X-Custom"] == "1"
    assert call["timeout"] == 300


# --- endpoints --------------------------------------------------------------

def test_generate_image_payload_without_negative_prompt(fake_request):
    calls, _ = fake_request
    result = kling_api.generate_image("un château doré")

    assert result == {"code": 0, "data": {"task_id": "t1"}}
    assert calls[0]["method"] == "POST"
    assert calls[0]["url"].endswith("/v1/images/generations")
    assert calls[0]["json"] == {"model": "kling-v1", "prompt": "un château doré", "n": 1, "aspect_ratio": "16:9"}


def test_generate_image_payload_with_negative_prompt(fake_request):
    calls, _ = fake_request
    kling_api.generate_image("p", negative_prompt="flou", n=2, aspect_ratio="1:1")
    assert calls[0]["json"]["negative_prompt"] == "flou"
    assert calls[0]["json"]["n"] == 2
    assert calls[0]["json"]["aspect_ratio"] == "1:1"


@pytest.mark.parametrize(
    "func, endpoint",
    [
        (kling_api.get_image_task, "/v1/images/generations/abc"),
        (kling_api.get_video_task, "/v1/videos/text2video/abc"),
        (kling_api.get_image2video_task, "/v1/videos/image2video/abc"),
        (kling_api.get_omni_video_task, "/v1/videos/omni-video/abc"),
    ],
)
def test_task_status_endpoints(fake_request, func, endpoint):
    calls, _ = fake_request
    func("abc")
    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == "https://kling.example" + endpoint


def test_generate_video_payload(fake_request):
    calls, _ = fake_request
    kling_api.generate_video("p", duration="10", aspect_ratio="9:16", mode="pro")
    assert calls[0]["url"].endswith("/v1/videos/text2video")
    assert calls[0]["json"] == {"model": "kling-v1", "prompt": "p", "duration": "10", "aspect_ratio": "9:16", "mode": "pro"}


def test_image_to_video_prompt_is_optional(fake_request):
    calls, _ = fake_request
    kling_api.image_to_video("https://img/1.png")
    assert "prompt" not in calls[0]["json"]
    kling_api.image_to_video("https://img/1.png", prompt="zoom")
    assert calls[1]["json"]["prompt"] == "zoom"
    assert calls[1]["json"]["image"] == "https://img/1.png"


def test_omni_video_text_to_video(fake_request):
    calls, _ = fake_request
    kling_api.omni_video("p", aspect_ratio="16:9")
    payload = calls[0]["json"]
    assert payload["duration"] == "5"
    assert payload["aspect_ratio"] == "16:9"
    assert "video_list" not in payload


def test_omni_video_base_mode_drops_duration_and_ratio(fake_request):
    calls, _ = fake_request
    kling_api.omni_video("p", video_url="https://v/1.mp4", aspect_ratio="16:9", refer_type="base")
    payload = calls[0]["json"]
    assert payload["video_list"] == [{"video_url": "https://v/1.mp4", "refer_type": "base", "keep_original_sound": "yes"}]
    assert "duration" not in payload
    assert "aspect_ratio" not in payload


def test_omni_video_feature_mode_keeps_duration(fake_request):
    calls, _ = fake_request
    kling_api.omni_video("p", video_url="https://v/1.mp4", refer_type="feature", image_list=[{"image": "x"}])
    payload = calls[0]["json"]
    assert payload["duration"] == "5"
    assert payload["video_list"][0]["refer_type"] == "feature"
    assert payload["image_list"] == [{"image": "x"}]


# --- test_connection --------------------------------------------------------

def test_connection_ok_when_task_not_found(fake_request):
    _, state = fake_request
    state["response"] = FakeResponse(404, {"code": "NOT_FOUND"})
    assert kling_api.test_connection()["ok"] is True


@pytest.mark.parametrize("status", [401, 403])
def test_connection_ko_when_auth_rejected(fake_request, status):
    _, state = fake_request
    state["response"] = FakeResponse(status, {"code": 1004})
    result = kling_api.test_connection()
    assert result["ok"] is False
    assert result["status"] == status


def test_connection_ko_when_network_down(fake_request):
    _, state = fake_request
    state["response"] = requests.exceptions.ConnectionError()
    result = kling_api.test_connection()
    assert result["ok"] is False
    assert "Impossible de joindre" in result["message"]


def test_connection_handles_non_json_response(fake_request):
    _, state = fake_request
    state["response"] = FakeResponse(500, None, content_type="text/html")
    assert kling_api.test_connection()["detail"] == {}
