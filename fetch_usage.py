#!/usr/bin/env python3
"""
Fetch Claude.ai usage data using cookies from Firefox + curl_cffi.
Saves to usage.json for the StreamController plugin to read.

Defaults:
  - reads cookies from the default Firefox profile under ~/.mozilla/firefox/
  - auto-detects the user's organization ID via /api/organizations
  - writes usage.json to $XDG_DATA_HOME/claude-usage/  (~/.local/share/claude-usage/)

Override via environment variables:
  CLAUDE_USAGE_DIR     directory where usage.json is written
  CLAUDE_ORG_ID        skip auto-detect and use this org id
  FIREFOX_PROFILE_DIR  full path to a Firefox profile (the dir containing cookies.sqlite)

Usage:
  python fetch_usage.py
  python fetch_usage.py --debug
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
from configparser import ConfigParser
from datetime import datetime
from pathlib import Path

DEBUG = "--debug" in sys.argv

DATA_DIR = Path(
    os.environ.get(
        "CLAUDE_USAGE_DIR",
        Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        / "claude-usage",
    )
)
DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = DATA_DIR / "usage.json"


def log(msg: str) -> None:
    if DEBUG:
        print(f"[DEBUG] {msg}", file=sys.stderr)


def find_firefox_profile() -> Path:
    """Locate cookies.sqlite for the default Firefox profile."""
    if env_profile := os.environ.get("FIREFOX_PROFILE_DIR"):
        cookies = Path(env_profile) / "cookies.sqlite"
        if cookies.exists():
            return cookies
        raise FileNotFoundError(f"FIREFOX_PROFILE_DIR set but no cookies.sqlite at {cookies}")

    firefox_dir = Path.home() / ".mozilla/firefox"
    profiles_ini = firefox_dir / "profiles.ini"

    if profiles_ini.exists():
        cfg = ConfigParser()
        cfg.read(profiles_ini)
        for section in cfg.sections():
            if cfg.has_option(section, "Default") and cfg.get(section, "Default") == "1":
                rel = cfg.get(section, "Path")
                is_relative = cfg.getint(section, "IsRelative", fallback=1) == 1
                profile_dir = firefox_dir / rel if is_relative else Path(rel)
                cookies = profile_dir / "cookies.sqlite"
                if cookies.exists():
                    return cookies

    candidates = list(firefox_dir.glob("*.default-release/cookies.sqlite"))
    if candidates:
        return candidates[0]
    candidates = list(firefox_dir.glob("*.default/cookies.sqlite"))
    if candidates:
        return candidates[0]

    raise FileNotFoundError(
        "Could not locate Firefox cookies.sqlite. "
        "Set FIREFOX_PROFILE_DIR to the profile directory."
    )


def get_cookies(domain: str = "claude.ai") -> dict[str, str]:
    """Read cookies from Firefox's cookies.sqlite (copy to avoid lock)."""
    src = find_firefox_profile()
    log(f"Using Firefox profile: {src.parent}")

    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tmp:
        tmp_path = tmp.name
    shutil.copy2(src, tmp_path)

    try:
        conn = sqlite3.connect(tmp_path)
        cursor = conn.execute(
            "SELECT name, value FROM moz_cookies WHERE host LIKE ?",
            (f"%{domain}%",),
        )
        cookies = {row[0]: row[1] for row in cursor.fetchall()}
        conn.close()
        log(f"Got {len(cookies)} cookies from Firefox")
        if not cookies:
            raise RuntimeError(
                "No claude.ai cookies found in Firefox. "
                "Log into claude.ai in Firefox first."
            )
        return cookies
    finally:
        os.unlink(tmp_path)


def _request(url: str, cookies: dict[str, str]):
    from curl_cffi import requests as cffi_requests

    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:149.0) Gecko/20100101 Firefox/149.0",
        "Accept": "*/*",
        "Content-Type": "application/json",
        "Referer": "https://claude.ai/settings/usage",
        "anthropic-client-platform": "web_claude_ai",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
    }
    return cffi_requests.get(
        url,
        headers=headers,
        cookies=cookies,
        impersonate="firefox",
        timeout=15,
    )


def resolve_org_id(cookies: dict[str, str]) -> str:
    if env_id := os.environ.get("CLAUDE_ORG_ID"):
        return env_id

    resp = _request("https://claude.ai/api/organizations", cookies)
    if resp.status_code != 200:
        raise RuntimeError(
            f"Could not list organizations (HTTP {resp.status_code}). "
            f"Set CLAUDE_ORG_ID to skip auto-detect."
        )
    orgs = resp.json()
    if not orgs:
        raise RuntimeError("No organizations returned by Claude.ai")
    org_id = orgs[0]["uuid"]
    log(f"Auto-detected org id: {org_id}")
    return org_id


def fetch_usage() -> dict:
    cookies = get_cookies()
    org_id = resolve_org_id(cookies)

    url = f"https://claude.ai/api/organizations/{org_id}/usage"
    log(f"Fetching {url}...")

    resp = _request(url, cookies)
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")

    api = resp.json()
    log(f"API keys: {list(api.keys())}")

    return {
        "timestamp": datetime.now().isoformat(),
        "session": {
            "percent": api.get("five_hour", {}).get("utilization", 0),
            "resets_at": api.get("five_hour", {}).get("resets_at"),
        },
        "weekly": {
            "percent": api.get("seven_day", {}).get("utilization", 0),
            "resets_at": api.get("seven_day", {}).get("resets_at"),
        },
        "sonnet_only": {
            "percent": (api.get("seven_day_sonnet") or {}).get("utilization", 0),
            "resets_at": (api.get("seven_day_sonnet") or {}).get("resets_at"),
        },
        "extra_usage": api.get("extra_usage", {}),
    }


def main() -> None:
    try:
        result = fetch_usage()
        OUTPUT_FILE.write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        OUTPUT_FILE.write_text(
            json.dumps(
                {
                    "timestamp": datetime.now().isoformat(),
                    "error": str(e),
                    "session": {"percent": -1},
                    "weekly": {"percent": -1},
                },
                indent=2,
            )
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
