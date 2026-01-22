"""
Data ingestion script for loading marketing content into Weaviate.
Reads from sample_data/content.json and batch inserts with automatic vectorization.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
import weaviate
from weaviate.util import generate_uuid5
from src.weaviate_client import create_client, close_client
from src import config


def load_sample_data(file_path: str = "sample_data/content.json") -> List[Dict[str, Any]]:
    """
    Load sample content from JSON file.
    
    Args:
        file_path: Path to JSON file containing content array
        
    Returns:
        List of content dictionaries
        
    Raises:
        FileNotFoundError: If the file doesn't exist
        json.JSONDecodeError: If the file is not valid JSON
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(
            f"Sample data file not found: {file_path}\n"
            "Please create sample_data/content.json with your marketing content."
        )
    
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    if not isinstance(data, list):
        raise ValueError("JSON file must contain an array of content objects")
    
    print(f"✓ Loaded {len(data)} content items from {file_path}")
    return data


def validate_content(content: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate and normalize a content object.
    
    Args:
        content: Raw content dictionary
        
    Returns:
        Validated and normalized content dictionary
        
    Raises:
        ValueError: If required fields are missing or invalid
    """
    required_fields = ['title', 'body', 'content_type']
    missing = [field for field in required_fields if field not in content]
    
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")
    
    # Convert created_at to datetime if it's a string
    if 'created_at' in content and isinstance(content['created_at'], str):
        try:
            content['created_at'] = datetime.fromisoformat(content['created_at'].replace('Z', '+00:00'))
        except Exception as e:
            print(f"⚠ Warning: Invalid date format for '{content['title']}': {e}")
            content['created_at'] = datetime.now()
    
    # Ensure topics is a list
    if 'topics' in content and not isinstance(content['topics'], list):
        content['topics'] = [content['topics']]
    
    # Set defaults for optional fields
    content.setdefault('summary', '')
    content.setdefault('persona', 'general')
    content.setdefault('funnel_stage', 'awareness')
    content.setdefault('channel', 'website')
    content.setdefault('topics', [])
    content.setdefault('performance_score', 50)
    content.setdefault('url', '')
    content.setdefault('created_at', datetime.now())
    
    return content


def ingest_content(
    client: weaviate.WeaviateClient,
    content_items: List[Dict[str, Any]],
    batch_size: int = 10
) -> Dict[str, Any]:
    """
    Batch ingest content into Weaviate MarketingContent collection.
    
    Args:
        client: Connected Weaviate client
        content_items: List of content dictionaries
        batch_size: Number of items to insert per batch
        
    Returns:
        Dictionary with ingestion statistics
    """
    collection_name = config.MARKETING_CONTENT_COLLECTION
    collection = client.collections.get(collection_name)
    
    successful = 0
    failed = 0
    errors = []
    
    print(f"\n📥 Starting ingestion of {len(content_items)} items...")
    print(f"   Target collection: {collection_name}")
    print(f"   Batch size: {batch_size}")
    
    # Use context manager for automatic batching
    with collection.batch.dynamic() as batch:
        for idx, content in enumerate(content_items, 1):
            try:
                # Validate and normalize
                validated_content = validate_content(content.copy())
                
                # Generate deterministic UUID based on title
                # This allows re-running ingest without duplicates
                uuid = generate_uuid5(validated_content['title'])
                
                # Add to batch
                batch.add_object(
                    properties=validated_content,
                    uuid=uuid
                )
                
                successful += 1
                print(f"   [{idx}/{len(content_items)}] ✓ {validated_content['title'][:60]}")
                
            except Exception as e:
                failed += 1
                error_msg = f"Failed to ingest '{content.get('title', 'Unknown')}': {str(e)}"
                errors.append(error_msg)
                print(f"   [{idx}/{len(content_items)}] ✗ {error_msg}")
    
    # Summary
    print(f"\n{'='*70}")
    print(f"📊 Ingestion Summary:")
    print(f"   Successful: {successful}")
    print(f"   Failed: {failed}")
    print(f"   Total: {len(content_items)}")
    
    if errors:
        print(f"\n⚠ Errors:")
        for error in errors[:5]:  # Show first 5 errors
            print(f"   - {error}")
        if len(errors) > 5:
            print(f"   ... and {len(errors) - 5} more errors")
    
    return {
        "successful": successful,
        "failed": failed,
        "total": len(content_items),
        "errors": errors
    }


def clear_collection(client: weaviate.WeaviateClient):
    """
    Clear all objects from the MarketingContent collection.
    
    WARNING: This will delete all data!
    
    Args:
        client: Connected Weaviate client
    """
    collection_name = config.MARKETING_CONTENT_COLLECTION
    
    if not client.collections.exists(collection_name):
        print(f"⚠ Collection '{collection_name}' does not exist.")
        return
    
    try:
        collection = client.collections.get(collection_name)
        collection.data.delete_many(where=None)  # Delete all objects
        print(f"✓ Cleared all objects from '{collection_name}'")
    except Exception as e:
        raise RuntimeError(f"Failed to clear collection: {str(e)}")


if __name__ == "__main__":
    """CLI for data ingestion."""
    import sys
    
    client = None
    
    try:
        # Parse command line arguments
        command = sys.argv[1] if len(sys.argv) > 1 else "ingest"
        file_path = sys.argv[2] if len(sys.argv) > 2 else "sample_data/content.json"
        
        # Connect to Weaviate
        client = create_client()
        
        if command == "ingest":
            # Load and ingest data
            content_items = load_sample_data(file_path)
            result = ingest_content(client, content_items)
            
            # Exit with error if any failed
            if result['failed'] > 0:
                sys.exit(1)
                
        elif command == "clear":
            confirm = input("⚠ This will delete all content. Type 'yes' to confirm: ")
            if confirm.lower() == "yes":
                clear_collection(client)
            else:
                print("Cancelled.")
                
        else:
            print("Usage: python ingest.py [ingest|clear] [file_path]")
            print("\nCommands:")
            print("  ingest [file]  - Ingest content from JSON file (default: sample_data/content.json)")
            print("  clear          - Clear all content from collection")
            sys.exit(1)
    
    except FileNotFoundError as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        if client:
            close_client(client)
