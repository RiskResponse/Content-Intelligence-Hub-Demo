"""
Data ingestion script for loading marketing content into PostgreSQL.
Reads from sample_data/content.json, generates Voyage AI embeddings,
and batch inserts with pgvector.
"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

from src.db import get_pool, close
from src.embeddings import embed_batch
from src import config


def load_sample_data(file_path: str = "sample_data/content.json") -> List[Dict[str, Any]]:
    """Load sample content from JSON file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Sample data file not found: {file_path}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("JSON file must contain an array of content objects")

    print(f"✓ Loaded {len(data)} content items from {file_path}")
    return data


def validate_content(content: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and normalize a content object."""
    required_fields = ["title", "body", "content_type"]
    missing = [f for f in required_fields if f not in content]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")

    if "created_at" in content and isinstance(content["created_at"], str):
        try:
            content["created_at"] = datetime.fromisoformat(
                content["created_at"].replace("Z", "+00:00")
            )
        except Exception:
            content["created_at"] = datetime.now()

    if "topics" in content and not isinstance(content["topics"], list):
        content["topics"] = [content["topics"]]

    content.setdefault("summary", "")
    content.setdefault("persona", "general")
    content.setdefault("funnel_stage", "awareness")
    content.setdefault("channel", "website")
    content.setdefault("topics", [])
    content.setdefault("performance_score", 50)
    content.setdefault("url", "")
    content.setdefault("created_at", datetime.now())

    return content


def _deterministic_uuid(title: str) -> str:
    """Generate deterministic UUID from title."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, title))


def ingest_content(
    conn, content_items: List[Dict[str, Any]], batch_size: int = 10
) -> Dict[str, Any]:
    """Batch ingest content with Voyage AI embeddings."""
    successful = 0
    failed = 0
    errors = []

    print(f"\n📥 Starting ingestion of {len(content_items)} items...")

    for i in range(0, len(content_items), batch_size):
        batch = content_items[i : i + batch_size]
        validated = []

        for content in batch:
            try:
                validated.append(validate_content(content.copy()))
            except Exception as e:
                failed += 1
                errors.append(str(e))

        if not validated:
            continue

        # Generate embeddings for the batch
        texts = [
            f"{c['title']} {c.get('summary', '')} {c['body']}" for c in validated
        ]
        try:
            embeddings = embed_batch(texts)
        except Exception as e:
            failed += len(validated)
            errors.append(f"Embedding error: {e}")
            continue

        # Insert batch
        with conn.cursor() as cur:
            for content, embedding in zip(validated, embeddings):
                try:
                    content_id = _deterministic_uuid(content["title"])
                    cur.execute(
                        """
                        INSERT INTO marketing_content
                            (id, title, body, summary, content_type, persona,
                             funnel_stage, channel, topics, performance_score,
                             url, created_at, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
                        ON CONFLICT (id) DO UPDATE SET
                            body = EXCLUDED.body,
                            summary = EXCLUDED.summary,
                            embedding = EXCLUDED.embedding
                        """,
                        [
                            content_id,
                            content["title"],
                            content["body"],
                            content.get("summary", ""),
                            content["content_type"],
                            content["persona"],
                            content["funnel_stage"],
                            content["channel"],
                            content["topics"],
                            content["performance_score"],
                            content["url"],
                            content["created_at"],
                            str(embedding),
                        ],
                    )
                    successful += 1
                    print(f"  ✓ {content['title'][:60]}")
                except Exception as e:
                    failed += 1
                    errors.append(f"Insert error for '{content['title']}': {e}")

        conn.commit()

    print(f"\n📊 Ingestion Summary: {successful} ok, {failed} failed")
    return {"successful": successful, "failed": failed, "total": len(content_items), "errors": errors}


def clear_collection(conn):
    """Delete all rows from marketing_content."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM marketing_content")
    conn.commit()
    print("✓ All content deleted")


if __name__ == "__main__":
    import sys

    command = sys.argv[1] if len(sys.argv) > 1 else "ingest"
    file_path = sys.argv[2] if len(sys.argv) > 2 else "sample_data/content.json"

    conn = get_pool()
    try:
        if command == "ingest":
            items = load_sample_data(file_path)
            result = ingest_content(conn, items)
            if result["failed"] > 0:
                sys.exit(1)
        elif command == "clear":
            confirm = input("⚠ Delete all content? Type 'yes': ")
            if confirm.lower() == "yes":
                clear_collection(conn)
        else:
            print("Usage: python ingest.py [ingest|clear] [file_path]")
            sys.exit(1)
    finally:
        close()
