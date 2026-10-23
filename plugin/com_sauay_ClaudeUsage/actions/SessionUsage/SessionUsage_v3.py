import json
import os
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path

from src.backend.PluginManager.ActionBase import ActionBase
from loguru import logger as log

log.info("=== CLAUDE USAGE Session V3 LOADED ===")

_FORCE_REDRAW_EVERY = 20
_REPAINT_BG_FIRST_TICKS = 3

_BG_CLAUDE  = [217, 119, 87, 255]   # #d97757 Claude orange
_BG_ERR     = [80, 30, 20, 255]
_C_WHITE    = [255, 255, 255, 255]
_C_LIGHT    = [255, 235, 220, 255]
_C_DARK_HI  = [120, 20, 10, 255]    # legible high% over orange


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
    SECTION = "session"
    LABEL = "Session"
    WEEKLY = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_configuration = False
        self._cache = {}
        self._tick_count = 0

    def on_ready(self):
        self._cache = {}
        self._tick_count = 0
        self._safe_update()

    def on_tick(self):
        self._tick_count += 1
        if self._tick_count <= _REPAINT_BG_FIRST_TICKS:
            self._cache.pop("bg", None)
        if self._tick_count % _FORCE_REDRAW_EVERY == 0:
            self._cache = {}
        self._safe_update()

    def on_key_down(self):
        self._cache.pop("bottom", None)
        self._set_bottom(text="...", font_size=10, color=[255, 255, 100, 255])
        threading.Thread(target=self._fetch_host, daemon=True).start()

    def _set_bg(self, color):
        if self._cache.get("bg") == color:
            return
        try:
            self.get_state().background_manager.set_page_color(
                color, update=True, update_ui=False,
            )
        except Exception as e:
            log.debug(f"set_page_color failed: {e}")
            return
        self._cache["bg"] = color

    def _apply(self, slot, fn, kw):
        if self._cache.get(slot) == kw:
            return
        try:
            fn(**kw)
        except Exception as e:
            log.debug(f"label {slot} failed: {e}")
            return
        self._cache[slot] = dict(kw)

    def _set_top(self, **kw):
        self._apply("top", self.set_top_label, kw)

    def _set_center(self, **kw):
        self._apply("center", self.set_center_label, kw)

    def _set_bottom(self, **kw):
        self._apply("bottom", self.set_bottom_label, kw)

    def _safe_update(self):
        try:
            self._update_display()
        except Exception as e:
            log.warning(f"Claude usage render {self.SECTION}: {e}")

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
            self._cache = {}
            self._safe_update()

    def _update_display(self):
        try:
            data = json.loads(USAGE_JSON.read_text())
        except FileNotFoundError:
            self._set_bg(_BG_CLAUDE)
            self._set_top(text="", font_size=10)
            self._set_center(text="--", font_size=20, color=_C_LIGHT)
            self._set_bottom(text=self.LABEL, font_size=10, color=_C_LIGHT)
            return
        except Exception as e:
            log.error(f"Claude {self.SECTION} usage read error: {e}")
            self._set_bg(_BG_ERR)
            self._set_center(text="ERR", font_size=18, color=_C_WHITE)
            self._set_bottom(text=self.LABEL, font_size=10, color=_C_LIGHT)
            return

        section = data.get(self.SECTION, {})
        pct = section.get("percent", -1)

        if pct < 0 or "error" in data:
            self._set_bg(_BG_ERR)
            self._set_top(text="", font_size=10)
            self._set_center(text="ERR", font_size=20, color=_C_WHITE)
            self._set_bottom(text=self.LABEL, font_size=10, color=_C_LIGHT)
            return

        pct = int(pct)
        color = _C_DARK_HI if pct >= 80 else _C_WHITE

        remaining = format_remaining(section.get("resets_at"), weekly=self.WEEKLY)

        self._set_bg(_BG_CLAUDE)
        self._set_top(text=remaining, font_size=14, color=_C_LIGHT)
        self._set_center(text=f"{pct}%", font_size=24, color=color)
        self._set_bottom(text=self.LABEL, font_size=10, color=_C_LIGHT)
