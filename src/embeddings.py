"""
Embedding generation using Voyage AI.
Provides text embedding for search queries and content ingestion.
"""

import voyageai
from src import config

_client = None


def _get_client():
    """Get or create Voyage AI client."""
    global _client
    if _client is None:
        _client = voyageai.Client(api_key=config.VOYAGE_API_KEY)
    return _client


def embed_text(text: str) -> list[float]:
    """
    Generate embedding for a single text string.

    Args:
        text: Text to embed

    Returns:
        List of floats (embedding vector)
    """
    client = _get_client()
    result = client.embed([text], model=config.EMBEDDING_MODEL, input_type="query")
    return result.embeddings[0]


def embed_batch(texts: list[str], input_type: str = "document") -> list[list[float]]:
    """
    Generate embeddings for a batch of texts.

    Args:
        texts: List of texts to embed
        input_type: "document" for ingestion, "query" for search

    Returns:
        List of embedding vectors
    """
    client = _get_client()
    result = client.embed(texts, model=config.EMBEDDING_MODEL, input_type=input_type)
    return result.embeddings
