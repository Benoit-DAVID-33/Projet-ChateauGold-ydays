"""Tests d'intégration app.py <-> external_api.py.

La fixture `external_api_bridge` branche les appels HTTP de app.py sur la
vraie application external_api.py (en mémoire) : on teste donc les deux
services ensemble, sans avoir besoin de les lancer sur les ports 5000/5001.
"""
import pytest
import requests

import app as app_module

pytestmark = pytest.mark.integration


# --- /send-to-api/<filename> ------------------------------------------------

def test_send_image_to_api_creates_processed_copy(client, sample_image, external_api_bridge, data_dir):
    response = client.post(f"/send-to-api/{sample_image.name}", json={"query": "ajoute du doré"})

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "success"
    assert body["processed_image"] == "processed_photo.png"
    processed = data_dir / "images" / "processed_photo.png"
    assert processed.read_bytes() == sample_image.read_bytes()
    assert external_api_bridge[0]["path"] == "/process-video"
    assert external_api_bridge[0]["data"] == {"query": "ajoute du doré"}


def test_send_video_to_api_creates_processed_copy(client, sample_video, external_api_bridge, data_dir):
    response = client.post(f"/send-to-api/{sample_video.name}")
    assert response.get_json()["processed_video"] == "processed_clip.mp4"
    assert (data_dir / "videos" / "processed_clip.mp4").exists()
    assert external_api_bridge[0]["data"] == {"query": ""}


def test_send_to_api_unsupported_type(client, external_api_bridge):
    assert client.post("/send-to-api/doc.pdf").status_code == 400
    assert external_api_bridge == []


def test_send_to_api_missing_file(client, external_api_bridge):
    assert client.post("/send-to-api/absent.png").status_code == 404


def test_send_to_api_when_api_is_down(client, sample_image, monkeypatch):
    def down(*args, **kwargs):
        raise requests.exceptions.ConnectionError()

    monkeypatch.setattr(app_module.requests, "post", down)
    response = client.post(f"/send-to-api/{sample_image.name}")
    assert response.status_code == 503
    assert "port 5001" in response.get_json()["error"]


# --- /send-query-to-api -----------------------------------------------------

def test_send_text_query(client, external_api_bridge):
    response = client.post("/send-query-to-api", json={"query": "rends la vidéo dorée"})
    body = response.get_json()
    assert response.status_code == 200
    assert body["status"] == "success"
    assert body["query"] == "rends la vidéo dorée"
    assert external_api_bridge[0]["path"] == "/process-query"


def test_send_empty_query_is_rejected(client, external_api_bridge):
    response = client.post("/send-query-to-api", json={"query": ""})
    assert response.status_code == 400
    assert external_api_bridge == []


def test_send_query_with_existing_media_uses_process_video(client, sample_image, external_api_bridge):
    response = client.post("/send-query-to-api", json={"query": "q", "filename": sample_image.name})
    assert external_api_bridge[0]["path"] == "/process-video"
    # L'API de démo renvoie le fichier binaire : app.py tente un .json() et
    # renvoie donc une erreur 500. Ce test documente le comportement actuel.
    assert response.status_code == 500


def test_send_query_with_missing_media_falls_back_to_text(client, external_api_bridge):
    response = client.post("/send-query-to-api", json={"query": "q", "filename": "absent.png"})
    assert response.status_code == 200
    assert external_api_bridge[0]["path"] == "/process-query"


def test_send_query_with_unsupported_media(client, external_api_bridge):
    assert client.post("/send-query-to-api", json={"query": "q", "filename": "doc.pdf"}).status_code == 400


def test_send_query_propagates_api_error_status(client, external_api_bridge, data_dir):
    # Requête vide + média absent : app.py se rabat sur /process-query, qui
    # renvoie 400 ; app.py doit relayer ce code d'erreur.
    response = client.post("/send-query-to-api", json={"query": "", "filename": "absent.png"})
    assert response.status_code == 400
    assert "Erreur API: 400" in response.get_json()["error"]
