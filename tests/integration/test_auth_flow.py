"""Tests d'intégration : inscription, connexion, déconnexion (routes + users.json)."""
import json

import pytest
from werkzeug.security import check_password_hash

pytestmark = pytest.mark.integration


def read_users(data_dir):
    return json.loads((data_dir / "users.json").read_text())


def test_login_page_is_public(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "Bienvenue" in response.get_data(as_text=True)


def test_register_page_is_public(client):
    assert client.get("/register").status_code == 200


def test_register_creates_user_with_hashed_password(client, data_dir):
    response = client.post(
        "/register",
        data={"username": "nouveau", "email": "nouveau@example.com", "password": "secret123"},
        follow_redirects=True,
    )

    assert response.request.path == "/login"
    assert "Compte créé avec succès" in response.get_data(as_text=True)
    users = read_users(data_dir)
    assert users["nouveau"]["email"] == "nouveau@example.com"
    assert users["nouveau"]["password"] != "secret123"
    assert check_password_hash(users["nouveau"]["password"], "secret123")


def test_register_refuses_existing_username(client, test_user, data_dir):
    response = client.post(
        "/register",
        data={"username": test_user["username"], "email": "autre@example.com", "password": "x" * 8},
    )
    assert response.status_code == 200
    assert "existe déjà" in response.get_data(as_text=True)
    assert len(read_users(data_dir)) == 1


def test_register_refuses_existing_email(client, test_user, data_dir):
    response = client.post(
        "/register",
        data={"username": "autre", "email": test_user["email"], "password": "x" * 8},
    )
    assert "déjà utilisé" in response.get_data(as_text=True)
    assert "autre" not in read_users(data_dir)


def test_login_success_sets_session_and_redirects_home(client, test_user):
    response = client.post(
        "/login", data={"username": test_user["username"], "password": test_user["password"]}
    )
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    with client.session_transaction() as sess:
        assert sess["username"] == test_user["username"]


def test_login_redirects_to_next_page(client, test_user):
    response = client.post(
        "/login?next=/video", data={"username": test_user["username"], "password": test_user["password"]}
    )
    assert response.headers["Location"] == "/video"


@pytest.mark.parametrize(
    "username, password",
    [("testeur", "mauvais"), ("inconnu", "MotDePasse123"), ("", "")],
)
def test_login_failure_shows_error(client, test_user, username, password):
    response = client.post("/login", data={"username": username, "password": password})
    assert response.status_code == 200
    assert "Identifiants incorrects" in response.get_data(as_text=True)
    with client.session_transaction() as sess:
        assert "username" not in sess


def test_logged_in_user_is_redirected_away_from_login_and_register(auth_client):
    assert auth_client.get("/login").headers["Location"] == "/"
    assert auth_client.get("/register").headers["Location"] == "/"


def test_logout_clears_session(auth_client):
    response = auth_client.get("/logout")
    assert response.headers["Location"] == "/login"
    with auth_client.session_transaction() as sess:
        assert "username" not in sess
    assert auth_client.get("/").status_code == 302


def test_header_shows_connected_user(auth_client, test_user):
    html = auth_client.get("/information").get_data(as_text=True)
    assert test_user["username"] in html
    assert test_user["email"] in html


def test_full_register_login_logout_cycle(client):
    client.post("/register", data={"username": "cycle", "email": "cycle@example.com", "password": "secret123"})
    client.post("/login", data={"username": "cycle", "password": "secret123"})
    assert client.get("/").status_code == 200
    client.get("/logout")
    assert client.get("/").status_code == 302


@pytest.mark.xfail(strict=True, reason="BUG connu : redirection ouverte via le paramètre ?next= après connexion")
def test_login_next_param_does_not_redirect_to_external_site(client, test_user):
    response = client.post(
        "/login?next=https://site-malveillant.example",
        data={"username": test_user["username"], "password": test_user["password"]},
    )
    assert not response.headers["Location"].startswith("http")
