"""Tests unitaires des jetons d'acces (front separe, appli mobile)."""

import time

import jwt
import pytest

from server import config
from server.core import tokens


def test_issue_and_verify_roundtrip():
    token, ttl = tokens.issue("alice")
    assert ttl == config.API_TOKEN_TTL_SECONDS
    assert tokens.verify(token) == "alice"


def test_expired_token_is_rejected(monkeypatch):
    monkeypatch.setattr(config, "API_TOKEN_TTL_SECONDS", -10)
    token, _ = tokens.issue("alice")
    assert tokens.verify(token) is None


def test_token_signed_with_another_secret_is_rejected():
    forged = jwt.encode(
        {"sub": "alice", "aud": "goldfx-api", "exp": int(time.time()) + 60},
        "pas-la-bonne-cle-pas-la-bonne-cle-0000",
        algorithm="HS256",
    )
    assert tokens.verify(forged) is None


def test_token_for_another_audience_is_rejected():
    other = jwt.encode(
        {"sub": "alice", "aud": "autre-service", "exp": int(time.time()) + 60},
        config.SECRET_KEY,
        algorithm="HS256",
    )
    assert tokens.verify(other) is None


@pytest.mark.parametrize("garbage", ["", "abc", "a.b.c", "Bearer x"])
def test_garbage_is_rejected(garbage):
    assert tokens.verify(garbage) is None


def test_unsigned_token_is_rejected():
    unsigned = jwt.encode(
        {"sub": "alice", "aud": "goldfx-api", "exp": int(time.time()) + 60}, None, algorithm="none"
    )
    assert tokens.verify(unsigned) is None
