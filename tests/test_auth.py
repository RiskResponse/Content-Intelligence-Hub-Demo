"""Tests for src/auth.py"""
import pytest
import os
import bcrypt


def _is_bcrypt_hash(value: str) -> bool:
    return value.startswith("$2b$") or value.startswith("$2a$")


def test_create_authenticator_raises_without_secret_key(monkeypatch):
    """create_authenticator() must raise ValueError when AUTH_SECRET_KEY is not set."""
    monkeypatch.delenv("AUTH_SECRET_KEY", raising=False)

    # Patch config directly since it's already been imported
    import src.config as config
    monkeypatch.setattr(config, "AUTH_SECRET_KEY", None)

    from src.auth import create_authenticator
    with pytest.raises(ValueError, match="AUTH_SECRET_KEY"):
        create_authenticator()
