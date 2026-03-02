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


def test_get_credentials_hashes_plaintext_env_password(monkeypatch):
    """Plaintext passwords from env vars must be bcrypt-hashed before use."""
    monkeypatch.setenv("AUTH_ADMIN_PASSWORD", "plaintextpassword")
    monkeypatch.setenv("AUTH_USER_PASSWORD", "anotherplaintext")

    import src.auth as auth_module

    from src.auth import get_credentials
    creds = get_credentials()
    admin_pass = creds["credentials"]["usernames"]["admin"]["password"]
    assert _is_bcrypt_hash(admin_pass), f"Expected bcrypt hash, got: {admin_pass}"
    assert bcrypt.checkpw(b"plaintextpassword", admin_pass.encode()), "Hash does not match original password"


def test_get_credentials_accepts_pre_hashed_env_password(monkeypatch):
    """Pre-hashed bcrypt passwords from env vars must be passed through unchanged."""
    pre_hashed = bcrypt.hashpw(b"mypassword", bcrypt.gensalt()).decode()
    monkeypatch.setenv("AUTH_ADMIN_PASSWORD", pre_hashed)
    monkeypatch.setenv("AUTH_USER_PASSWORD", pre_hashed)

    import src.auth as auth_module

    from src.auth import get_credentials
    creds = get_credentials()
    assert creds["credentials"]["usernames"]["admin"]["password"] == pre_hashed


def test_get_credentials_env_vars_take_priority_over_yaml(monkeypatch, tmp_path):
    """Env vars must take priority over auth_config.yaml."""
    yaml_content = """
credentials:
  usernames:
    admin:
      name: YAML Admin
      password: $2b$12$yaml_hash_here
      email: yaml@example.com
      role: admin
cookie:
  name: test_cookie
  key: test_key
  expiry_days: 1
"""
    yaml_file = tmp_path / "auth_config.yaml"
    yaml_file.write_text(yaml_content)

    monkeypatch.setenv("AUTH_ADMIN_PASSWORD", "envpassword")
    monkeypatch.setenv("AUTH_USER_PASSWORD", "envpassword2")

    import src.auth as auth_module
    monkeypatch.setattr(auth_module, "_AUTH_CONFIG_PATH", str(yaml_file))

    from src.auth import get_credentials
    creds = get_credentials()
    # Should use env var path, not YAML — admin name must be "Admin User" not "YAML Admin"
    assert creds["credentials"]["usernames"]["admin"]["name"] == "Admin User"


def test_require_auth_preserves_function_metadata(monkeypatch):
    """require_auth must preserve the wrapped function's __name__ and __doc__."""
    import unittest.mock as mock
    monkeypatch.setattr("streamlit.session_state", {"authentication_status": True})

    from src.auth import require_auth

    @require_auth
    def my_view_function():
        """My view docstring."""
        pass

    assert my_view_function.__name__ == "my_view_function"
    assert my_view_function.__doc__ == "My view docstring."


def test_require_role_preserves_function_metadata(monkeypatch):
    """require_role must preserve the wrapped function's __name__ and __doc__."""
    import unittest.mock as mock
    monkeypatch.setattr("streamlit.session_state", {
        "authentication_status": True,
        "username": "admin",
        "name": "Admin User"
    })

    from src.auth import require_role

    @require_role("admin")
    def admin_only_view():
        """Admin only docstring."""
        pass

    assert admin_only_view.__name__ == "admin_only_view"
    assert admin_only_view.__doc__ == "Admin only docstring."
