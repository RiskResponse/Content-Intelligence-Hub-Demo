# pgvector Migration Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace Weaviate Cloud with Cloud SQL PostgreSQL + pgvector + Voyage AI embeddings for the Content Intelligence Hub.

**Architecture:** Streamlit app connects to Cloud SQL Postgres (pgvector for vector search, tsvector for BM25). Voyage AI generates embeddings on ingest and search. Custom LLM agent replaces Weaviate QueryAgent for natural language discovery.

**Tech Stack:** PostgreSQL 15 + pgvector, psycopg 3, Voyage AI SDK, Cloud SQL (GCP), existing LangGraph + OpenAI + Streamlit stack.

**Design doc:** `docs/plans/2026-03-03-pgvector-migration-design.md`

---

### Task 1: Infrastructure — Create Cloud SQL Instance

**Files:**
- No code files — GCP infrastructure only

**Step 1: Create the Cloud SQL Postgres instance**

Run:
```bash
gcloud sql instances create content-intel-hub-db \
  --database-version=POSTGRES_15 \
  --tier=db-f1-micro \
  --region=us-central1 \
  --project=content-intel-hub-prod \
  --database-flags=cloudsql.enable_pgvector=on \
  --storage-size=10 \
  --storage-auto-increase \
  --availability-type=zonal
```

Expected: Instance creation starts (takes 3-5 minutes).

**Step 2: Create the database and user**

```bash
gcloud sql databases create content_intel_hub \
  --instance=content-intel-hub-db \
  --project=content-intel-hub-prod
```

```bash
# Generate a secure password
DB_PASSWORD=$(python3 -c "import secrets; print(secrets.token_urlsafe(24))")
echo "Save this password: $DB_PASSWORD"

gcloud sql users create app_user \
  --instance=content-intel-hub-db \
  --password="$DB_PASSWORD" \
  --project=content-intel-hub-prod
```

**Step 3: Store credentials in Secret Manager**

```bash
# Store the database password
echo -n "$DB_PASSWORD" | gcloud secrets create db-password \
  --data-file=- \
  --project=content-intel-hub-prod

# Store the connection name
gcloud sql instances describe content-intel-hub-db \
  --project=content-intel-hub-prod \
  --format='value(connectionName)' | \
  gcloud secrets create db-connection-name \
  --data-file=- \
  --project=content-intel-hub-prod
```

**Step 4: Create a Voyage AI API key**

1. Go to https://dash.voyageai.com/
2. Create an API key
3. Store it:

```bash
echo -n "YOUR_VOYAGE_API_KEY" | gcloud secrets create voyage-api-key \
  --data-file=- \
  --project=content-intel-hub-prod
```

**Step 5: Verify the instance is ready**

```bash
gcloud sql instances describe content-intel-hub-db \
  --project=content-intel-hub-prod \
  --format='value(state)'
```

Expected: `RUNNABLE`

---

### Task 2: Update Dependencies and Configuration

**Files:**
- Modify: `requirements.txt`
- Modify: `src/config.py`
- Modify: `.env.example`

**Step 1: Update requirements.txt**

Replace `weaviate-client[agents]>=4.4.0` with postgres and voyage dependencies:

```python
# requirements.txt — replace line 2:
# OLD: weaviate-client[agents]>=4.4.0
# NEW:
psycopg[binary]>=3.1.0
voyageai>=0.3.0
cloud-sql-python-connector[pg8000]>=1.0.0
```

Keep all other dependencies unchanged.

**Step 2: Update src/config.py**

Replace the Weaviate section (lines 22-27) with Postgres + Voyage config:

```python
# Replace lines 22-27:
# ============================================================================
# Database Configuration (Cloud SQL PostgreSQL + pgvector)
# ============================================================================
DATABASE_URL = os.getenv("DATABASE_URL")  # Full connection string for local dev
DB_USER = os.getenv("DB_USER", "app_user")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME", "content_intel_hub")
DB_CONNECTION_NAME = os.getenv("DB_CONNECTION_NAME")  # Cloud SQL instance connection name

# ============================================================================
# Voyage AI Configuration (Embeddings)
# ============================================================================
VOYAGE_API_KEY = os.getenv("VOYAGE_API_KEY")
```

Replace the Embedding section (lines 46-50):

```python
# ============================================================================
# Embedding Configuration
# ============================================================================
EMBEDDING_MODEL = "voyage-3-lite"
EMBEDDING_DIMENSIONS = 512
```

Update `validate_config()` (lines 72-90) — replace `WEAVIATE_URL` and `WEAVIATE_API_KEY` with new required vars:

```python
def validate_config():
    """Validate that all required environment variables are set."""
    required_vars = {
        "OPENAI_API_KEY": OPENAI_API_KEY,
        "AUTH_SECRET_KEY": AUTH_SECRET_KEY,
        "VOYAGE_API_KEY": VOYAGE_API_KEY,
    }

    # Need either DATABASE_URL or DB_CONNECTION_NAME + DB_PASSWORD
    if not DATABASE_URL and not (DB_CONNECTION_NAME and DB_PASSWORD):
        raise ValueError(
            "Database connection required. Set either:\n"
            "  - DATABASE_URL (for local development)\n"
            "  - DB_CONNECTION_NAME + DB_PASSWORD (for Cloud SQL)"
        )

    missing = [key for key, value in required_vars.items() if not value]

    if missing:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing)}\n"
            "For local development: Create a .env file based on .env.example\n"
            "For Cloud Run: Ensure secrets are configured correctly"
        )

    return True
```

Update `get_config_summary()` — replace weaviate_url with database info:

```python
def get_config_summary() -> dict:
    """Get a summary of configuration (for debugging, no secrets)."""
    return {
        "app_name": APP_NAME,
        "app_version": APP_VERSION,
        "gcp_project": GCP_PROJECT_ID,
        "gcp_region": GCP_REGION,
        "database": DB_NAME,
        "db_connection": DB_CONNECTION_NAME[:30] + "..." if DB_CONNECTION_NAME else "local",
        "collection": MARKETING_CONTENT_COLLECTION,
        "llm_model": LLM_MODEL,
        "embedding_model": EMBEDDING_MODEL,
        "is_cloud_run": is_cloud_run(),
        "debug_mode": DEBUG_MODE,
    }
```

**Step 3: Update .env.example**

Replace the Weaviate section with:

```
# =============================================================================
# Database Configuration (Cloud SQL PostgreSQL + pgvector)
# =============================================================================
# For local development, use DATABASE_URL:
DATABASE_URL=postgresql://app_user:password@localhost:5432/content_intel_hub
# For Cloud SQL (Cloud Run), use these instead:
# DB_CONNECTION_NAME=project:region:instance
# DB_USER=app_user
# DB_PASSWORD=your-db-password
# DB_NAME=content_intel_hub

# =============================================================================
# Voyage AI Configuration (Embeddings)
# =============================================================================
VOYAGE_API_KEY=your-voyage-ai-api-key
```

**Step 4: Run a quick sanity check**

```bash
cd /Users/jm/Projects/Content-Intelligence-Hub-Demo
pip install psycopg[binary] voyageai cloud-sql-python-connector[pg8000]
python -c "import psycopg; import voyageai; print('Dependencies OK')"
```

Expected: `Dependencies OK`

**Step 5: Commit**

```bash
git add requirements.txt src/config.py .env.example
git commit -m "chore: replace weaviate deps with psycopg, voyageai, cloud-sql-connector"
```

---

### Task 3: Database Connection Module

**Files:**
- Create: `src/db.py`
- Remove: `src/weaviate_client.py` (defer removal to Task 9)
- Test: `tests/test_db.py`

**Step 1: Write the failing test**

Create `tests/test_db.py`:

```python
"""Tests for database connection module."""
import pytest
from unittest.mock import patch, MagicMock


def test_get_pool_returns_connection_pool(monkeypatch):
    """get_pool() returns a psycopg connection pool."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    # Clear any cached pool
    import src.db as db_module
    db_module._pool = None
    pool = db_module.get_pool()
    assert pool is not None


def test_get_pool_raises_without_config(monkeypatch):
    """get_pool() raises ValueError when no database config is set."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DB_CONNECTION_NAME", raising=False)
    import src.db as db_module
    db_module._pool = None
    with pytest.raises(ValueError, match="Database connection required"):
        db_module.get_pool()
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_db.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'src.db'`

**Step 3: Write the database connection module**

Create `src/db.py`:

```python
"""
Database connection management for Content Intelligence Hub.
Connects to Cloud SQL PostgreSQL with pgvector support.
"""

import psycopg
from psycopg.rows import dict_row
from src import config

_pool = None


def get_pool():
    """
    Get or create a database connection pool.

    Uses DATABASE_URL for local dev, Cloud SQL connector for production.

    Returns:
        Connection pool (or single connection for simplicity)

    Raises:
        ValueError: If no database configuration is available
    """
    global _pool
    if _pool is not None:
        return _pool

    if config.DATABASE_URL:
        _pool = psycopg.connect(config.DATABASE_URL, row_factory=dict_row)
        return _pool

    if config.DB_CONNECTION_NAME and config.DB_PASSWORD:
        from google.cloud.sql.connector import Connector

        connector = Connector()

        def getconn():
            return connector.connect(
                config.DB_CONNECTION_NAME,
                "pg8000",
                user=config.DB_USER,
                password=config.DB_PASSWORD,
                db=config.DB_NAME,
            )

        conn = getconn()
        _pool = psycopg.connect(
            f"postgresql://{config.DB_USER}:{config.DB_PASSWORD}@/{config.DB_NAME}",
            row_factory=dict_row,
        )
        return _pool

    raise ValueError(
        "Database connection required. Set either:\n"
        "  - DATABASE_URL (for local development)\n"
        "  - DB_CONNECTION_NAME + DB_PASSWORD (for Cloud SQL)"
    )


def close():
    """Close the database connection."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
        print("✓ Database connection closed")
```

Note: For Cloud Run, we'll use the Cloud SQL Auth Proxy via Unix socket. The `DATABASE_URL` will be set to use the Unix socket path. This simplifies the connection code — we can just use `DATABASE_URL` everywhere. Simplify `get_pool()` after confirming Cloud SQL proxy setup in Task 1.

**Step 4: Run test to verify it passes**

```bash
pytest tests/test_db.py -v
```

Expected: PASS (the DATABASE_URL test connects; the missing-config test raises ValueError)

Note: The DATABASE_URL test may fail if no local Postgres is running. That's acceptable — adjust test to mock the connection if needed:

```python
def test_get_pool_returns_connection_pool(monkeypatch):
    """get_pool() attempts connection with DATABASE_URL."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    import src.db as db_module
    db_module._pool = None
    # Mock psycopg.connect since we may not have a local DB
    with patch("src.db.psycopg.connect") as mock_connect:
        mock_connect.return_value = MagicMock()
        pool = db_module.get_pool()
        assert pool is not None
        mock_connect.assert_called_once()
```

**Step 5: Commit**

```bash
git add src/db.py tests/test_db.py
git commit -m "feat: add PostgreSQL connection module (src/db.py)"
```

---

### Task 4: Embedding Module

**Files:**
- Create: `src/embeddings.py`
- Test: `tests/test_embeddings.py`

**Step 1: Write the failing test**

Create `tests/test_embeddings.py`:

```python
"""Tests for embedding module."""
import pytest
from unittest.mock import patch, MagicMock


def test_embed_text_returns_list_of_floats():
    """embed_text() returns a list of floats."""
    with patch("src.embeddings.voyageai") as mock_voyage:
        mock_client = MagicMock()
        mock_client.embed.return_value = MagicMock(embeddings=[[0.1, 0.2, 0.3]])
        mock_voyage.Client.return_value = mock_client

        from src.embeddings import embed_text
        # Reset cached client
        import src.embeddings as emb
        emb._client = None

        result = embed_text("test query")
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

        from src.embeddings import embed_batch
        import src.embeddings as emb
        emb._client = None

        result = embed_batch(["text one", "text two"])
        assert len(result) == 2
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_embeddings.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'src.embeddings'`

**Step 3: Write the embedding module**

Create `src/embeddings.py`:

```python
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
```

**Step 4: Run test to verify it passes**

```bash
pytest tests/test_embeddings.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/embeddings.py tests/test_embeddings.py
git commit -m "feat: add Voyage AI embedding module (src/embeddings.py)"
```

---

### Task 5: Database Schema Script

**Files:**
- Modify: `scripts/schema.py` (full rewrite)

**Step 1: Rewrite scripts/schema.py**

```python
"""
PostgreSQL schema management for MarketingContent table.
Uses pgvector for vector search and tsvector for full-text search.
"""

import psycopg
from src import config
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
        exists = cur.fetchone()[0]
        if not exists:
            return {"exists": False}
        cur.execute("SELECT count(*) FROM marketing_content")
        count = cur.fetchone()[0]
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
```

**Step 2: Verify syntax is valid**

```bash
python -c "import ast; ast.parse(open('scripts/schema.py').read()); print('Syntax OK')"
```

Expected: `Syntax OK`

**Step 3: Commit**

```bash
git add scripts/schema.py
git commit -m "feat: rewrite schema.py for PostgreSQL + pgvector"
```

---

### Task 6: Rewrite Search Module

**Files:**
- Modify: `src/search.py` (full rewrite)
- Test: `tests/test_search.py`

**Step 1: Write the failing test**

Create `tests/test_search.py`:

```python
"""Tests for search module."""
import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture
def mock_conn():
    """Mock database connection."""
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

    with patch("src.search.get_pool", return_value=conn), \
         patch("src.search.embed_text", return_value=[0.1] * 512):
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
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_search.py -v
```

Expected: FAIL (imports still reference weaviate)

**Step 3: Rewrite src/search.py**

```python
"""
Search functions for querying marketing content.
Uses PostgreSQL pgvector for semantic search and tsvector for BM25 keyword search.
"""

from typing import List, Dict, Any, Optional
from src import config
from src.db import get_pool
from src.embeddings import embed_text

# Column list for SELECT queries (excludes embedding and tsv)
_COLUMNS = (
    "id, title, body, summary, content_type, persona, funnel_stage, "
    "channel, topics, performance_score, url, created_at"
)


def _row_to_dict(row: dict) -> dict:
    """Convert a database row to a result dict with uuid key."""
    result = dict(row)
    result["uuid"] = str(result.pop("id"))
    return result


def hybrid_search(
    conn,
    query: str,
    limit: int = None,
    alpha: float = None,
    filters: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Hybrid search combining BM25 keyword and vector semantic search.

    Args:
        conn: Database connection
        query: Search query string
        limit: Maximum results (default from config)
        alpha: 0=BM25 only, 1=vector only, 0.5=equal blend
        filters: Optional dict of {column: value} filters

    Returns:
        List of result dicts with score
    """
    limit = limit or config.DEFAULT_SEARCH_LIMIT
    alpha = alpha if alpha is not None else config.HYBRID_SEARCH_ALPHA

    query_embedding = embed_text(query)

    # Build WHERE clause from filters
    where_parts = []
    params: list = []
    if filters:
        for col, val in filters.items():
            if col == "performance_score_gte":
                where_parts.append(f"performance_score >= %s")
                params.append(val)
            else:
                where_parts.append(f"{col} = %s")
                params.append(val)

    where_sql = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Hybrid search: blend BM25 rank with vector cosine similarity
    # ts_rank returns ~0-1 for BM25, cosine similarity (1 - distance) is 0-1
    sql = f"""
        SELECT {_COLUMNS},
            (1 - (embedding <=> %s::vector)) * %s +
            ts_rank_cd(tsv, plainto_tsquery('english', %s)) * %s
            AS score
        FROM marketing_content
        {where_sql}
        ORDER BY score DESC
        LIMIT %s
    """

    all_params = [str(query_embedding), alpha, query, (1 - alpha)] + params + [limit]

    with conn.cursor() as cur:
        cur.execute(sql, all_params)
        rows = cur.fetchall()

    return [_row_to_dict(row) for row in rows]


def search_by_content_type(
    conn, query: str, content_type: str, limit: int = None
) -> List[Dict[str, Any]]:
    """Search filtered by content type."""
    return hybrid_search(conn, query, limit=limit, filters={"content_type": content_type})


def search_by_persona(
    conn, query: str, persona: str, limit: int = None
) -> List[Dict[str, Any]]:
    """Search filtered by persona."""
    return hybrid_search(conn, query, limit=limit, filters={"persona": persona})


def search_by_funnel_stage(
    conn, query: str, funnel_stage: str, limit: int = None
) -> List[Dict[str, Any]]:
    """Search filtered by funnel stage."""
    return hybrid_search(conn, query, limit=limit, filters={"funnel_stage": funnel_stage})


def search_high_performers(
    conn, query: str, min_score: int = 70, limit: int = None
) -> List[Dict[str, Any]]:
    """Search high-performing content."""
    return hybrid_search(
        conn, query, limit=limit, filters={"performance_score_gte": min_score}
    )


def get_content_by_id(conn, uuid: str) -> Optional[Dict[str, Any]]:
    """Retrieve a single content item by UUID."""
    sql = f"SELECT {_COLUMNS} FROM marketing_content WHERE id = %s"
    with conn.cursor() as cur:
        cur.execute(sql, [uuid])
        row = cur.fetchone()
    if row is None:
        return None
    return _row_to_dict(row)


def get_similar_content(
    conn, uuid: str, limit: int = 5
) -> List[Dict[str, Any]]:
    """Find similar content by vector distance."""
    sql = f"""
        SELECT {_COLUMNS},
            (embedding <=> (SELECT embedding FROM marketing_content WHERE id = %s)) AS distance
        FROM marketing_content
        WHERE id != %s
        ORDER BY distance ASC
        LIMIT %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, [uuid, uuid, limit])
        rows = cur.fetchall()

    results = []
    for row in rows:
        result = _row_to_dict(row)
        result["distance"] = row["distance"]
        results.append(result)
    return results


def list_all_content(
    conn,
    limit: int = 100,
    offset: int = 0,
    filters: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """List content with pagination and optional filters."""
    where_parts = []
    params: list = []
    if filters:
        for col, val in filters.items():
            where_parts.append(f"{col} = %s")
            params.append(val)

    where_sql = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Get items
    sql = f"""
        SELECT {_COLUMNS} FROM marketing_content
        {where_sql}
        ORDER BY created_at DESC NULLS LAST
        LIMIT %s OFFSET %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, params + [limit, offset])
        rows = cur.fetchall()

        # Get total count
        count_sql = f"SELECT count(*) AS cnt FROM marketing_content {where_sql}"
        cur.execute(count_sql, params)
        total = cur.fetchone()["cnt"]

    items = [_row_to_dict(row) for row in rows]
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + len(items)) < total,
    }


def get_content_stats(conn) -> Dict[str, Any]:
    """Get aggregate statistics using SQL GROUP BY."""
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) AS cnt FROM marketing_content")
        total = cur.fetchone()["cnt"]

        stats = {
            "total": total,
            "by_content_type": {},
            "by_persona": {},
            "by_funnel_stage": {},
            "by_channel": {},
        }

        for dimension in ["content_type", "persona", "funnel_stage", "channel"]:
            cur.execute(
                f"SELECT {dimension}, count(*) AS cnt FROM marketing_content "
                f"GROUP BY {dimension} ORDER BY cnt DESC"
            )
            stats[f"by_{dimension}"] = {
                row[dimension]: row["cnt"] for row in cur.fetchall()
            }

    return stats
```

**Step 4: Run tests**

```bash
pytest tests/test_search.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/search.py tests/test_search.py
git commit -m "feat: rewrite search.py for PostgreSQL + pgvector hybrid search"
```

---

### Task 7: Rewrite Ingest Script

**Files:**
- Modify: `scripts/ingest.py` (full rewrite)

**Step 1: Rewrite scripts/ingest.py**

```python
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
    """Generate deterministic UUID from title (matches Weaviate's generate_uuid5)."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, title))


def ingest_content(
    conn, content_items: List[Dict[str, Any]], batch_size: int = 10
) -> Dict[str, Any]:
    """Batch ingest content with Voyage AI embeddings."""
    successful = 0
    failed = 0
    errors = []

    print(f"\n📥 Starting ingestion of {len(content_items)} items...")

    # Process in batches for embedding API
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
```

**Step 2: Verify syntax**

```bash
python -c "import ast; ast.parse(open('scripts/ingest.py').read()); print('Syntax OK')"
```

**Step 3: Commit**

```bash
git add scripts/ingest.py
git commit -m "feat: rewrite ingest.py for PostgreSQL + Voyage AI embeddings"
```

---

### Task 8: Rewrite Query Agent

**Files:**
- Modify: `src/agents/query_agent.py` (full rewrite)
- Modify: `src/agents/tools.py` (update imports)

**Step 1: Rewrite src/agents/query_agent.py**

```python
"""
LLM-based Query Agent for natural language content discovery.
Replaces Weaviate QueryAgent with a custom implementation that:
1. Uses an LLM to extract search terms and filters from natural language
2. Builds and executes hybrid search queries
3. Generates a natural language answer grounded in results
"""

import json
from typing import Dict, Any, List, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from src import config
from src import search

FILTER_EXTRACTION_PROMPT = """You are a search query analyzer for a marketing content library.

Given a user's natural language query, extract:
1. search_terms: The core topic/keywords to search for (remove filter words)
2. filters: Any specific filters mentioned

Available filter fields and valid values:
- content_type: blog, case_study, email, social_post, landing_page, whitepaper
- persona: cto, cfo, developer, marketing_leader, engineer
- funnel_stage: awareness, consideration, decision, retention
- performance_score_gte: number 0-100 (use when they say "best", "top", "high-performing")

Return ONLY valid JSON (no markdown fences):
{"search_terms": "...", "filters": {"field": "value"}}

Examples:
- "Find blog posts about kubernetes for CTOs"
  {"search_terms": "kubernetes", "filters": {"content_type": "blog", "persona": "cto"}}
- "Show me our best awareness content"
  {"search_terms": "", "filters": {"funnel_stage": "awareness", "performance_score_gte": 70}}
- "What content do we have about cloud migration?"
  {"search_terms": "cloud migration", "filters": {}}
"""

ANSWER_PROMPT = """You are a helpful content strategist. Given search results from a marketing content library, provide a concise natural language answer to the user's query.

Reference specific content by title. Be helpful and suggest how the content could be used. Keep your answer to 2-4 sentences."""


def create_query_agent(conn) -> dict:
    """
    Initialize the query agent.

    Args:
        conn: Database connection

    Returns:
        Dict with conn and llm references
    """
    llm = ChatOpenAI(
        model=config.LLM_MODEL,
        temperature=0.0,
        api_key=config.OPENAI_API_KEY,
    )
    print(f"✓ Query Agent initialized (LLM: {config.LLM_MODEL})")
    return {"conn": conn, "llm": llm}


def _extract_filters(llm, query: str) -> Dict[str, Any]:
    """Use LLM to extract search terms and filters from natural language."""
    messages = [
        SystemMessage(content=FILTER_EXTRACTION_PROMPT),
        HumanMessage(content=query),
    ]
    response = llm.invoke(messages)

    try:
        return json.loads(response.content)
    except json.JSONDecodeError:
        return {"search_terms": query, "filters": {}}


def _generate_answer(llm, query: str, results: List[Dict]) -> str:
    """Generate a natural language answer from search results."""
    if not results:
        return "I couldn't find any content matching your query. Try broadening your search terms."

    results_text = "\n".join(
        f"- {r['title']} (type: {r.get('content_type', '?')}, "
        f"persona: {r.get('persona', '?')}, score: {r.get('performance_score', '?')})"
        for r in results[:5]
    )

    messages = [
        SystemMessage(content=ANSWER_PROMPT),
        HumanMessage(content=f"Query: {query}\n\nResults:\n{results_text}"),
    ]
    response = llm.invoke(messages)
    return response.content


def discover_content(
    agent: dict,
    query: str,
    conversation_history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Run a discovery query with natural language understanding.

    Args:
        agent: Agent dict from create_query_agent
        query: Natural language query
        conversation_history: Unused (kept for API compatibility)

    Returns:
        Dict with answer, results, sources, metadata
    """
    conn = agent["conn"]
    llm = agent["llm"]

    # Step 1: Extract search terms and filters
    parsed = _extract_filters(llm, query)
    search_terms = parsed.get("search_terms", query) or query
    filters = parsed.get("filters", {})

    # Step 2: Run hybrid search
    results = search.hybrid_search(conn, search_terms, filters=filters or None)

    # Step 3: Generate answer
    answer = _generate_answer(llm, query, results)

    # Step 4: Build response (same shape as before)
    formatted_results = []
    for r in results:
        formatted_results.append({
            "uuid": r["uuid"],
            "title": r.get("title", ""),
            "summary": r.get("summary", ""),
            "content_type": r.get("content_type", ""),
            "persona": r.get("persona", ""),
            "funnel_stage": r.get("funnel_stage", ""),
            "performance_score": r.get("performance_score", 0),
            "url": r.get("url", ""),
            "topics": r.get("topics", []),
            "properties": r,
        })

    return {
        "query": query,
        "answer": answer,
        "results": formatted_results,
        "sources": [{"object_id": r["uuid"]} for r in results],
        "metadata": {"filters_applied": filters, "search_terms": search_terms},
    }


def ask_about_content(agent: dict, question: str) -> str:
    """Simple Q&A wrapper."""
    result = discover_content(agent, question)
    return result["answer"]


def extract_filters_from_query(query: str) -> Dict[str, Any]:
    """Heuristic filter extraction (no LLM call). Kept for compatibility."""
    query_lower = query.lower()
    filters = {}

    personas = ["cto", "cfo", "developer", "marketing leader", "engineer"]
    for persona in personas:
        if persona in query_lower:
            filters["persona"] = persona
            break

    content_types = ["blog", "case study", "email", "social post", "landing page", "whitepaper"]
    for ct in content_types:
        if ct in query_lower:
            filters["content_type"] = ct.replace(" ", "_")
            break

    funnel_stages = ["awareness", "consideration", "decision", "retention"]
    for stage in funnel_stages:
        if stage in query_lower:
            filters["funnel_stage"] = stage
            break

    if any(w in query_lower for w in ["high-performing", "best", "top"]):
        filters["performance_threshold"] = "high"

    return filters
```

**Step 2: Update src/agents/tools.py**

Change the type hints from `weaviate.WeaviateClient` to a generic connection. Replace lines 1-14 and the `get_content_by_id` / `get_similar_content` function signatures:

```python
# Line 1-14: Replace imports
"""
LangGraph tools for content operations and format generation.
"""

from typing import Dict, Any, List, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from src import config
from src import search


# Initialize LLM for content generation
def get_llm(temperature: float = None) -> ChatOpenAI:
    """Get configured OpenAI LLM instance."""
    temp = temperature if temperature is not None else config.LLM_TEMPERATURE
    return ChatOpenAI(
        model=config.LLM_MODEL,
        temperature=temp,
        api_key=config.OPENAI_API_KEY
    )


def get_content_by_id(conn, content_id: str) -> Optional[Dict[str, Any]]:
    """Fetch content by UUID."""
    return search.get_content_by_id(conn, content_id)


def get_similar_content(conn, content_id: str, limit: int = 3) -> List[Dict[str, Any]]:
    """Find similar content."""
    return search.get_similar_content(conn, content_id, limit)
```

The rest of `tools.py` (analyze_content, generate_*, assess_quality, extract_section) stays unchanged — those functions don't touch Weaviate.

**Step 3: Commit**

```bash
git add src/agents/query_agent.py src/agents/tools.py
git commit -m "feat: replace Weaviate QueryAgent with LLM-based query agent"
```

---

### Task 9: Update App and Repurpose Agent

**Files:**
- Modify: `src/app.py`
- Modify: `src/agents/repurpose_agent.py`
- Remove: `src/weaviate_client.py`

**Step 1: Update src/agents/repurpose_agent.py**

Change the type hint on `create_repurpose_agent` from `weaviate.WeaviateClient` to plain `conn`. Replace lines 1-12 imports:

```python
"""
LangGraph-based content repurposing agent.

Multi-step workflow:
1. Fetch Source: Retrieve content from database
2. Analyze Content: Extract themes, tone, audience, CTAs
3. Generate Formats: Create requested output formats
4. Review & Refine: Quality check and ensure consistency
"""

from typing import Dict, Any
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage

from .state import RepurposeState, create_initial_state, validate_formats
from .tools import (
    get_content_by_id,
    get_similar_content,
    analyze_content,
    generate_linkedin_post,
    generate_email,
    generate_twitter_thread,
    generate_summary,
    assess_quality
)
```

Change `create_repurpose_agent(client: weaviate.WeaviateClient)` to `create_repurpose_agent(conn)` (line 29). The inner node functions use `client` — rename those references to `conn`. Specifically the two lines inside `fetch_source_node` that call tools:

```python
# Line 47: client -> conn
content = get_content_by_id(conn, state['source_content_id'])
# Line 56: client -> conn
similar = get_similar_content(conn, state['source_content_id'], limit=3)
```

Also update the CLI block at the bottom (lines 242-289) to use `src.db` instead of `src.weaviate_client`.

**Step 2: Update src/app.py**

Key changes:
1. Replace `from src.weaviate_client import create_client` with `from src.db import get_pool, close`
2. Replace `get_weaviate_client()` with `get_db_connection()`
3. Replace `from weaviate.classes.query import Filter` in `content_library_page` with dict-based filters
4. Update sidebar labels

Changes to make:

Line 21: `from src.db import get_pool` (replace weaviate_client import)

Lines 66-76: Replace `get_weaviate_client()`:
```python
@st.cache_resource
def get_db_connection():
    """Get database connection (cached)."""
    try:
        config.validate_config()
        conn = get_pool()
        return conn
    except Exception as e:
        st.error(f"Failed to connect to database: {e}")
        return None
```

Lines 78-95: Update agent creation — change `_client` parameter to `_conn`:
```python
@st.cache_resource
def get_query_agent(_conn):
    """Get or create Query Agent (cached)."""
    try:
        return create_query_agent(_conn)
    except Exception as e:
        st.error(f"Failed to initialize Query Agent: {e}")
        return None


@st.cache_resource
def get_repurpose_agent(_conn):
    """Get or create Repurpose Agent (cached)."""
    try:
        return create_repurpose_agent(_conn)
    except Exception as e:
        st.error(f"Failed to initialize Repurpose Agent: {e}")
        return None
```

Lines 556-559: Replace sidebar connection check:
```python
client = get_db_connection()

if client:
    st.success("✓ Database Connected")
```

Lines 563-573: Replace collection info:
```python
try:
    from scripts.schema import get_collection_info
    info = get_collection_info(client)
    if info['exists']:
        st.info(f"📊 {info['count']} content items")
    else:
        st.warning("⚠ Table not created yet")
        st.markdown("Run: `python scripts/schema.py create`")
except Exception as e:
    st.error(f"Table check failed: {e}")
```

Lines 464-474: Replace Weaviate Filter import with dict-based filters in `content_library_page`:
```python
# Remove: from weaviate.classes.query import Filter
# Replace filter building with dict:
filters = {}
if filter_type != "All":
    filters["content_type"] = filter_type
if filter_persona != "All":
    filters["persona"] = filter_persona
if filter_stage != "All":
    filters["funnel_stage"] = filter_stage

result = search.list_all_content(client, limit=50, filters=filters or None)
```

Lines 593-597: Update sidebar stack info:
```python
st.markdown("**Stack:**")
st.markdown("- Cloud SQL + pgvector")
st.markdown("- Voyage AI Embeddings")
st.markdown("- OpenAI GPT-4o-mini")
st.markdown("- LangGraph")
st.markdown("- Streamlit")
```

Line 589: Replace "Weaviate Connection Failed" with "Database Connection Failed"

**Step 3: Delete src/weaviate_client.py**

```bash
git rm src/weaviate_client.py
```

**Step 4: Verify no remaining weaviate imports**

```bash
grep -r "weaviate" src/ scripts/ --include="*.py"
```

Expected: No matches (or only comments). Fix any remaining references.

**Step 5: Commit**

```bash
git add -A
git commit -m "feat: update app.py and repurpose_agent.py for PostgreSQL backend"
```

---

### Task 10: Cloud Run Deployment Config

**Files:**
- Modify: Cloud Run service environment variables

**Step 1: Grant Cloud SQL access to Cloud Run service account**

```bash
# Get the Cloud Run service account
SA=$(gcloud run services describe content-intel-hub \
  --project=content-intel-hub-prod \
  --region=us-central1 \
  --format='value(spec.template.spec.serviceAccountName)')

# Grant Cloud SQL client role
gcloud projects add-iam-policy-binding content-intel-hub-prod \
  --member="serviceAccount:${SA}" \
  --role="roles/cloudsql.client"
```

**Step 2: Update Cloud Run with new environment variables**

```bash
DB_CONN_NAME=$(gcloud sql instances describe content-intel-hub-db \
  --project=content-intel-hub-prod \
  --format='value(connectionName)')

gcloud run services update content-intel-hub \
  --project=content-intel-hub-prod \
  --region=us-central1 \
  --add-cloudsql-instances=$DB_CONN_NAME \
  --update-env-vars="DB_NAME=content_intel_hub,DB_USER=app_user" \
  --update-secrets="DB_PASSWORD=db-password:latest,VOYAGE_API_KEY=voyage-api-key:latest" \
  --remove-env-vars="WEAVIATE_URL,WEAVIATE_API_KEY"
```

Note: For Cloud SQL from Cloud Run, set `DATABASE_URL` using the Unix socket:
```bash
gcloud run services update content-intel-hub \
  --project=content-intel-hub-prod \
  --region=us-central1 \
  --update-env-vars="DATABASE_URL=postgresql://app_user:PASSWORD@/content_intel_hub?host=/cloudsql/$DB_CONN_NAME"
```

The exact approach depends on whether we use the Cloud SQL connector library or the built-in Unix socket. Prefer the Unix socket approach via `--add-cloudsql-instances` since it's simpler.

**Step 3: Deploy the new code**

```bash
gcloud run deploy content-intel-hub \
  --project=content-intel-hub-prod \
  --region=us-central1 \
  --source=.
```

**Step 4: Run schema creation**

Connect to the database and run the schema:

```bash
gcloud sql connect content-intel-hub-db \
  --project=content-intel-hub-prod \
  --user=app_user \
  --database=content_intel_hub
```

Then in the psql shell:
```sql
CREATE EXTENSION IF NOT EXISTS vector;
-- Paste the CREATE TABLE and CREATE INDEX statements from Task 5
```

**Step 5: Ingest the sample data**

Run the ingest script locally (with DATABASE_URL pointing to Cloud SQL via proxy) or from a Cloud Run Job.

**Step 6: Verify the app is working**

Visit the production URL and test:
1. Login with admin credentials
2. Check sidebar shows "Database Connected"
3. Run a discovery query
4. Browse content library
5. Test repurpose flow

**Step 7: Delete old Weaviate secrets (cleanup)**

```bash
gcloud secrets delete weaviate-url --project=content-intel-hub-prod
gcloud secrets delete weaviate-api-key --project=content-intel-hub-prod
```

---

### Task 11: Final Cleanup and Verification

**Files:**
- Remove any remaining Weaviate references
- Update: `src/agents/state.py` comment (line 31: "from Weaviate" → "from database")

**Step 1: Search for any remaining Weaviate references**

```bash
grep -ri "weaviate" . --include="*.py" --include="*.md" --include="*.txt" --include="*.yaml"
```

Fix any remaining references.

**Step 2: Run all tests**

```bash
pytest tests/ -v
```

Expected: All tests pass.

**Step 3: Final commit**

```bash
git add -A
git commit -m "chore: remove remaining Weaviate references, cleanup complete"
```
