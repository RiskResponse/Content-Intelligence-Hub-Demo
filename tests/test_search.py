"""Tests for search module."""
import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture
def mock_conn():
    """Mock database connection with cursor context manager."""
    conn = MagicMock()
    cursor = MagicMock()
    conn.cursor.return_value.__enter__ = MagicMock(return_value=cursor)
    conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    return conn, cursor


def test_hybrid_search_returns_list(mock_conn):
    """hybrid_search() returns a list of result dicts."""
    conn, cursor = mock_conn
    cursor.fetchall.return_value = [
        {
            "id": "abc-123",
            "title": "Test",
            "body": "Body",
            "summary": "Summary",
            "content_type": "blog",
            "persona": "cto",
            "funnel_stage": "awareness",
            "channel": "website",
            "topics": ["ai"],
            "performance_score": 80,
            "url": "https://example.com",
            "created_at": None,
            "score": 0.85,
        }
    ]

    with patch("src.search.embed_text", return_value=[0.1] * 512):
        from src.search import hybrid_search
        results = hybrid_search(conn, "test query")
        assert len(results) == 1
        assert results[0]["uuid"] == "abc-123"
        assert "score" in results[0]


def test_get_content_by_id_returns_dict(mock_conn):
    """get_content_by_id() returns a content dict."""
    conn, cursor = mock_conn
    cursor.fetchone.return_value = {
        "id": "abc-123",
        "title": "Test",
        "body": "Body",
        "summary": "Summary",
        "content_type": "blog",
        "persona": "cto",
        "funnel_stage": "awareness",
        "channel": "website",
        "topics": ["ai"],
        "performance_score": 80,
        "url": "",
        "created_at": None,
    }

    from src.search import get_content_by_id
    result = get_content_by_id(conn, "abc-123")
    assert result is not None
    assert result["uuid"] == "abc-123"


def test_get_content_by_id_returns_none_for_missing(mock_conn):
    """get_content_by_id() returns None when content not found."""
    conn, cursor = mock_conn
    cursor.fetchone.return_value = None

    from src.search import get_content_by_id
    result = get_content_by_id(conn, "nonexistent")
    assert result is None


def test_get_top_performers_returns_sorted_list(mock_conn):
    """get_top_performers() returns items sorted by performance_score desc."""
    conn, cursor = mock_conn
    cursor.fetchall.return_value = [
        {
            "id": "aaa", "title": "Top", "body": "B", "summary": "S",
            "content_type": "blog", "persona": "cto", "funnel_stage": "awareness",
            "channel": "website", "topics": [], "performance_score": 95,
            "url": "", "created_at": None,
        },
        {
            "id": "bbb", "title": "Second", "body": "B", "summary": "S",
            "content_type": "email", "persona": "cfo", "funnel_stage": "decision",
            "channel": "email", "topics": [], "performance_score": 88,
            "url": "", "created_at": None,
        },
    ]

    from src.search import get_top_performers
    results = get_top_performers(conn, limit=5)
    assert len(results) == 2
    assert results[0]["uuid"] == "aaa"
    assert results[0]["performance_score"] == 95


def test_get_avg_performance_returns_number(mock_conn):
    """get_avg_performance() returns average score as a float."""
    conn, cursor = mock_conn
    cursor.fetchone.return_value = {"avg": 72.5}

    from src.search import get_avg_performance
    result = get_avg_performance(conn)
    assert result == 72.5
