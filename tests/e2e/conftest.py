"""Fixtures E2E : lance l'application Flask sur un vrai port et la pilote avec Playwright.

Prérequis (une seule fois) :
    pip install -r tests/requirements-test.txt
    python -m playwright install chromium
"""
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

pytest.importorskip("playwright", reason="Playwright non installé : pip install -r tests/requirements-test.txt")

import app as app_module  # noqa: E402
from tests.conftest import TEST_USER, make_user, write_users  # noqa: E402


@pytest.fixture(scope="session")
def live_server(tmp_path_factory):
    """Démarre l'appli dans un thread, avec un dossier de données temporaire."""
    data = tmp_path_factory.mktemp("e2e_data")
    (data / "images").mkdir()
    (data / "videos").mkdir()
    write_users(data / "users.json", make_user(**TEST_USER))

    mp = pytest.MonkeyPatch()
    mp.setattr(app_module, "USERS_FILE", str(data / "users.json"))
    mp.setattr(app_module, "IMAGE_FOLDER", str(data / "images"))
    mp.setattr(app_module, "VIDEO_FOLDER", str(data / "videos"))

    server = make_server("127.0.0.1", 0, app_module.app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield {"url": f"http://127.0.0.1:{server.server_port}", "data_dir": data}

    server.shutdown()
    thread.join(timeout=5)
    mp.undo()


@pytest.fixture(scope="session")
def base_url(live_server):
    """Utilisé par pytest-playwright : page.goto("/login") fonctionne directement."""
    return live_server["url"]


@pytest.fixture
def page(page):
    # Les CDN (Bootstrap, polices...) peuvent être lents : on n'attend que le DOM.
    page.set_default_timeout(10_000)
    return page


@pytest.fixture
def logged_in_page(page):
    login(page, TEST_USER["username"], TEST_USER["password"])
    page.wait_for_url(lambda url: "/login" not in url)
    return page


def login(page, username, password):
    page.goto("/login", wait_until="domcontentloaded")
    page.fill("#username", username)
    page.fill("#password", password)
    page.click("button[type=submit]")


@pytest.fixture
def png_file(tmp_path):
    # PNG valide de 1x1 pixel
    path: Path = tmp_path / "e2e_pixel.png"
    path.write_bytes(bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
        "1f15c4890000000d4944415478da63f8cfc0f01f0005000201a5f6e1f5"
        "0000000049454e44ae426082"
    ))
    return path
