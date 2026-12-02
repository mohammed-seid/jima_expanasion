"""Authentication helpers for the Jimma Survey Streamlit dashboard."""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any

import requests
import streamlit as st

from src.dictionaries import DEFAULT_KOBO_URL, DEFAULT_SURVEY_UID


def _secret_get(section: str, key: str, default: Any = None) -> Any:
    """Safely read nested Streamlit secrets without failing if secrets.toml is absent."""
    try:
        if section in st.secrets:
            sec = st.secrets[section]
            if key in sec:
                return sec[key]
    except Exception:
        pass
    return default


def has_configured_app_users() -> bool:
    """Return True if at least one app user credential is configured in secrets or env."""
    if os.environ.get("APP_USERNAME") and os.environ.get("APP_PASSWORD"):
        return True
    try:
        if "auth" in st.secrets:
            auth_sec = st.secrets["auth"]
            if "users" in auth_sec and len(auth_sec["users"]) > 0:
                return True
            if "username" in auth_sec and "password" in auth_sec:
                return True
    except Exception:
        pass
    return False


def get_kobo_defaults() -> dict[str, str]:
    """Read KoboToolbox URL, Token, and Survey UID from secrets or environment."""
    kobo_url = (
        _secret_get("kobo", "url")
        or os.environ.get("KOBO_URL")
        or DEFAULT_KOBO_URL
    )
    kobo_token = (
        _secret_get("kobo", "token")
        or os.environ.get("KOBO_TOKEN")
        or ""
    )
    survey_uid = (
        _secret_get("kobo", "survey_uid")
        or os.environ.get("KOBO_SURVEY_UID")
        or DEFAULT_SURVEY_UID
    )
    return {
        "url": str(kobo_url).rstrip("/"),
        "token": str(kobo_token).strip(),
        "uid": str(survey_uid).strip(),
    }


def _verify_password(plain_password: str, stored_secret: str) -> bool:
    """Compare plain password against plain or sha256-prefixed stored secret."""
    if stored_secret.startswith("sha256:"):
        expected = stored_secret.split("sha256:", 1)[1].strip().lower()
        actual = hashlib.sha256(plain_password.encode("utf-8")).hexdigest().lower()
        return hmac.compare_digest(actual, expected)
    return hmac.compare_digest(plain_password, stored_secret)


def verify_app_credentials(username: str, password: str) -> tuple[bool, str]:
    """Validate username/password against configured Streamlit secrets or env vars."""
    uname = username.strip()
    if not uname or not password:
        return False, "Please enter both username and password."

    # 1. Environment variables
    env_user = os.environ.get("APP_USERNAME", "").strip()
    env_pass = os.environ.get("APP_PASSWORD", "")
    if env_user and env_pass and hmac.compare_digest(uname.lower(), env_user.lower()):
        if _verify_password(password, env_pass):
            return True, uname

    # 2. Streamlit secrets [auth]
    try:
        if "auth" in st.secrets:
            auth_sec = st.secrets["auth"]
            if "users" in auth_sec:
                users = auth_sec["users"]
                for key in users:
                    if hmac.compare_digest(uname.lower(), str(key).lower()):
                        entry = users[key]
                        if isinstance(entry, str):
                            if _verify_password(password, entry):
                                return True, str(key)
                        elif hasattr(entry, "get") or isinstance(entry, dict):
                            stored = str(entry.get("password", ""))
                            display_name = str(entry.get("name", key))
                            if stored and _verify_password(password, stored):
                                return True, display_name
            elif "username" in auth_sec and "password" in auth_sec:
                if hmac.compare_digest(uname.lower(), str(auth_sec["username"]).lower()):
                    if _verify_password(password, str(auth_sec["password"])):
                        return True, str(auth_sec["username"])
    except Exception:
        pass

    return False, "Invalid username or password."


def verify_kobo_token(kobo_url: str, token: str, survey_uid: str) -> tuple[bool, str, str]:
    """Verify a KoboToolbox API token against the target asset endpoint."""
    url = kobo_url.strip().rstrip("/")
    tok = token.strip()
    uid = survey_uid.strip()
    if not url or not tok or not uid:
        return False, "Server URL, API Token, and Survey UID are required.", ""

    endpoint = f"{url}/api/v2/assets/{uid}/?format=json"
    headers = {"Authorization": f"Token {tok}"}
    try:
        resp = requests.get(endpoint, headers=headers, timeout=20)
        if resp.status_code == 200:
            payload = resp.json()
            owner = payload.get("owner__username") or "Kobo User"
            asset_name = payload.get("name") or uid
            return True, f"Verified access to '{asset_name}'", str(owner)
        if resp.status_code in (401, 403):
            return False, "KoboToolbox rejected the API token (401/403 Unauthorized).", ""
        return False, f"KoboToolbox returned HTTP {resp.status_code}.", ""
    except requests.RequestException as exc:
        return False, f"Network error connecting to KoboToolbox: {exc}", ""


def init_auth_state() -> None:
    """Ensure auth-related session state keys exist."""
    defaults = {
        "authenticated": False,
        "auth_user": "",
        "auth_method": "",
        "kobo_url": get_kobo_defaults()["url"],
        "kobo_token": get_kobo_defaults()["token"],
        "survey_uid": get_kobo_defaults()["uid"],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def logout_user() -> None:
    """Clear authentication and cached fetched survey data on sign-out."""
    for key in [
        "authenticated",
        "auth_user",
        "auth_method",
        "raw_df",
        "data_origin_note",
        "fetch_timestamp",
        "fetch_error",
    ]:
        if key in st.session_state:
            del st.session_state[key]
    st.session_state["authenticated"] = False
