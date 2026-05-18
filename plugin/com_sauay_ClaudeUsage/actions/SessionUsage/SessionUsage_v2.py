import json
import os
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path

from src.backend.PluginManager.ActionBase import ActionBase
from loguru import logger as log


def _usage_json_path() -> Path:
    if env := os.environ.get("CLAUDE_USAGE_JSON"):
        return Path(env)
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "claude-usage" / "usage.json"


USAGE_JSON = _usage_json_path()
FETCH_BIN = os.environ.get(
    "CLAUDE_USAGE_FETCH_BIN",
    str(Path.home() / ".local/bin/claude-usage-fetch"),
)


def format_remaining(iso_ts: str, weekly: bool = False) -> str:
    if not iso_ts:
        return "--"
    try:
        reset = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        delta = reset - datetime.now(timezone.utc)
        total_sec = int(delta.total_seconds())
        if total_sec <= 0:
            return "--"
        days, rem = divmod(total_sec, 86400)
        hours, rem = divmod(rem, 3600)
        minutes = rem // 60
        if weekly and days >= 1:
            return f"{days}d {hours}h"
        total_h = total_sec // 3600
        return f"{total_h}h {minutes}m"
    except Exception:
        return "--"


class SessionUsage(ActionBase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_configuration = False
        self._cache = {}

    def on_ready(self):
        self._update_display()

    def on_tick(self):
        self._update_display()

    def on_key_down(self):
        self._set_bottom(text="...", font_size=10, color=[255, 255, 100, 255])
        threading.Thread(target=self._fetch_host, daemon=True).start()

    def _set_top(self, **kw):
        if self._cache.get("top") != kw:
            self.set_top_label(**kw)
            self._cache["top"] = dict(kw)

    def _set_center(self, **kw):
        if self._cache.get("center") != kw:
            self.set_center_label(**kw)
            self._cache["center"] = dict(kw)

    def _set_bottom(self, **kw):
        if self._cache.get("bottom") != kw:
            self.set_bottom_label(**kw)
            self._cache["bottom"] = dict(kw)

    def _set_bg(self, **kw):
        if self._cache.get("bg") != kw:
            self.set_background_color(**kw)
            self._cache["bg"] = dict(kw)

    def _fetch_host(self):
        try:
            subprocess.run(
                ["flatpak-spawn", "--host", "python3", FETCH_BIN],
                cwd=str(Path.home()),
                capture_output=True,
                timeout=30,
            )
        except Exception as e:
            log.error(f"Claude usage fetch failed: {e}")
        finally:
            self._update_display()

    def _update_display(self):
        try:
            data = json.loads(USAGE_JSON.read_text())
            session = data.get("session", {})
            pct = session.get("percent", -1)

            if pct < 0 or "error" in data:
                self._set_top(text="", font_size=10)
                self._set_center(text="ERR", font_size=20, color=[255, 80, 80, 255])
                self._set_bottom(text="Session", font_size=10)
                return

            pct = int(pct)

            if pct < 50:
                color = [100, 220, 255, 255]
            elif pct < 80:
                color = [255, 200, 50, 255]
            else:
                color = [255, 80, 80, 255]

            remaining = format_remaining(session.get("resets_at"), weekly=False)

            self._set_top(text=remaining, font_size=14, color=[180, 180, 180, 255])
            self._set_center(text=f"{pct}%", font_size=24, color=color)
            self._set_bottom(text="Session", font_size=10, color=[180, 180, 180, 255])
            self._set_bg(color=[30, 30, 40, 255])

        except FileNotFoundError:
            self._set_top(text="", font_size=10)
            self._set_center(text="--", font_size=20)
            self._set_bottom(text="Session", font_size=10)
        except Exception as e:
            log.error(f"Claude session usage error: {e}")
            self._set_center(text="ERR", font_size=18)
