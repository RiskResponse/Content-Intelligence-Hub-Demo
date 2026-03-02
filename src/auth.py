"""
Authentication module for Content Intelligence Hub.
Uses streamlit-authenticator for basic username/password auth.
"""

import streamlit as st
import streamlit_authenticator as stauth
import bcrypt
import os
import yaml
from typing import Optional, Tuple
from src import config


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def get_credentials() -> dict:
    """
    Get user credentials from environment or config file.
    
    In production: Load from environment variables or Secret Manager
    In development: Can use a local auth_config.yaml file
    """
    # Check for credentials file first (development)
    config_path = os.path.join(os.path.dirname(__file__), "auth_config.yaml")
    
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    
    # Default users from environment variables or hardcoded defaults
    # In production, these should come from Secret Manager
    admin_password = os.getenv("AUTH_ADMIN_PASSWORD")
    user_password = os.getenv("AUTH_USER_PASSWORD")
    
    # If no passwords set, use defaults (for development only!)
    if not admin_password:
        admin_password = hash_password("admin123")  # Change in production!
        print("⚠️ WARNING: Using default admin password. Set AUTH_ADMIN_PASSWORD in production!")
    
    if not user_password:
        user_password = hash_password("user123")  # Change in production!
        print("⚠️ WARNING: Using default user password. Set AUTH_USER_PASSWORD in production!")
    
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
    def wrapper(*args, **kwargs):
        if not st.session_state.get("authentication_status"):
            st.error("🔒 Please log in to access this page")
            st.stop()
        return func(*args, **kwargs)
    return wrapper


def require_role(required_role: str):
    """Decorator to require a specific role."""
    def decorator(func):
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
