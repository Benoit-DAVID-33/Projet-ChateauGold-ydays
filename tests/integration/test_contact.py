"""Tests d'intégration du formulaire de contact (Flask-Mail simulé)."""
import pytest

import app as app_module

pytestmark = pytest.mark.integration

FORM = {"name": "Alice", "email": "alice@example.com", "message": "Bonjour !"}


@pytest.fixture
def sent_mails(monkeypatch):
    outbox = []
    monkeypatch.setattr(app_module.mail, "send", outbox.append)
    return outbox


def test_contact_sends_email(auth_client, sent_mails):
    response = auth_client.post("/contact", data=FORM)
    assert response.status_code == 200
    assert len(sent_mails) == 1
    msg = sent_mails[0]
    assert "Alice" in msg.subject
    assert msg.reply_to == "alice@example.com"
    assert "Bonjour !" in msg.body


@pytest.mark.parametrize("missing", ["name", "email", "message"])
def test_contact_requires_all_fields(auth_client, sent_mails, missing):
    data = {k: v for k, v in FORM.items() if k != missing}
    response = auth_client.post("/contact", data=data)
    assert "Veuillez remplir tous les champs" in response.get_data(as_text=True)
    assert sent_mails == []


def test_contact_shows_error_when_smtp_fails(auth_client, monkeypatch):
    def broken(msg):
        raise ConnectionError("SMTP indisponible")

    monkeypatch.setattr(app_module.mail, "send", broken)
    response = auth_client.post("/contact", data=FORM)
    assert "SMTP indisponible" in response.get_data(as_text=True)


def test_contact_requires_login(client, sent_mails):
    response = client.post("/contact", data=FORM)
    assert response.status_code == 302
    assert sent_mails == []
