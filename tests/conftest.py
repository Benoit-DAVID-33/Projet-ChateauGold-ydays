"""Fixtures partagées par tous les tests (unitaires, intégration, E2E).

Les tests n'écrivent JAMAIS dans backend/data : chaque test reçoit un
dossier temporaire (users.json, images/, videos/) via la fixture `data_dir`.
"""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

# DATA_DIR est lu à l'import de app.py : on le redirige AVANT l'import
# pour que les os.makedirs du module ne touchent pas aux vraies données.
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="chateaugold_tests_")
os.environ.setdefault("SECRET_KEY", "test-secret-key")

import app as app_module  # noqa: E402
import external_api  # noqa: E402
import kling_api  # noqa: E402

TEST_USER = {"username": "testeur", "email": "testeur@example.com", "password": "MotDePasse123"}


def write_users(path, users):
    Path(path).write_text(json.dumps(users), encoding="utf-8")


def make_user(username, email, password):
    return {username: {"email": email, "password": generate_password_hash(password)}}


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """Dossier de données isolé, branché sur les variables globales de app.py."""
    images = tmp_path / "images"
    videos = tmp_path / "videos"
    uploads = tmp_path / "api_uploads"
    for d in (images, videos, uploads):
        d.mkdir()
    users_file = tmp_path / "users.json"
    write_users(users_file, {})

    monkeypatch.setattr(app_module, "USERS_FILE", str(users_file))
    monkeypatch.setattr(app_module, "IMAGE_FOLDER", str(images))
    monkeypatch.setattr(app_module, "VIDEO_FOLDER", str(videos))
    monkeypatch.setattr(external_api, "UPLOAD_FOLDER", str(uploads))
    return tmp_path


@pytest.fixture
def flask_app(data_dir):
    app_module.app.config.update(TESTING=True)
    yield app_module.app


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture
def test_user(data_dir):
    """Crée un utilisateur connu dans users.json et renvoie ses identifiants en clair."""
    write_users(data_dir / "users.json", make_user(**TEST_USER))
    return dict(TEST_USER)


@pytest.fixture
def auth_client(client, test_user):
    """Client Flask déjà connecté avec `test_user`."""
    with client.session_transaction() as sess:
        sess["username"] = test_user["username"]
    return client


@pytest.fixture
def sample_image(data_dir):
    path = data_dir / "images" / "photo.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\nfake-png-content")
    return path


@pytest.fixture
def sample_video(data_dir):
    path = data_dir / "videos" / "clip.mp4"
    path.write_bytes(b"\x00\x00\x00\x18ftypmp42fake-mp4-content")
    return path


class _FakeResponse:
    """Imite l'objet `requests.Response` à partir d'une réponse du test client Flask."""

    def __init__(self, flask_response):
        self.status_code = flask_response.status_code
        self.content = flask_response.data
        self.headers = dict(flask_response.headers)

    def json(self):
        return json.loads(self.content)


@pytest.fixture
def external_api_bridge(monkeypatch):
    """Redirige les `requests.post` de app.py vers la vraie appli external_api.py
    (en mémoire, sans réseau). Permet de tester l'intégration des deux services.

    Renvoie la liste des appels effectués pour pouvoir les inspecter.
    """
    ext_client = external_api.app.test_client()
    calls = []

    def fake_post(url, files=None, data=None, json=None, timeout=None, **_):
        assert url.startswith(app_module.API_BASE_URL)
        path = url[len(app_module.API_BASE_URL):]
        calls.append({"path": path, "files": files, "data": data, "json": json})
        if files:
            form = dict(data or {})
            for field, (name, fh, mime) in files.items():
                form[field] = (io.BytesIO(fh.read()), name, mime)
            resp = ext_client.post(path, data=form, content_type="multipart/form-data")
        else:
            resp = ext_client.post(path, json=json)
        return _FakeResponse(resp)

    monkeypatch.setattr(app_module.requests, "post", fake_post)
    return calls
