# Design: Migrate from Weaviate Cloud to Cloud SQL + pgvector

**Date:** 2026-03-03
**Status:** Approved
**Motivation:** Cost reduction, operational simplicity, reliability (Weaviate sandbox clusters expire)

## Decision

Replace Weaviate Cloud with Cloud SQL PostgreSQL + pgvector extension. Use Voyage AI (Anthropic's recommended partner) for text embeddings. Build a custom LLM-based query agent to replace Weaviate's built-in QueryAgent.

## Architecture

**Before:** Streamlit → Weaviate Cloud (vector DB + vectorizer + query agent)

**After:** Streamlit → Cloud SQL Postgres (pgvector + tsvector) + Voyage AI (embeddings) + Claude/OpenAI (query agent)

Weaviate bundled vectorization, search, and an LLM agent into one service. We unbundle these into purpose-built components.

## Database Schema

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE marketing_content (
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

    -- Voyage AI voyage-3-lite embeddings (512 dimensions)
    embedding vector(512),

    -- Full-text search (weighted: title=A, summary=B, body=C)
    tsv tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(summary, '')), 'B') ||
        setweight(to_tsvector('english', coalesce(body, '')), 'C')
    ) STORED
);

CREATE INDEX idx_content_embedding ON marketing_content
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 10);
CREATE INDEX idx_content_tsv ON marketing_content USING gin(tsv);
CREATE INDEX idx_content_type ON marketing_content(content_type);
CREATE INDEX idx_content_persona ON marketing_content(persona);
CREATE INDEX idx_content_funnel ON marketing_content(funnel_stage);
```

## Hybrid Search

Replicate Weaviate's `alpha` parameter by combining full-text rank + vector cosine similarity:

- `alpha=0` → pure BM25 keyword search
- `alpha=1` → pure vector semantic search
- `alpha=0.5` (current default) → equal blend

Both scores are normalized to 0-1 range before blending.

## Query Agent Replacement

Replace `weaviate_agents.query.QueryAgent` with an LLM-based agent:

1. Takes natural language query (e.g., "find blog posts about kubernetes for CTOs")
2. Uses LLM to extract: search terms, content_type, persona, funnel_stage filters
3. Builds parameterized SQL with extracted filters
4. Runs hybrid search and returns results with sources

## Embedding Strategy

- **Provider:** Voyage AI (Anthropic partner)
- **Model:** voyage-3-lite (512 dimensions)
- **Free tier:** 200M tokens — sufficient for demo-scale data
- **When:** Called on ingest (batch) and on search (per query)

## Files Changed

| File | Change |
|------|--------|
| `src/weaviate_client.py` | Remove → replace with `src/db.py` (Postgres connection pool) |
| `src/search.py` | Rewrite from Weaviate API → SQL queries |
| `src/agents/query_agent.py` | Custom LLM agent replacing Weaviate QueryAgent |
| `src/agents/tools.py` | Update to use new search function signatures |
| `scripts/schema.py` | SQL CREATE TABLE/DROP TABLE |
| `scripts/ingest.py` | Bulk INSERT with Voyage AI embedding calls |
| `src/config.py` | Replace Weaviate config with Postgres + Voyage AI config |
| `requirements.txt` | Swap `weaviate-client[agents]` for `psycopg[binary]`, `voyageai` |

## Files Unchanged

- `src/app.py` — same search function signatures, minimal changes
- `src/agents/repurpose_agent.py` — LangGraph workflow unchanged, calls updated tools
- `src/auth.py` — unrelated

## Infrastructure

- **Cloud SQL instance:** `db-f1-micro` (~$7-10/mo)
- **Region:** us-central1 (matches Cloud Run)
- **pgvector:** Enabled via Cloud SQL flag
- **Connection:** Cloud SQL Auth Proxy or Unix socket from Cloud Run

## Capabilities Assessment

| Capability | Before (Weaviate) | After (pgvector) | Change |
|-----------|-------------------|-------------------|--------|
| Hybrid search | Native | Manual BM25+vector | Equivalent |
| Filtered search | Filter API | SQL WHERE | Better |
| Vector similarity | near_object | pgvector distance | Equivalent |
| Aggregations | Limited API | SQL GROUP BY | Better |
| Natural language search | QueryAgent | Custom LLM agent | Equivalent |
| Auto-vectorization | Server-side (free) | Voyage AI API call | Trade-off (free tier covers it) |

No user-facing capabilities lost. Aggregations improve (SQL GROUP BY vs manual counting workaround).
