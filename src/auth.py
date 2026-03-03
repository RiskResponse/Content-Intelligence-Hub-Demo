"""
Authentication module for Content Intelligence Hub.
Uses streamlit-authenticator for basic username/password auth.
"""

import streamlit as st
import streamlit_authenticator as stauth
import bcrypt
import os
import yaml
from functools import wraps
from typing import Optional, Tuple
from src import config


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


# Module-level path (patchable in tests)
_AUTH_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "auth_config.yaml")


def _is_bcrypt_hash(value: str) -> bool:
    """Return True if value is a valid bcrypt hash ($2a$ or $2b$, length 60)."""
    return (value.startswith("$2b$") or value.startswith("$2a$")) and len(value) == 60


def _ensure_hashed(password: str) -> str:
    """Return a bcrypt hash. Passes through valid bcrypt hashes; hashes plaintext."""
    if _is_bcrypt_hash(password):
        return password
    return hash_password(password)


@st.cache_resource
def get_credentials() -> dict:
    """
    Get user credentials. Priority order:
      1. Environment variables AUTH_ADMIN_PASSWORD / AUTH_USER_PASSWORD
      2. auth_config.yaml (development fallback)
      3. Hardcoded defaults with warning (local dev only)

    Passwords from env vars may be plaintext or pre-hashed bcrypt.
    Plaintext values are hashed automatically.
    """
    admin_password_raw = os.getenv("AUTH_ADMIN_PASSWORD")
    user_password_raw = os.getenv("AUTH_USER_PASSWORD")

    # Fall back to YAML only when neither env var is set
    if not admin_password_raw and not user_password_raw:
        try:
            with open(_AUTH_CONFIG_PATH, "r") as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            pass

    # If only one is set, that's a misconfiguration
    if bool(admin_password_raw) != bool(user_password_raw):
        raise ValueError(
            "Both AUTH_ADMIN_PASSWORD and AUTH_USER_PASSWORD must be set together, "
            "or neither should be set."
        )

    # Resolve passwords — hash plaintext, pass through pre-hashed values
    if admin_password_raw:
        admin_password = _ensure_hashed(admin_password_raw)
    else:
        admin_password = hash_password("admin123")
        print("⚠️  WARNING: Using default admin password. Set AUTH_ADMIN_PASSWORD in production!")

    if user_password_raw:
        user_password = _ensure_hashed(user_password_raw)
    else:
        user_password = hash_password("user123")
        print("⚠️  WARNING: Using default user password. Set AUTH_USER_PASSWORD in production!")

    return {
        "credentials": {
            "usernames": {
                "admin": {
                    "name": "Admin User",
                    "password": admin_password,
                    "email": "admin@company.com",
                    "role": "admin"
                },
                "marketing": {
                    "name": "Marketing Team",
                    "password": user_password,
                    "email": "marketing@company.com",
                    "role": "user"
                }
            }
        },
        "cookie": {
            "name": config.AUTH_COOKIE_NAME,
            "key": config.AUTH_SECRET_KEY,
            "expiry_days": config.AUTH_COOKIE_EXPIRY_DAYS
        }
    }


def create_authenticator() -> stauth.Authenticate:
    """Create and return the authenticator instance."""
    if not config.AUTH_SECRET_KEY:
        raise ValueError(
            "AUTH_SECRET_KEY environment variable is required.\n"
            "Generate a secure key with:\n"
            "  python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    auth_config = get_credentials()
    
    authenticator = stauth.Authenticate(
        credentials=auth_config["credentials"],
        cookie_name=auth_config["cookie"]["name"],
        cookie_key=auth_config["cookie"]["key"],
        cookie_expiry_days=auth_config["cookie"]["expiry_days"]
    )
    
    return authenticator


def init_auth_session_state():
    """Initialize session state keys required by streamlit-authenticator."""
    # These keys are required by streamlit-authenticator 0.4.x
    if 'authentication_status' not in st.session_state:
        st.session_state['authentication_status'] = None
    if 'name' not in st.session_state:
        st.session_state['name'] = None
    if 'username' not in st.session_state:
        st.session_state['username'] = None
    if 'logout' not in st.session_state:
        st.session_state['logout'] = None


def login_page(authenticator: stauth.Authenticate) -> Tuple[Optional[str], bool]:
    """
    Display login page and handle authentication.
    
    Returns:
        Tuple of (username, is_authenticated)
    """
    # Initialize required session state keys
    init_auth_session_state()
    
    # Custom login page styling
    st.markdown("""
        <style>
        .login-container {
            max-width: 400px;
            margin: 100px auto;
            padding: 40px;
            background: #f8f9fa;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        }
        </style>
    """, unsafe_allow_html=True)
    
    # Center the login form
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.title("🎯 Content Intelligence Hub")
        st.markdown("---")
        
        # Login widget
        authenticator.login(location="main")
        
        # Check authentication status
        if st.session_state.get("authentication_status") is True:
            return st.session_state.get("username"), True
        elif st.session_state.get("authentication_status") is False:
            st.error("❌ Username or password is incorrect")
            return None, False
        else:
            st.info("👋 Please enter your credentials to continue")
            return None, False


def logout_button(authenticator: stauth.Authenticate, location: str = "sidebar"):
    """Display logout button."""
    authenticator.logout("🚪 Logout", location=location)


def get_current_user() -> Optional[dict]:
    """Get the currently logged-in user's information."""
    if st.session_state.get("authentication_status"):
        username = st.session_state.get("username")
        name = st.session_state.get("name")
        
        # Get role from credentials
        credentials = get_credentials()
        user_data = credentials.get("credentials", {}).get("usernames", {}).get(username, {})
        
        return {
            "username": username,
            "name": name,
            "role": user_data.get("role", "user"),
            "email": user_data.get("email", "")
        }
    return None


def require_auth(func):
    """Decorator to require authentication for a page/function."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not st.session_state.get("authentication_status"):
            st.error("🔒 Please log in to access this page")
            st.stop()
        return func(*args, **kwargs)
    return wrapper


def require_role(required_role: str):
    """Decorator to require a specific role."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                st.error("🔒 Please log in to access this page")
                st.stop()
            if user.get("role") != required_role and user.get("role") != "admin":
                st.error(f"🚫 You need '{required_role}' role to access this page")
                st.stop()
            return func(*args, **kwargs)
        return wrapper
    return decorator


# Utility function to generate password hashes
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        password = sys.argv[1]
        hashed = hash_password(password)
        print(f"Password: {password}")
        print(f"Hashed: {hashed}")
    else:
        print("Usage: python auth.py <password>")
        print("\nGenerating sample hashes:")
        print(f"admin123: {hash_password('admin123')}")
        print(f"user123: {hash_password('user123')}")
