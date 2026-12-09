"""Tests E2E : parcours utilisateur réels dans Chromium."""
import json
import re

import pytest
from playwright.sync_api import expect

from tests.conftest import TEST_USER
from tests.e2e.conftest import login

pytestmark = pytest.mark.e2e


def test_anonymous_user_is_sent_to_login(page):
    page.goto("/video", wait_until="domcontentloaded")
    expect(page).to_have_url(re.compile(r"/login\?next="))
    expect(page.locator("h1")).to_have_text("Bienvenue !")


def test_login_with_wrong_password_shows_error(page):
    login(page, TEST_USER["username"], "mauvais-mot-de-passe")
    expect(page.locator(".alert-error")).to_have_text("Identifiants incorrects")
    expect(page).to_have_url(re.compile(r"/login"))


def test_login_lands_on_home(logged_in_page):
    expect(logged_in_page).to_have_url(re.compile(r"/$"))
    expect(logged_in_page.locator("h1.lp-hero-title")).to_contain_text("vidéos & images")


def test_register_then_login(page, live_server):
    page.goto("/register", wait_until="domcontentloaded")
    page.fill("#username", "e2e_nouveau")
    page.fill("#email", "e2e_nouveau@example.com")
    page.fill("#password", "secret123")
    page.click("button[type=submit]")

    expect(page).to_have_url(re.compile(r"/login$"))
    expect(page.locator(".alert-success")).to_contain_text("Compte créé avec succès")
    users = json.loads((live_server["data_dir"] / "users.json").read_text())
    assert "e2e_nouveau" in users

    login(page, "e2e_nouveau", "secret123")
    expect(page).to_have_url(re.compile(r"/$"))


def test_register_form_validates_in_browser(page):
    """Les attributs HTML (minlength, type=email) bloquent l'envoi du formulaire."""
    page.goto("/register", wait_until="domcontentloaded")
    page.fill("#username", "ab")
    page.fill("#email", "pas-un-email")
    page.fill("#password", "123")
    page.click("button[type=submit]")
    expect(page).to_have_url(re.compile(r"/register$"))


@pytest.mark.parametrize(
    "link_text, path, heading",
    [
        ("Information", "/information", "À propos de"),
        ("Contact", "/contact", "Contactez-"),
        ("Image", "/image", "Gestion des Images"),
    ],
)
def test_navbar_navigation(logged_in_page, link_text, path, heading):
    logged_in_page.locator("nav a.nav-link", has_text=link_text).first.click()
    expect(logged_in_page).to_have_url(re.compile(re.escape(path) + r"$"))
    expect(logged_in_page.locator("h1").first).to_contain_text(heading)


def test_upload_image_opens_editor(logged_in_page, png_file, live_server):
    page = logged_in_page
    page.goto("/image", wait_until="domcontentloaded")
    page.locator("form.upload-form input[type=file]").set_input_files(str(png_file))
    page.locator("form.upload-form [type=submit]").click()

    expect(page).to_have_url(re.compile(r"/image\?image=e2e_pixel\.png"))
    assert (live_server["data_dir"] / "images" / "e2e_pixel.png").exists()
    expect(page.locator("#editingCanvas")).to_be_attached()

    response = page.request.get("/images/e2e_pixel.png")
    assert response.ok


def test_logout(logged_in_page):
    page = logged_in_page
    page.goto("/logout", wait_until="domcontentloaded")
    expect(page).to_have_url(re.compile(r"/login$"))
    page.goto("/", wait_until="domcontentloaded")
    expect(page).to_have_url(re.compile(r"/login"))
