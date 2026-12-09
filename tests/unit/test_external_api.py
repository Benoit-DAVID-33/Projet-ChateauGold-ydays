"""Tests unitaires de l'API externe de démonstration (backend/external_api.py)."""
import io

import pytest

import external_api

pytestmark = pytest.mark.unit


@pytest.fixture
def ext_client(data_dir):
    external_api.app.config.update(TESTING=True)
    return external_api.app.test_client()


def test_process_query_returns_echo(ext_client):
    response = ext_client.post("/process-query", json={"query": "bonjour"})
    body = response.get_json()
    assert response.status_code == 200
    assert body["status"] == "success"
    assert body["query"] == "bonjour"
    assert "bonjour" in body["response"]
    assert "timestamp" in body


def test_process_query_rejects_empty_query(ext_client):
    response = ext_client.post("/process-query", json={"query": ""})
    assert response.status_code == 400


def test_process_video_requires_file(ext_client):
    response = ext_client.post("/process-video", data={}, content_type="multipart/form-data")
    assert response.status_code == 400


@pytest.mark.parametrize(
    "filename, expected_mime",
    [
        ("photo.jpg", "image/jpeg"),
        ("photo.png", "image/png"),
        ("clip.mp4", "video/mp4"),
        ("clip.webm", "video/mp4"),
        ("notes.txt", "application/octet-stream"),
    ],
)
def test_process_video_returns_same_file_with_mimetype(ext_client, data_dir, filename, expected_mime):
    payload = b"contenu-du-fichier"
    response = ext_client.post(
        "/process-video",
        data={"file": (io.BytesIO(payload), filename), "query": "ajoute un effet"},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.data == payload
    assert response.mimetype == expected_mime
    assert f"processed_{filename}" in response.headers["Content-Disposition"]
    assert (data_dir / "api_uploads" / filename).exists()


def test_process_video_sanitizes_filename(ext_client, data_dir):
    response = ext_client.post(
        "/process-video",
        data={"file": (io.BytesIO(b"x"), "../../evil.png")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert (data_dir / "api_uploads" / "evil.png").exists()
