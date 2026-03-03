"""Tests for database connection module."""
import pytest
from unittest.mock import patch, MagicMock


def test_get_pool_returns_connection(monkeypatch):
    """get_pool() attempts connection with DATABASE_URL."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    import src.db as db_module
    db_module._pool = None
    with patch("src.db.psycopg.connect") as mock_connect:
        mock_connect.return_value = MagicMock()
        pool = db_module.get_pool()
        assert pool is not None
        mock_connect.assert_called_once()


def test_get_pool_raises_without_config(monkeypatch):
    """get_pool() raises ValueError when no database config is set."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DB_CONNECTION_NAME", raising=False)
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    import src.db as db_module
    db_module._pool = None
    with pytest.raises(ValueError, match="Database connection required"):
        db_module.get_pool()
