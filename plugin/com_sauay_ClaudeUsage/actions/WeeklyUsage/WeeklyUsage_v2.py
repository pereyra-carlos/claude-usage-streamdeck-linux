import json
import os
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


class WeeklyUsage(ActionBase):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_configuration = False

    def on_ready(self):
        self._update_display()

    def on_tick(self):
        self._update_display()

    def _update_display(self):
        try:
            data = json.loads(USAGE_JSON.read_text())
            weekly = data.get("weekly", {})
            pct = weekly.get("percent", -1)

            if pct < 0 or "error" in data:
                self.set_top_label(text="", font_size=10)
                self.set_center_label(text="ERR", font_size=20, color=[255, 80, 80, 255])
                self.set_bottom_label(text="Weekly", font_size=10)
                return

            pct = int(pct)

            if pct < 50:
                color = [100, 220, 255, 255]
            elif pct < 80:
                color = [255, 200, 50, 255]
            else:
                color = [255, 80, 80, 255]

            remaining = format_remaining(weekly.get("resets_at"), weekly=True)

            self.set_top_label(text=remaining, font_size=14, color=[180, 180, 180, 255])
            self.set_center_label(text=f"{pct}%", font_size=24, color=color)
            self.set_bottom_label(text="Weekly", font_size=10, color=[180, 180, 180, 255])
            self.set_background_color(color=[30, 30, 40, 255])

        except FileNotFoundError:
            self.set_top_label(text="", font_size=10)
            self.set_center_label(text="--", font_size=20)
            self.set_bottom_label(text="Weekly", font_size=10)
        except Exception as e:
            log.error(f"Claude weekly usage display error: {e}")
            self.set_center_label(text="ERR", font_size=18)
