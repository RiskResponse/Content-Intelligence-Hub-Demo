"""
Weaviate schema definition for MarketingContent collection.
"""

import weaviate
from weaviate.classes.config import Configure, Property, DataType
from src import config


def create_schema(client: weaviate.WeaviateClient):
    """
    Create the MarketingContent collection in Weaviate with proper schema.
    
    The collection includes:
    - Text properties: title, body, summary, content_type, persona, funnel_stage, channel, url
    - Array property: topics
    - Numeric property: performance_score
    - Date property: created_at
    - Vectorization: OpenAI text-embedding-3-small on title, body, and summary
    
    Args:
        client: Connected Weaviate client instance
    """
    collection_name = config.MARKETING_CONTENT_COLLECTION
    
    # Check if collection already exists
    if client.collections.exists(collection_name):
        print(f"⚠ Collection '{collection_name}' already exists. Skipping creation.")
        return
    
    try:
        # Create collection with OpenAI vectorization
        client.collections.create(
            name=collection_name,
            description="Marketing content collection with semantic search capabilities",
            
            # Configure Weaviate vectorization
            vectorizer_config=Configure.Vectorizer.text2vec_weaviate(
                model=config.EMBEDDING_MODEL,
                vectorize_collection_name=False,
            ),
            
            # Configure generative search (for Query Agent)
            generative_config=Configure.Generative.openai(
                model=config.LLM_MODEL
            ),
            
            properties=[
                Property(
                    name="title",
                    data_type=DataType.TEXT,
                    description="Content title or headline",
                    vectorize_property_name=False,
                    skip_vectorization=False,  # Include in vectorization
                ),
                Property(
                    name="body",
                    data_type=DataType.TEXT,
                    description="Full content body",
                    vectorize_property_name=False,
                    skip_vectorization=False,  # Include in vectorization
                ),
                Property(
                    name="summary",
                    data_type=DataType.TEXT,
                    description="Short summary or description",
                    vectorize_property_name=False,
                    skip_vectorization=False,  # Include in vectorization
                ),
                Property(
                    name="content_type",
                    data_type=DataType.TEXT,
                    description="Type: blog, case_study, email, social_post, landing_page, whitepaper",
                    vectorize_property_name=False,
                    skip_vectorization=True,  # Metadata, don't vectorize
                ),
                Property(
                    name="persona",
                    data_type=DataType.TEXT,
                    description="Target persona: cto, cfo, developer, marketing_leader, etc.",
                    vectorize_property_name=False,
                    skip_vectorization=True,
                ),
                Property(
                    name="funnel_stage",
                    data_type=DataType.TEXT,
                    description="Funnel stage: awareness, consideration, decision, retention",
                    vectorize_property_name=False,
                    skip_vectorization=True,
                ),
                Property(
                    name="channel",
                    data_type=DataType.TEXT,
                    description="Distribution channel: website, linkedin, email, twitter, youtube",
                    vectorize_property_name=False,
                    skip_vectorization=True,
                ),
                Property(
                    name="topics",
                    data_type=DataType.TEXT_ARRAY,
                    description="Array of topic tags",
                    vectorize_property_name=False,
                    skip_vectorization=True,
                ),
                Property(
                    name="performance_score",
                    data_type=DataType.NUMBER,
                    description="Engagement/performance metric (0-100)",
                    vectorize_property_name=False,
                    skip_vectorization=True,
                ),
                Property(
                    name="url",
                    data_type=DataType.TEXT,
                    description="Source URL",
                    vectorize_property_name=False,
                    skip_vectorization=True,
                ),
                Property(
                    name="created_at",
                    data_type=DataType.DATE,
                    description="Publication date",
                    vectorize_property_name=False,
                    skip_vectorization=True,
                ),
            ]
        )
        
        print(f"✓ Collection '{collection_name}' created successfully")
        print(f"  - Vectorizer: Weaviate ({config.EMBEDDING_MODEL})")
        print(f"  - Generative: {config.LLM_MODEL}")
        print(f"  - Properties: 11 (3 vectorized: title, body, summary)")
        
    except Exception as e:
        raise RuntimeError(f"Failed to create collection: {str(e)}")


def delete_schema(client: weaviate.WeaviateClient):
    """
    Delete the MarketingContent collection from Weaviate.
    
    WARNING: This will delete all data in the collection!
    
    Args:
        client: Connected Weaviate client instance
    """
    collection_name = config.MARKETING_CONTENT_COLLECTION
    
    if not client.collections.exists(collection_name):
        print(f"⚠ Collection '{collection_name}' does not exist. Nothing to delete.")
        return
    
    try:
        client.collections.delete(collection_name)
        print(f"✓ Collection '{collection_name}' deleted successfully")
    except Exception as e:
        raise RuntimeError(f"Failed to delete collection: {str(e)}")


def get_collection_info(client: weaviate.WeaviateClient):
    """
    Get information about the MarketingContent collection.
    
    Args:
        client: Connected Weaviate client instance
        
    Returns:
        dict: Collection information including count and schema
    """
    collection_name = config.MARKETING_CONTENT_COLLECTION
    
    if not client.collections.exists(collection_name):
        return {"exists": False}
    
    try:
        collection = client.collections.get(collection_name)
        
        # Get object count
        aggregate_result = collection.aggregate.over_all(total_count=True)
        count = aggregate_result.total_count
        
        return {
            "exists": True,
            "name": collection_name,
            "count": count,
        }
    except Exception as e:
        return {"exists": True, "error": str(e)}


if __name__ == "__main__":
    """CLI for schema management."""
    import sys
    from src.weaviate_client import create_client, close_client
    
    if len(sys.argv) < 2:
        print("Usage: python schema.py [create|delete|info]")
        sys.exit(1)
    
    command = sys.argv[1].lower()
    
    client = create_client()
    
    try:
        if command == "create":
            create_schema(client)
        elif command == "delete":
            confirm = input("⚠ This will delete all data. Type 'yes' to confirm: ")
            if confirm.lower() == "yes":
                delete_schema(client)
            else:
                print("Cancelled.")
        elif command == "info":
            info = get_collection_info(client)
            print(f"\nCollection Info:")
            for key, value in info.items():
                print(f"  {key}: {value}")
        else:
            print(f"Unknown command: {command}")
            print("Available commands: create, delete, info")
    finally:
        close_client(client)
