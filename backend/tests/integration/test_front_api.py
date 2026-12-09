"""Branchement d'un front separe : jeton, CORS, erreurs JSON, medias, contrat, front compile."""

from collections import Counter

import pytest
from fastapi.testclient import TestClient

from server import config, create_app
from server.core import tokens

ANGULAR = "http://localhost:4200"


def _register(client, username="romain", password="motdepasse-solide"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.test", "password": password},
    )


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# --- Connexion par jeton -------------------------------------------------------------


def test_register_returns_token_and_profile(client):
    response = _register(client)
    assert response.status_code == 201
    data = response.json()
    assert data["token_type"] == "bearer" and data["expires_in"] == config.API_TOKEN_TTL_SECONDS
    assert data["user"] == {"username": "romain", "email": "romain@example.test", "is_admin": False}


def test_register_twice_is_a_conflict(client):
    _register(client)
    again = _register(client)
    assert again.status_code == 409
    assert "existe déjà" in again.json()["message"]


def test_register_validates_fields(client):
    response = client.post(
        "/api/auth/register", json={"username": "ab", "email": "pas-un-email", "password": "court"}
    )
    assert response.status_code == 422
    assert response.json()["message"].startswith("username")


def test_login_then_bearer_works_without_cookie(client):
    _register(client)
    token = client.post(
        "/api/auth/login", json={"username": "romain", "password": "motdepasse-solide"}
    ).json()["access_token"]
    fresh = TestClient(create_app())  # aucun cookie : seul le jeton authentifie
    assert fresh.get("/api/auth/me").status_code == 401
    me = fresh.get("/api/auth/me", headers=_bearer(token))
    assert me.status_code == 200 and me.json()["username"] == "romain"


def test_login_wrong_password(client):
    _register(client)
    response = client.post("/api/auth/login", json={"username": "romain", "password": "faux"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["message"] == "Identifiants incorrects"


def test_bearer_opens_existing_protected_routes(client, media_folders):
    token = _register(client).json()["access_token"]
    fresh = TestClient(create_app())
    assert fresh.get("/api/videos").status_code == 401
    assert fresh.get("/api/videos", headers=_bearer(token)).status_code == 200


def test_token_of_unknown_account_is_refused(client):
    token, _ = tokens.issue("compte-supprime")
    assert client.get("/api/auth/me", headers=_bearer(token)).status_code == 401


def test_admin_flag_in_profile(client, monkeypatch):
    monkeypatch.setattr(config, "ADMIN_USERS", frozenset({"romain"}))
    assert _register(client).json()["user"]["is_admin"] is True


def test_logout_closes_cookie_session(client):
    _register(client)
    assert client.get("/api/auth/me").status_code == 200  # la session cookie est ouverte aussi
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


# --- CORS ----------------------------------------------------------------------------


def test_cors_preflight_for_angular_dev_server(client):
    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": ANGULAR,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ANGULAR
    assert "authorization" in response.headers["access-control-allow-headers"].lower()


def test_cors_headers_on_errors_too(client):
    response = client.get("/api/auth/me", headers={"Origin": ANGULAR})
    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == ANGULAR


def test_cors_refuses_unknown_origin(client):
    response = client.get("/api/health", headers={"Origin": "https://site-inconnu.example"})
    assert "access-control-allow-origin" not in response.headers


# --- Erreurs, sante, contrat ---------------------------------------------------------


def test_errors_share_one_json_shape(client):
    data = client.get("/api/route-inexistante").json()
    assert set(data) == {"error", "message", "detail"}
    assert data["message"] == data["error"]


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok", "version": config.APP_VERSION}


def test_openapi_contract_is_clean():
    spec = create_app().openapi()
    ids = [op["operationId"] for path in spec["paths"].values() for op in path.values()]
    assert not [name for name, count in Counter(ids).items() if count > 1]
    assert {"login", "register", "me", "upload_video", "health"} <= set(ids)
    pages = {"/", "/login", "/studio", "/offres", "/admin", "/upload"}
    assert not pages & set(spec["paths"]), "les pages HTML restent hors du contrat"
    assert "AuthResponse" in spec["components"]["schemas"]


# --- Medias en JSON ------------------------------------------------------------------


def test_upload_list_and_delete_video(auth_client, media_folders):
    response = auth_client.post(
        "/api/videos", files={"file": ("mon plan.mp4", b"fake-mp4", "video/mp4")}
    )
    assert response.status_code == 201
    first = response.json()
    assert first["filename"] == "mon_plan.mp4" and first["url"] == "/videos/mon_plan.mp4"
    second = auth_client.post(
        "/api/videos", files={"file": ("mon plan.mp4", b"fake", "video/mp4")}
    ).json()
    assert second["filename"] == "mon_plan-1.mp4", "un nom deja pris n'ecrase rien"
    listed = auth_client.get("/api/videos").json()
    assert {item["filename"] for item in listed["items"]} == {"mon_plan.mp4", "mon_plan-1.mp4"}
    assert listed["videos"] == listed["items"]
    assert auth_client.delete("/api/videos/mon_plan.mp4").status_code == 204
    assert auth_client.delete("/api/videos/mon_plan.mp4").status_code == 404


def test_upload_rejects_wrong_kind(auth_client, media_folders):
    response = auth_client.post("/api/videos", files={"file": ("photo.png", b"x", "image/png")})
    assert response.status_code == 415
    assert "vidéo" in response.json()["message"]


def test_images_endpoints(auth_client, media_folders):
    created = auth_client.post("/api/images", files={"file": ("logo.png", b"png", "image/png")})
    assert created.status_code == 201
    assert auth_client.get("/api/images").json()["items"][0]["filename"] == "logo.png"
    assert auth_client.delete("/api/videos/logo.png").status_code == 404, "pas une video"
    assert auth_client.delete("/api/images/logo.png").status_code == 204


def test_media_api_requires_auth(client):
    assert client.post("/api/images", files={"file": ("a.png", b"x")}).status_code == 401


# --- Front compile servi par ce serveur ----------------------------------------------


@pytest.fixture()
def spa_client(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>front</title>", encoding="utf-8")
    (dist / "main-AB12CD34.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "assets" / "logo.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("ne pas servir", encoding="utf-8")
    monkeypatch.setattr(config, "FRONTEND_DIST_DIR", str(dist))
    return TestClient(create_app())


def test_spa_serves_index_for_front_routes(spa_client):
    for path in ("/", "/studio", "/offres/studio", "/login"):
        response = spa_client.get(path)
        assert response.status_code == 200 and "front" in response.text, path
        assert response.headers["cache-control"] == "no-cache"


def test_spa_serves_files_with_right_cache(spa_client):
    hashed = spa_client.get("/main-AB12CD34.js")
    assert hashed.status_code == 200 and "immutable" in hashed.headers["cache-control"]
    assert spa_client.get("/assets/logo.svg").headers["cache-control"] == "no-cache"


def test_spa_keeps_api_and_json_404(spa_client):
    assert spa_client.get("/api/health").json()["status"] == "ok"
    missing = spa_client.get("/api/inconnue")
    assert missing.status_code == 404 and "message" in missing.json()
    assert spa_client.get("/videos/absente.mp4").status_code == 404


def test_spa_blocks_path_traversal(spa_client):
    response = spa_client.get("/..%2Fsecret.txt")
    assert "ne pas servir" not in response.text


def test_spa_ignored_without_index(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FRONTEND_DIST_DIR", str(tmp_path / "vide"))
    client = TestClient(create_app())
    assert "/static/css/style.css" in client.get("/login").text, "pages Jinja conservees"
