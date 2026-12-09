"""Tests unitaires des fonctions utilitaires de backend/app.py."""
import json

import pytest

import app as app_module

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("filename", ["a.jpg", "a.JPEG", "a.png", "a.gif", "a.bmp", "a.webp", "a.svg"])
def test_is_image_true_for_image_extensions(filename):
    assert app_module.is_image(filename)
    assert not app_module.is_video(filename)
    assert app_module.allowed_file(filename)


@pytest.mark.parametrize("filename", ["a.mp4", "a.AVI", "a.mov", "a.mkv", "a.webm"])
def test_is_video_true_for_video_extensions(filename):
    assert app_module.is_video(filename)
    assert not app_module.is_image(filename)
    assert app_module.allowed_file(filename)


@pytest.mark.parametrize("filename", ["script.py", "doc.pdf", "archive.zip", "noextension", "", ".", "image.png.exe"])
def test_rejected_files(filename):
    assert not app_module.allowed_file(filename)
    assert not app_module.is_image(filename)
    assert not app_module.is_video(filename)


def test_extension_is_taken_after_last_dot():
    assert app_module.is_video("my.photo.mp4")
    assert app_module.is_image("my.video.jpg")


def test_load_users_returns_empty_dict_when_file_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "USERS_FILE", str(tmp_path / "absent.json"))
    assert app_module.load_users() == {}


def test_save_then_load_users_roundtrip(tmp_path, monkeypatch):
    users_file = tmp_path / "users.json"
    monkeypatch.setattr(app_module, "USERS_FILE", str(users_file))
    users = {"alice": {"email": "alice@example.com", "password": "hash"}}

    app_module.save_users(users)

    assert json.loads(users_file.read_text()) == users
    assert app_module.load_users() == users


def test_login_required_redirects_anonymous_user(client):
    response = client.get("/information")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    assert "next=" in response.headers["Location"]


def test_login_required_lets_authenticated_user_through(auth_client):
    assert auth_client.get("/information").status_code == 200


def test_context_processor_injects_user_email(flask_app, test_user):
    with flask_app.test_request_context():
        from flask import session

        session["username"] = test_user["username"]
        assert app_module.inject_user() == {"user_email": test_user["email"]}


def test_context_processor_empty_when_logged_out(flask_app):
    with flask_app.test_request_context():
        assert app_module.inject_user() == {"user_email": ""}
