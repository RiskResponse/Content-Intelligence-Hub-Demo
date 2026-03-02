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
# Weaviate Configuration
# ============================================================================
WEAVIATE_URL = os.getenv("WEAVIATE_URL")
WEAVIATE_API_KEY = os.getenv("WEAVIATE_API_KEY")

# ============================================================================
# OpenAI Configuration
# ============================================================================
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# ============================================================================
# Authentication Configuration
# ============================================================================
AUTH_SECRET_KEY = os.getenv("AUTH_SECRET_KEY")  # Required — no default
AUTH_COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "content_intel_hub_auth")
AUTH_COOKIE_EXPIRY_DAYS = int(os.getenv("AUTH_COOKIE_EXPIRY_DAYS", "30"))

# ============================================================================
# Collection Names
# ============================================================================
MARKETING_CONTENT_COLLECTION = "MarketingContent"

# ============================================================================
# Embedding Configuration
# ============================================================================
# Weaviate native embeddings - Snowflake Arctic is the recommended model
EMBEDDING_MODEL = "Snowflake/snowflake-arctic-embed-m-v1.5"
EMBEDDING_DIMENSIONS = 768  # Arctic-m uses 768 dimensions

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
        "WEAVIATE_URL": WEAVIATE_URL,
        "WEAVIATE_API_KEY": WEAVIATE_API_KEY,
        "OPENAI_API_KEY": OPENAI_API_KEY,
        "AUTH_SECRET_KEY": AUTH_SECRET_KEY,
    }
    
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
        "weaviate_url": WEAVIATE_URL[:30] + "..." if WEAVIATE_URL else None,
        "collection": MARKETING_CONTENT_COLLECTION,
        "llm_model": LLM_MODEL,
        "embedding_model": EMBEDDING_MODEL,
        "is_cloud_run": is_cloud_run(),
        "debug_mode": DEBUG_MODE,
    }
