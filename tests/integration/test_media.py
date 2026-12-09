"""Tests d'intégration : upload, lecture, suppression et conversion de médias."""
import io
import subprocess
import sys

import pytest

import app as app_module

pytestmark = pytest.mark.integration


def upload(client, filename, content=b"data"):
    return client.post(
        "/upload",
        data={"file": (io.BytesIO(content), filename)},
        content_type="multipart/form-data",
        headers={"Referer": "/image"},
    )


# --- upload -----------------------------------------------------------------

def test_upload_requires_login(client, data_dir):
    response = upload(client, "photo.png")
    assert response.headers["Location"].startswith("/login")
    assert not (data_dir / "images" / "photo.png").exists()


def test_upload_image_saves_file_and_redirects_to_editor(auth_client, data_dir):
    response = upload(auth_client, "photo.png", b"png-bytes")
    assert response.status_code == 302
    assert response.headers["Location"] == "/image?image=photo.png"
    assert (data_dir / "images" / "photo.png").read_bytes() == b"png-bytes"


def test_upload_video_saves_file_and_redirects_to_player(auth_client, data_dir):
    response = upload(auth_client, "clip.mp4", b"mp4-bytes")
    assert response.headers["Location"] == "/video?video=clip.mp4"
    assert (data_dir / "videos" / "clip.mp4").read_bytes() == b"mp4-bytes"


def test_upload_rejects_forbidden_extension(auth_client, data_dir):
    response = upload(auth_client, "virus.exe")
    assert response.status_code == 302
    assert response.headers["Location"] == "/image"
    assert list((data_dir / "images").iterdir()) == []
    assert list((data_dir / "videos").iterdir()) == []


def test_upload_without_file_redirects(auth_client):
    response = auth_client.post("/upload", data={}, content_type="multipart/form-data")
    assert response.status_code == 302


def test_upload_sanitizes_path_traversal(auth_client, data_dir):
    upload(auth_client, "../../hack.png")
    assert (data_dir / "images" / "hack.png").exists()
    assert not (data_dir / "hack.png").exists()
    assert not (data_dir.parent / "hack.png").exists()


# --- lecture ----------------------------------------------------------------

def test_serve_image(client, sample_image):
    response = client.get(f"/images/{sample_image.name}")
    assert response.status_code == 200
    assert response.data == sample_image.read_bytes()


def test_serve_missing_image_returns_404(client):
    assert client.get("/images/absent.png").status_code == 404


def test_serve_video_with_mimetype(client, sample_video):
    response = client.get(f"/videos/{sample_video.name}")
    assert response.status_code == 200
    assert response.mimetype == "video/mp4"
    assert response.data == sample_video.read_bytes()


@pytest.mark.parametrize("ext, mime", [("mov", "video/quicktime"), ("webm", "video/webm"), ("mkv", "video/x-matroska")])
def test_serve_video_mimetypes(client, data_dir, ext, mime):
    (data_dir / "videos" / f"v.{ext}").write_bytes(b"x")
    assert client.get(f"/videos/v.{ext}").mimetype == mime


def test_serve_missing_video_returns_404(client):
    assert client.get("/videos/absent.mp4").status_code == 404


# --- suppression ------------------------------------------------------------

def test_delete_image(auth_client, sample_image):
    response = auth_client.post(f"/delete/{sample_image.name}")
    assert response.get_json() == {"status": "deleted"}
    assert not sample_image.exists()


def test_delete_video(auth_client, sample_video):
    response = auth_client.post(f"/delete/{sample_video.name}")
    assert response.get_json() == {"status": "deleted"}
    assert not sample_video.exists()


def test_delete_missing_file_returns_404(auth_client):
    assert auth_client.post("/delete/absent.png").status_code == 404


def test_upload_then_view_then_delete(auth_client, data_dir):
    upload(auth_client, "cycle.jpg", b"jpeg")
    assert auth_client.get("/images/cycle.jpg").data == b"jpeg"
    auth_client.post("/delete/cycle.jpg")
    assert auth_client.get("/images/cycle.jpg").status_code == 404


@pytest.mark.xfail(strict=True, reason="BUG connu : /delete/<fichier> n'exige pas d'être connecté")
def test_delete_requires_login(client, sample_image):
    client.post(f"/delete/{sample_image.name}")
    assert sample_image.exists()


# --- conversion WebM -> MP4 -------------------------------------------------

def test_convert_without_file_returns_400(client):
    assert client.post("/api/convert-webm-to-mp4").status_code == 400


def test_convert_returns_500_when_ffmpeg_missing(client, monkeypatch):
    def no_ffmpeg(*args, **kwargs):
        raise FileNotFoundError("ffmpeg")

    monkeypatch.setattr(app_module.subprocess, "run", no_ffmpeg)
    response = client.post(
        "/api/convert-webm-to-mp4",
        data={"file": (io.BytesIO(b"webm"), "rec.webm")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 500
    assert "ffmpeg" in response.get_data(as_text=True)


@pytest.mark.xfail(
    sys.platform == "win32",
    strict=True,
    reason="BUG connu (Windows) : le MP4 est supprimé dans le finally alors que send_file l'a encore ouvert (WinError 32)",
)
def test_convert_returns_mp4_when_ffmpeg_succeeds(client, monkeypatch):
    def fake_ffmpeg(cmd, **kwargs):
        output_path = cmd[-1]
        with open(output_path, "wb") as f:
            f.write(b"fake-mp4")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(app_module.subprocess, "run", fake_ffmpeg)
    response = client.post(
        "/api/convert-webm-to-mp4",
        data={"file": (io.BytesIO(b"webm"), "rec.webm")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.mimetype == "video/mp4"
    assert response.data == b"fake-mp4"
    assert "video_modifiee_annotations.mp4" in response.headers["Content-Disposition"]
    response.close()
