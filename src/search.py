"""
Search functions for querying marketing content.
Uses PostgreSQL pgvector for semantic search and tsvector for BM25 keyword search.
"""

from typing import List, Dict, Any, Optional
from src import config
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
                where_parts.append("performance_score >= %s")
                params.append(val)
            else:
                where_parts.append(f"{col} = %s")
                params.append(val)

    where_sql = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Hybrid search: blend BM25 rank with vector cosine similarity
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

    sql = f"""
        SELECT {_COLUMNS} FROM marketing_content
        {where_sql}
        ORDER BY created_at DESC NULLS LAST
        LIMIT %s OFFSET %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, params + [limit, offset])
        rows = cur.fetchall()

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


def get_top_performers(conn, limit: int = 5) -> List[Dict[str, Any]]:
    """Return top content items sorted by performance_score descending."""
    sql = f"""
        SELECT {_COLUMNS}
        FROM marketing_content
        ORDER BY performance_score DESC NULLS LAST
        LIMIT %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, [limit])
        rows = cur.fetchall()
    return [_row_to_dict(row) for row in rows]


def get_avg_performance(conn) -> float:
    """Return average performance_score across all content."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COALESCE(AVG(performance_score), 0) AS avg "
            "FROM marketing_content"
        )
        row = cur.fetchone()
    return float(row["avg"])
