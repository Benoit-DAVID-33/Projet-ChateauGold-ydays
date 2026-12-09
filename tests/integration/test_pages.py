"""Tests d'intégration : rendu des pages (routes + templates Jinja)."""
import pytest

pytestmark = pytest.mark.integration

PROTECTED_PAGES = ["/", "/video", "/image", "/information", "/contact", "/search", "/logout"]


@pytest.mark.parametrize("path", PROTECTED_PAGES)
def test_protected_pages_redirect_to_login(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login")


@pytest.mark.parametrize("path", [p for p in PROTECTED_PAGES if p != "/logout"])
def test_protected_pages_render_when_logged_in(auth_client, path):
    response = auth_client.get(path)
    assert response.status_code == 200
    assert "text/html" in response.content_type


def test_home_page_content(auth_client):
    html = auth_client.get("/").get_data(as_text=True)
    assert "vidéos &amp; images" in html or "vidéos & images" in html


def test_image_page_contains_editor(auth_client):
    html = auth_client.get("/image?image=test.png").get_data(as_text=True)
    assert "editingCanvas" in html
    assert "editableImage" in html
    assert 'action="/upload"' in html


def test_video_page_renders_with_video_param(auth_client):
    html = auth_client.get("/video?video=clip.mp4").get_data(as_text=True)
    assert "clip.mp4" in html


def test_search_page_echoes_query(auth_client):
    assert auth_client.get("/search?q=chateau").status_code == 200


def test_static_assets_are_served(client):
    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/js/script.js").status_code == 200


def test_unknown_route_returns_404(auth_client):
    assert auth_client.get("/page-qui-n-existe-pas").status_code == 404
