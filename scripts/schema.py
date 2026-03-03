"""
PostgreSQL schema management for MarketingContent table.
Uses pgvector for vector search and tsvector for full-text search.
"""

from src.db import get_pool, close

CREATE_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS marketing_content (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    summary TEXT,
    content_type TEXT,
    persona TEXT,
    funnel_stage TEXT,
    channel TEXT,
    topics TEXT[],
    performance_score NUMERIC,
    url TEXT,
    created_at TIMESTAMPTZ,
    embedding vector(512),
    tsv tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(summary, '')), 'B') ||
        setweight(to_tsvector('english', coalesce(body, '')), 'C')
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_content_embedding
    ON marketing_content USING ivfflat (embedding vector_cosine_ops) WITH (lists = 10);
CREATE INDEX IF NOT EXISTS idx_content_tsv
    ON marketing_content USING gin(tsv);
CREATE INDEX IF NOT EXISTS idx_content_type
    ON marketing_content(content_type);
CREATE INDEX IF NOT EXISTS idx_content_persona
    ON marketing_content(persona);
CREATE INDEX IF NOT EXISTS idx_content_funnel
    ON marketing_content(funnel_stage);
"""

DROP_SQL = "DROP TABLE IF EXISTS marketing_content CASCADE;"


def create_schema(conn):
    """Create the marketing_content table and indexes."""
    with conn.cursor() as cur:
        cur.execute(CREATE_SQL)
    conn.commit()
    print("✓ Schema created (marketing_content table + indexes)")


def delete_schema(conn):
    """Drop the marketing_content table."""
    with conn.cursor() as cur:
        cur.execute(DROP_SQL)
    conn.commit()
    print("✓ Schema deleted (marketing_content table dropped)")


def get_collection_info(conn) -> dict:
    """Get table info including row count."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_name='marketing_content')"
        )
        row = cur.fetchone()
        exists = row["exists"] if isinstance(row, dict) else row[0]
        if not exists:
            return {"exists": False}
        cur.execute("SELECT count(*) AS cnt FROM marketing_content")
        row = cur.fetchone()
        count = row["cnt"] if isinstance(row, dict) else row[0]
    return {"exists": True, "name": "marketing_content", "count": count}


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python schema.py [create|delete|info]")
        sys.exit(1)

    command = sys.argv[1].lower()
    conn = get_pool()

    try:
        if command == "create":
            create_schema(conn)
        elif command == "delete":
            confirm = input("⚠ This will delete all data. Type 'yes' to confirm: ")
            if confirm.lower() == "yes":
                delete_schema(conn)
            else:
                print("Cancelled.")
        elif command == "info":
            info = get_collection_info(conn)
            print(f"\nTable Info:")
            for key, value in info.items():
                print(f"  {key}: {value}")
        else:
            print(f"Unknown command: {command}")
            sys.exit(1)
    finally:
        close()
