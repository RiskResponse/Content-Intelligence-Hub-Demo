"""Tests for embedding module."""
import pytest
from unittest.mock import patch, MagicMock


def test_embed_text_returns_list_of_floats():
    """embed_text() returns a list of floats."""
    with patch("src.embeddings.voyageai") as mock_voyage:
        mock_client = MagicMock()
        mock_client.embed.return_value = MagicMock(embeddings=[[0.1, 0.2, 0.3]])
        mock_voyage.Client.return_value = mock_client

        import src.embeddings as emb
        emb._client = None

        result = emb.embed_text("test query")
        assert isinstance(result, list)
        assert all(isinstance(x, float) for x in result)


def test_embed_batch_returns_list_of_lists():
    """embed_batch() returns a list of embedding vectors."""
    with patch("src.embeddings.voyageai") as mock_voyage:
        mock_client = MagicMock()
        mock_client.embed.return_value = MagicMock(
            embeddings=[[0.1, 0.2], [0.3, 0.4]]
        )
        mock_voyage.Client.return_value = mock_client

        import src.embeddings as emb
        emb._client = None

        result = emb.embed_batch(["text one", "text two"])
        assert len(result) == 2
