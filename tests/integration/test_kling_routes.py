"""Tests d'intégration des routes /kling/* de app.py.

Le module kling_api est remplacé par des faux : aucun crédit Kling consommé.
"""
import pytest

import app as app_module

pytestmark = pytest.mark.integration


@pytest.fixture
def kling_spy(monkeypatch):
    """Remplace chaque fonction de kling_api par un espion qui enregistre ses arguments."""
    calls = {}

    def make(name, result):
        def fake(*args, **kwargs):
            calls[name] = {"args": args, "kwargs": kwargs}
            if isinstance(result, Exception):
                raise result
            return result
        return fake

    def install(name, result=None):
        monkeypatch.setattr(app_module.kling_api, name, make(name, result if result is not None else {"code": 0, "data": {"task_id": "t1"}}))

    for name in (
        "generate_image", "get_image_task", "generate_video", "get_video_task",
        "image_to_video", "get_image2video_task", "omni_video", "get_omni_video_task",
    ):
        install(name)
    calls["install"] = install
    return calls


@pytest.mark.parametrize("ok, expected_status", [(True, 200), (False, 502)])
def test_kling_test_connection(client, monkeypatch, ok, expected_status):
    monkeypatch.setattr(app_module.kling_api, "test_connection", lambda: {"ok": ok, "message": "m"})
    assert client.get("/kling/test").status_code == expected_status


@pytest.mark.parametrize(
    "path, body",
    [
        ("/kling/generate-image", {"prompt": ""}),
        ("/kling/generate-video", {}),
        ("/kling/image-to-video", {"prompt": "p"}),
        ("/kling/omni-video", {"filename": "clip.mp4"}),
    ],
)
def test_required_fields(client, kling_spy, path, body):
    assert client.post(path, json=body).status_code == 400


def test_generate_image_forwards_parameters(client, kling_spy):
    response = client.post("/kling/generate-image", json={"prompt": "château", "n": 2, "aspect_ratio": "1:1", "negative_prompt": "flou"})
    assert response.get_json()["data"]["task_id"] == "t1"
    assert kling_spy["generate_image"]["args"] == ("château",)
    assert kling_spy["generate_image"]["kwargs"] == {"negative_prompt": "flou", "n": 2, "aspect_ratio": "1:1"}


def test_generate_video_defaults(client, kling_spy):
    client.post("/kling/generate-video", json={"prompt": "p"})
    assert kling_spy["generate_video"]["kwargs"] == {"duration": "5", "aspect_ratio": "16:9", "mode": "std"}


def test_image_to_video_forwards_url(client, kling_spy):
    client.post("/kling/image-to-video", json={"image_url": "https://img/1.png", "prompt": "zoom"})
    assert kling_spy["image_to_video"]["args"] == ("https://img/1.png",)
    assert kling_spy["image_to_video"]["kwargs"]["prompt"] == "zoom"


@pytest.mark.parametrize(
    "path, func",
    [
        ("/kling/image-status/abc", "get_image_task"),
        ("/kling/video-status/abc", "get_video_task"),
        ("/kling/image-to-video-status/abc", "get_image2video_task"),
    ],
)
def test_status_routes(client, kling_spy, path, func):
    assert client.get(path).status_code == 200
    assert kling_spy[func]["args"] == ("abc",)


def test_kling_error_returns_500(client, kling_spy):
    kling_spy["install"]("generate_image", RuntimeError("quota dépassé"))
    response = client.post("/kling/generate-image", json={"prompt": "p"})
    assert response.status_code == 500
    assert "quota dépassé" in response.get_json()["error"]


# --- Omni-Video -------------------------------------------------------------

def test_omni_video_with_file_requires_public_url(client, kling_spy, monkeypatch):
    monkeypatch.setattr(app_module, "PUBLIC_BASE_URL", "")
    response = client.post("/kling/omni-video", json={"prompt": "p", "filename": "clip.mp4"})
    assert response.status_code == 400
    assert "PUBLIC_BASE_URL" in response.get_json()["error"]
    assert "omni_video" not in kling_spy


def test_omni_video_builds_public_video_url(client, kling_spy, monkeypatch):
    monkeypatch.setattr(app_module, "PUBLIC_BASE_URL", "https://public.example")
    client.post("/kling/omni-video", json={"prompt": "p", "filename": "clip.mp4"})
    kwargs = kling_spy["omni_video"]["kwargs"]
    assert kwargs["video_url"] == "https://public.example/videos/clip.mp4"
    assert kwargs["mode"] == "pro"
    assert kwargs["refer_type"] == "base"


def test_omni_video_text_only(client, kling_spy, monkeypatch):
    monkeypatch.setattr(app_module, "PUBLIC_BASE_URL", "")
    assert client.post("/kling/omni-video", json={"prompt": "p"}).status_code == 200
    assert kling_spy["omni_video"]["kwargs"]["video_url"] is None


def test_omni_status_downloads_finished_video(client, kling_spy, monkeypatch, data_dir):
    kling_spy["install"]("get_omni_video_task", {
        "data": {"task_status": "succeed", "task_result": {"videos": [{"url": "https://cdn.kling/r.mp4"}]}}
    })

    class Resp:
        status_code = 200
        content = b"video-kling"

    monkeypatch.setattr(app_module.requests, "get", lambda url, timeout=None: Resp())

    body = client.get("/kling/omni-video-status/t42").get_json()
    assert body["local_video"] == "kling_t42.mp4"
    assert (data_dir / "videos" / "kling_t42.mp4").read_bytes() == b"video-kling"


def test_omni_status_pending_does_not_download(client, kling_spy, monkeypatch):
    kling_spy["install"]("get_omni_video_task", {"data": {"task_status": "processing"}})

    def must_not_download(*a, **k):
        raise AssertionError("ne doit pas télécharger")

    monkeypatch.setattr(app_module.requests, "get", must_not_download)
    body = client.get("/kling/omni-video-status/t42").get_json()
    assert "local_video" not in body
