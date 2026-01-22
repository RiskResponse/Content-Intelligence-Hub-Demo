"""
Weaviate client initialization and connection management.
"""

import weaviate
from weaviate.classes.init import Auth
from src import config


def create_client() -> weaviate.WeaviateClient:
    """
    Create and return a Weaviate client connected to Weaviate Cloud.
    
    Returns:
        weaviate.WeaviateClient: Connected Weaviate client instance
        
    Raises:
        ValueError: If required configuration is missing
        ConnectionError: If unable to connect to Weaviate
    """
    # Validate configuration
    config.validate_config()
    
    try:
        # Connect to Weaviate Cloud with API key authentication
        client = weaviate.connect_to_weaviate_cloud(
            cluster_url=config.WEAVIATE_URL,
            auth_credentials=Auth.api_key(config.WEAVIATE_API_KEY),
            headers={
                "X-OpenAI-Api-Key": config.OPENAI_API_KEY
            }
        )
        
        # Verify connection
        if not client.is_ready():
            raise ConnectionError("Weaviate client is not ready")
        
        print(f"✓ Connected to Weaviate at {config.WEAVIATE_URL}")
        return client
        
    except Exception as e:
        raise ConnectionError(f"Failed to connect to Weaviate: {str(e)}")


def close_client(client: weaviate.WeaviateClient):
    """
    Close the Weaviate client connection.
    
    Args:
        client: Weaviate client instance to close
    """
    if client:
        client.close()
        print("✓ Weaviate client connection closed")


# Context manager support for clean resource management
class WeaviateClient:
    """Context manager wrapper for Weaviate client."""
    
    def __init__(self):
        self.client = None
    
    def __enter__(self) -> weaviate.WeaviateClient:
        self.client = create_client()
        return self.client
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        close_client(self.client)
        return False
