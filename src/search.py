"""
Basic search functions for querying marketing content.
Provides hybrid search, filtering, and similarity search capabilities.
"""

from typing import List, Dict, Any, Optional
import weaviate
from weaviate.classes.query import Filter, MetadataQuery
from src import config


def hybrid_search(
    client: weaviate.WeaviateClient,
    query: str,
    limit: int = None,
    alpha: float = None,
    filters: Optional[Filter] = None
) -> List[Dict[str, Any]]:
    """
    Perform hybrid search combining BM25 keyword and vector semantic search.
    
    Args:
        client: Connected Weaviate client
        query: Search query string
        limit: Maximum number of results (default from config)
        alpha: Hybrid search weight (0=BM25 only, 1=vector only, 0.5=equal weight)
        filters: Optional Weaviate filter object
        
    Returns:
        List of result dictionaries with properties and metadata
    """
    limit = limit or config.DEFAULT_SEARCH_LIMIT
    alpha = alpha if alpha is not None else config.HYBRID_SEARCH_ALPHA
    
    collection = client.collections.get(config.MARKETING_CONTENT_COLLECTION)
    
    # Build query
    query_builder = collection.query.hybrid(
        query=query,
        limit=limit,
        alpha=alpha,
        return_metadata=MetadataQuery(score=True, explain_score=True)
    )
    
    # Add filters if provided
    if filters:
        query_builder = query_builder.where(filters)
    
    # Execute query
    response = query_builder.do()
    
    # Format results
    results = []
    for obj in response.objects:
        result = {
            "uuid": str(obj.uuid),
            "score": obj.metadata.score,
            "explain_score": obj.metadata.explain_score,
            **obj.properties
        }
        results.append(result)
    
    return results


def search_by_content_type(
    client: weaviate.WeaviateClient,
    query: str,
    content_type: str,
    limit: int = None
) -> List[Dict[str, Any]]:
    """
    Search content filtered by content type.
    
    Args:
        client: Connected Weaviate client
        query: Search query string
        content_type: blog, case_study, email, social_post, landing_page, whitepaper
        limit: Maximum number of results
        
    Returns:
        List of matching content items
    """
    filters = Filter.by_property("content_type").equal(content_type)
    return hybrid_search(client, query, limit=limit, filters=filters)


def search_by_persona(
    client: weaviate.WeaviateClient,
    query: str,
    persona: str,
    limit: int = None
) -> List[Dict[str, Any]]:
    """
    Search content filtered by target persona.
    
    Args:
        client: Connected Weaviate client
        query: Search query string
        persona: cto, cfo, developer, marketing_leader, etc.
        limit: Maximum number of results
        
    Returns:
        List of matching content items
    """
    filters = Filter.by_property("persona").equal(persona)
    return hybrid_search(client, query, limit=limit, filters=filters)


def search_by_funnel_stage(
    client: weaviate.WeaviateClient,
    query: str,
    funnel_stage: str,
    limit: int = None
) -> List[Dict[str, Any]]:
    """
    Search content filtered by funnel stage.
    
    Args:
        client: Connected Weaviate client
        query: Search query string
        funnel_stage: awareness, consideration, decision, retention
        limit: Maximum number of results
        
    Returns:
        List of matching content items
    """
    filters = Filter.by_property("funnel_stage").equal(funnel_stage)
    return hybrid_search(client, query, limit=limit, filters=filters)


def search_high_performers(
    client: weaviate.WeaviateClient,
    query: str,
    min_score: int = 70,
    limit: int = None
) -> List[Dict[str, Any]]:
    """
    Search high-performing content (performance_score >= threshold).
    
    Args:
        client: Connected Weaviate client
        query: Search query string
        min_score: Minimum performance score threshold (0-100)
        limit: Maximum number of results
        
    Returns:
        List of high-performing content items
    """
    filters = Filter.by_property("performance_score").greater_or_equal(min_score)
    return hybrid_search(client, query, limit=limit, filters=filters)


def get_content_by_id(
    client: weaviate.WeaviateClient,
    uuid: str
) -> Optional[Dict[str, Any]]:
    """
    Retrieve a single content item by UUID.
    
    Args:
        client: Connected Weaviate client
        uuid: UUID of the content item
        
    Returns:
        Content item dictionary or None if not found
    """
    collection = client.collections.get(config.MARKETING_CONTENT_COLLECTION)
    
    try:
        obj = collection.query.fetch_object_by_id(uuid)
        if obj:
            return {
                "uuid": str(obj.uuid),
                **obj.properties
            }
        return None
    except Exception:
        return None


def get_similar_content(
    client: weaviate.WeaviateClient,
    uuid: str,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Find similar content based on vector similarity.
    
    Args:
        client: Connected Weaviate client
        uuid: UUID of the source content item
        limit: Maximum number of similar items to return
        
    Returns:
        List of similar content items
    """
    collection = client.collections.get(config.MARKETING_CONTENT_COLLECTION)
    
    # Query for similar items using the source UUID
    response = collection.query.near_object(
        near_object=uuid,
        limit=limit + 1,  # +1 because source itself will be included
        return_metadata=MetadataQuery(distance=True)
    )
    
    # Format results and exclude the source item
    results = []
    for obj in response.objects:
        if str(obj.uuid) != uuid:  # Skip the source item
            result = {
                "uuid": str(obj.uuid),
                "distance": obj.metadata.distance,
                **obj.properties
            }
            results.append(result)
    
    return results[:limit]


def list_all_content(
    client: weaviate.WeaviateClient,
    limit: int = 100,
    offset: int = 0,
    filters: Optional[Filter] = None
) -> Dict[str, Any]:
    """
    List all content with pagination.
    
    Args:
        client: Connected Weaviate client
        limit: Number of items per page
        offset: Number of items to skip
        filters: Optional filter object
        
    Returns:
        Dictionary with items and pagination info
    """
    collection = client.collections.get(config.MARKETING_CONTENT_COLLECTION)
    
    # Build query
    query_builder = collection.query.fetch_objects(
        limit=limit,
        offset=offset
    )
    
    if filters:
        query_builder = query_builder.where(filters)
    
    response = query_builder.do()
    
    # Format results
    items = []
    for obj in response.objects:
        items.append({
            "uuid": str(obj.uuid),
            **obj.properties
        })
    
    # Get total count
    aggregate = collection.aggregate.over_all(total_count=True)
    total = aggregate.total_count
    
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(items)) < total
    }


def get_content_stats(client: weaviate.WeaviateClient) -> Dict[str, Any]:
    """
    Get aggregate statistics about the content collection.
    
    Args:
        client: Connected Weaviate client
        
    Returns:
        Dictionary with statistics
    """
    collection = client.collections.get(config.MARKETING_CONTENT_COLLECTION)
    
    # Get total count
    aggregate = collection.aggregate.over_all(total_count=True)
    total = aggregate.total_count
    
    # Get counts by content_type
    # Note: Weaviate v4 aggregate API is limited, so we'll fetch and count manually
    all_items = collection.query.fetch_objects(limit=1000).objects
    
    stats = {
        "total": total,
        "by_content_type": {},
        "by_persona": {},
        "by_funnel_stage": {},
        "by_channel": {}
    }
    
    # Count by various dimensions
    for obj in all_items:
        props = obj.properties
        
        # By content type
        ct = props.get('content_type', 'unknown')
        stats['by_content_type'][ct] = stats['by_content_type'].get(ct, 0) + 1
        
        # By persona
        persona = props.get('persona', 'unknown')
        stats['by_persona'][persona] = stats['by_persona'].get(persona, 0) + 1
        
        # By funnel stage
        stage = props.get('funnel_stage', 'unknown')
        stats['by_funnel_stage'][stage] = stats['by_funnel_stage'].get(stage, 0) + 1
        
        # By channel
        channel = props.get('channel', 'unknown')
        stats['by_channel'][channel] = stats['by_channel'].get(channel, 0) + 1
    
    return stats


if __name__ == "__main__":
    """CLI for testing search functions."""
    import sys
    from src.weaviate_client import create_client, close_client
    
    if len(sys.argv) < 2:
        print("Usage: python search.py <query>")
        print("\nExample: python search.py 'cloud migration for CTOs'")
        sys.exit(1)
    
    query = " ".join(sys.argv[1:])
    
    client = create_client()
    
    try:
        print(f"\n🔍 Searching for: '{query}'")
        print(f"{'='*70}\n")
        
        results = hybrid_search(client, query, limit=5)
        
        if not results:
            print("No results found.")
        else:
            for idx, result in enumerate(results, 1):
                print(f"{idx}. {result['title']}")
                print(f"   Type: {result['content_type']} | Persona: {result['persona']}")
                print(f"   Score: {result['score']:.4f}")
                print(f"   Summary: {result['summary'][:100]}...")
                print()
    
    finally:
        close_client(client)
