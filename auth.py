"""
Authentication module for fixed user login.
"""
import hashlib
import secrets
from datetime import datetime, timedelta

# Fixed user credentials
FIXED_USER = {
    "email": "hasnainnisar67@gmail.com",
    "password_hash": hashlib.sha256("Junaid@24291".encode()).hexdigest(),
    "api_key": "sk_live_hasnainnisar_fixed_key_2024"
}

# In-memory session store (for production, use Redis or database)
active_sessions = {}

def verify_credentials(email: str, password: str) -> bool:
    """Verify user credentials."""
    if email != FIXED_USER["email"]:
        return False
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    return password_hash == FIXED_USER["password_hash"]

def create_session(email: str) -> str:
    """Create a new session token."""
    token = secrets.token_urlsafe(32)
    active_sessions[token] = {
        "email": email,
        "created_at": datetime.utcnow(),
        "expires_at": datetime.utcnow() + timedelta(days=7)
    }
    return token

def verify_session(token: str) -> bool:
    """Verify if session token is valid."""
    if token not in active_sessions:
        return False
    session = active_sessions[token]
    if datetime.utcnow() > session["expires_at"]:
        del active_sessions[token]
        return False
    return True

def get_api_key() -> str:
    """Get the fixed API key for the user."""
    return FIXED_USER["api_key"]

def invalidate_session(token: str):
    """Invalidate a session token."""
    if token in active_sessions:
        del active_sessions[token]
