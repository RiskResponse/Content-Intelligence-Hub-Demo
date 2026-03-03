"""
Database connection management for Content Intelligence Hub.
Connects to Cloud SQL PostgreSQL with pgvector support.
"""

import os

import psycopg
from psycopg.rows import dict_row
from src import config

_pool = None


def get_pool():
    """
    Get or create a database connection.

    Uses DATABASE_URL for local dev, Cloud SQL connector for production.

    Returns:
        psycopg connection with dict_row factory

    Raises:
        ValueError: If no database configuration is available
    """
    global _pool
    if _pool is not None:
        return _pool

    # Read env vars at call time so monkeypatching works correctly in tests
    database_url = os.getenv("DATABASE_URL")
    db_connection_name = os.getenv("DB_CONNECTION_NAME")
    db_password = os.getenv("DB_PASSWORD")
    db_user = os.getenv("DB_USER", "app_user")
    db_name = os.getenv("DB_NAME", "content_intel_hub")

    if database_url:
        _pool = psycopg.connect(database_url, row_factory=dict_row)
        return _pool

    if db_connection_name and db_password:
        from google.cloud.sql.connector import Connector

        connector = Connector()

        def getconn():
            return connector.connect(
                db_connection_name,
                "pg8000",
                user=db_user,
                password=db_password,
                db=db_name,
            )

        # Use the Cloud SQL connector to get connection params,
        # then connect via psycopg for dict_row support
        _pool = psycopg.connect(
            f"host=/cloudsql/{db_connection_name} "
            f"dbname={db_name} "
            f"user={db_user} "
            f"password={db_password}",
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
