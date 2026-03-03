"""
Configuration management for Content Intelligence Hub.
Loads environment variables and provides app-wide settings.

Supports:
- Local development: .env file
- GCP Cloud Run: Environment variables from Secret Manager
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file (local development)
load_dotenv()

# ============================================================================
# GCP Configuration
# ============================================================================
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "content-intel-hub-prod")
GCP_REGION = os.getenv("GCP_REGION", "us-central1")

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

# ============================================================================
# OpenAI Configuration
# ============================================================================
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# ============================================================================
# Authentication Configuration
# ============================================================================
AUTH_SECRET_KEY = os.getenv("AUTH_SECRET_KEY")  # Required — no default
AUTH_COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "content_intel_hub_auth")
AUTH_COOKIE_EXPIRY_DAYS = int(os.getenv("AUTH_COOKIE_EXPIRY_DAYS", "7"))

# ============================================================================
# Collection Names
# ============================================================================
MARKETING_CONTENT_COLLECTION = "MarketingContent"

# ============================================================================
# Embedding Configuration
# ============================================================================
EMBEDDING_MODEL = "voyage-3-lite"
EMBEDDING_DIMENSIONS = 512

# ============================================================================
# LLM Configuration
# ============================================================================
LLM_MODEL = "gpt-4o-mini"
LLM_TEMPERATURE = 0.7

# ============================================================================
# Search Configuration
# ============================================================================
DEFAULT_SEARCH_LIMIT = 10
HYBRID_SEARCH_ALPHA = 0.5  # 0.5 = equal weight BM25 and vector

# ============================================================================
# Application Settings
# ============================================================================
APP_NAME = "Content Intelligence Hub"
APP_VERSION = "1.0.0"
DEBUG_MODE = os.getenv("DEBUG_MODE", "false").lower() == "true"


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


def is_cloud_run() -> bool:
    """Check if running in Cloud Run environment."""
    return os.getenv("K_SERVICE") is not None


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
