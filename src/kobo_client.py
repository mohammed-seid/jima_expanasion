"""KoboToolbox API v2 client and Excel/CSV fallback loader."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import pandas as pd
import requests


def _split_geopoint(val: Any) -> tuple[str | None, str | None, str | None]:
    """Parse Kobo geopoint string 'lat lon alt precision' into separate strings."""
    if val is None:
        return None, None, None
    if isinstance(val, list) and len(val) >= 2:
        lat = str(val[0]) if val[0] is not None else None
        lon = str(val[1]) if val[1] is not None else None
        return lat, lon, None
    s = str(val).strip()
    if not s:
        return None, None, None
    parts = s.split()
    lat = parts[0] if len(parts) >= 1 else None
    lon = parts[1] if len(parts) >= 2 else None
    prec = parts[3] if len(parts) >= 4 else None
    return lat, lon, prec


def normalize_kobo_records(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Flatten Kobo JSON records into robotoolbox-compatible column names.

    KoboToolbox v2 JSON returns group-prefixed field names (e.g. 'sec0/int_date',
    'demo/resp_age', 'meta/instanceID') and combined geopoint strings ('lat lon alt prec').
    This normalizer strips group prefixes cleanly and expands geopoint fields so downstream
    column lookups match the QMD schema regardless of export source.
    """
    if not records:
        return pd.DataFrame()

    raw_df = pd.DataFrame(records)

    # Strip group prefixes while preserving '_' Kobo metadata fields and avoiding collisions
    rename_map: dict[str, str] = {}
    used_targets: set[str] = set(c for c in raw_df.columns if "/" not in str(c))

    for col in raw_df.columns:
        col_str = str(col)
        if "/" in col_str:
            leaf = col_str.split("/")[-1]
            if leaf not in used_targets:
                rename_map[col_str] = leaf
                used_targets.add(leaf)

    df = raw_df.rename(columns=rename_map).copy()

    # Expand geopoint strings ('consent_gps', 'end_gps') if split columns are missing
    for geo_col in ["consent_gps", "end_gps"]:
        lat_col = f"{geo_col}_latitude"
        lon_col = f"{geo_col}_longitude"
        prec_col = f"{geo_col}_precision"
        if geo_col in df.columns and lat_col not in df.columns:
            parsed = df[geo_col].apply(_split_geopoint)
            df[lat_col] = parsed.apply(lambda x: x[0])
            df[lon_col] = parsed.apply(lambda x: x[1])
            df[prec_col] = parsed.apply(lambda x: x[2])

    # Fallback to Kobo's _geolocation [lat, lon] if consent_gps_latitude is still absent
    if "consent_gps_latitude" not in df.columns and "_geolocation" in df.columns:
        df["consent_gps_latitude"] = df["_geolocation"].apply(
            lambda g: g[0] if isinstance(g, list) and len(g) >= 2 else None
        )
        df["consent_gps_longitude"] = df["_geolocation"].apply(
            lambda g: g[1] if isinstance(g, list) and len(g) >= 2 else None
        )

    # Convert nested list/dict values to string or None so Arrow/Streamlit serialization never fails
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].apply(
                lambda v: " ".join(map(str, v)) if isinstance(v, list) else v
            )

    return df


def fetch_kobo_submissions(
    kobo_url: str,
    kobo_token: str,
    survey_uid: str,
    page_size: int = 1000,
    timeout: int = 30,
) -> tuple[pd.DataFrame, str]:
    """Fetch all submissions from KoboToolbox API v2 with pagination."""
    base = kobo_url.strip().rstrip("/")
    token = kobo_token.strip()
    uid = survey_uid.strip()

    if not token:
        raise ValueError("KoboToolbox API token is missing. Please provide your token in the sidebar or secrets.")
    if not uid:
        raise ValueError("Survey UID is missing.")

    headers = {
        "Authorization": f"Token {token}",
        "Accept": "application/json",
    }

    next_url: str | None = f"{base}/api/v2/assets/{uid}/data/?format=json&limit={page_size}"
    all_records: list[dict[str, Any]] = []

    while next_url:
        resp = requests.get(next_url, headers=headers, timeout=timeout)
        if resp.status_code in (401, 403):
            raise PermissionError("KoboToolbox authentication failed (401/403). Verify your API token and permissions.")
        if resp.status_code == 404:
            raise FileNotFoundError(f"Survey UID '{uid}' not found on {base}.")
        if resp.status_code >= 400:
            raise RuntimeError(f"KoboToolbox API error HTTP {resp.status_code}: {resp.text[:300]}")

        payload = resp.json()
        if isinstance(payload, dict) and "results" in payload:
            batch = payload.get("results") or []
            all_records.extend(batch)
            next_url = payload.get("next")
        elif isinstance(payload, list):
            all_records.extend(payload)
            next_url = None
        else:
            break

    df = normalize_kobo_records(all_records)
    note = f"Live KoboToolbox API (UID: {uid})"
    return df, note


def load_uploaded_survey_file(file_bytes: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    """Load survey submissions from an uploaded Excel or CSV export."""
    buf = BytesIO(file_bytes)
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(buf, dtype=str)
    else:
        df = pd.read_excel(buf, dtype=str)

    # Also strip group prefixes if exported with group headers
    rename_map: dict[str, str] = {}
    used = set(c for c in df.columns if "/" not in str(c))
    for col in df.columns:
        col_str = str(col)
        if "/" in col_str:
            leaf = col_str.split("/")[-1]
            if leaf not in used:
                rename_map[col_str] = leaf
                used.add(leaf)
    if rename_map:
        df = df.rename(columns=rename_map)

    return df, f"Uploaded File ({filename})"
