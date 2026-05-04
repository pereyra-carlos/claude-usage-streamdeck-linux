# claude-usage-streamdeck-linux

Show your Claude.ai usage — **session %, weekly %, time-to-reset** — on an Elgato Stream Deck, on Linux.

```
┌──── Session ─────┐  ┌──── Weekly ─────┐
│  2h 47m          │  │  3d 12h         │   top label: time until reset
│                  │  │                 │
│      34%         │  │      67%        │   center: utilization
│                  │  │                 │
│  Session         │  │  Weekly         │
└──────────────────┘  └─────────────────┘
   cyan < 50%      amarillo < 80%      rojo ≥ 80%
```

Tap a button to force a refresh. The systemd timer refreshes automatically every 5 minutes.

## Why this exists

If you live in Claude all day, knowing how much of your **5h session** and your **weekly cap** you've already burned changes whether you start a long conversation now or wait. The data is in `claude.ai/settings/usage`, but you don't want to open a tab every time. A button on the deck is enough.

Read the long-form post (motivation + every gotcha I hit): **[blog post — link to be added]**.

## Requirements

- **Linux**. Tested on Ubuntu 24.04. The plugin half assumes [StreamController](https://github.com/StreamController/StreamController) installed as Flatpak (`com.core447.StreamController`).
- **Firefox**, logged into `claude.ai`. The fetch script reads cookies from your default Firefox profile.
- **Python 3.10+** on the host (not inside the Flatpak sandbox).
- An Elgato Stream Deck (any size, two free keys).

> Why Linux-only: the plugin half targets StreamController, which is a Linux-native open-source alternative to Elgato's official software. The fetch script is just Python and would work on macOS/Windows, but the integration story is different there. PRs welcome.

> Why Firefox-only: the script reads cookies from `~/.mozilla/firefox/<profile>/cookies.sqlite`. Adapting to Chrome/Chromium is straightforward (different SQLite schema, key encryption) but not done yet.

## Install

```bash
git clone https://github.com/pereyra-carlos/claude-usage-streamdeck-linux.git
cd claude-usage-streamdeck-linux
./install.sh
```

That script:

1. Copies `fetch_usage.py` to `~/.local/bin/claude-usage-fetch` and `pip install --user`s `curl_cffi` + `loguru`.
2. Installs `claude-usage.service` + `claude-usage.timer` to `~/.config/systemd/user/` and enables the timer (every 5 minutes).
3. Copies the plugin to `~/.var/app/com.core447.StreamController/data/plugins/com_sauay_ClaudeUsage/`.

After install:

```bash
# 1. confirm the fetch works
claude-usage-fetch --debug

# 2. restart StreamController so it picks up the new plugin
flatpak kill com.core447.StreamController
flatpak run  com.core447.StreamController
```

Then in StreamController, drag **Claude Session Usage** and **Claude Weekly Usage** onto two keys.

## How it works

```
   Firefox (cookies)
        │
        ▼
   fetch_usage.py ────── HTTP ─────▶ claude.ai/api/.../usage
        │                            (Cloudflare-protected)
        ▼
    usage.json ◀────── reads ─────── StreamController plugin
        ▲                                   │
        │                                   ▼
   systemd timer                       Stream Deck button
   (every 5 min)
```

The fetch script and the plugin are split because the StreamController Flatpak sandbox doesn't have access to host Python packages — and `curl_cffi` (needed to bypass Cloudflare) only lives on the host. So:

- The **host script** does HTTP and writes a JSON file.
- The **plugin** only reads the JSON.
- A **systemd timer** keeps the JSON fresh.
- Tapping a button shells out via `flatpak-spawn --host` to force a refresh.

## Configuration

Everything is via env vars, no config file. Set in `~/.config/systemd/user/claude-usage.service` (with `Environment=KEY=value`) for the timer, or your shell rc for manual runs.

| Variable | Default | What it does |
|----------|---------|--------------|
| `CLAUDE_USAGE_DIR` | `$XDG_DATA_HOME/claude-usage` | Where `usage.json` is written. |
| `CLAUDE_USAGE_JSON` | `$CLAUDE_USAGE_DIR/usage.json` | Where the **plugin** reads from. Set both if you change paths. |
| `CLAUDE_ORG_ID` | auto-detected | Skip the org list call if you know your org UUID. |
| `FIREFOX_PROFILE_DIR` | auto-detected via `profiles.ini` | Path to a non-default Firefox profile. |

## Troubleshooting

**`HTTP 403` from claude.ai** — your TLS fingerprint doesn't match Firefox's. Make sure `curl_cffi` is installed in the **host** Python (not inside the Flatpak), and that the script uses `impersonate="firefox"`.

**`No claude.ai cookies found`** — log into claude.ai in Firefox first. The script copies the SQLite DB so it works while Firefox is open, but you have to be logged in.

**The button shows `--` forever** — `usage.json` doesn't exist where the plugin is looking. Check `systemctl --user status claude-usage.service` and `cat ~/.local/share/claude-usage/usage.json`.

**The button stays the wrong color even though I edited the code** — Python `__pycache__`. The action files are versioned (`SessionUsage_v2.py`, `WeeklyUsage_v2.py`) for exactly that reason. If you edit one, bump the version (`_v3.py`), update the import in `main.py`, and restart with `flatpak kill com.core447.StreamController`. See the blog post for the long version of this story.

**Flatpak subprocess silently fails** — `flatpak-spawn --host` inherits the sandbox `cwd` (`/app/bin/StreamController`) which doesn't exist on the host. The plugin already passes `cwd=str(Path.home())`. If you fork the code and lose that line, this is what happens.

**Timer never fires** — check the unit type. The service is `Type=oneshot`, so the timer **must** use `OnCalendar=`, not `OnUnitActiveSec=` (which counts from "last active" and never advances for a oneshot).

## Caveats

- The Claude.ai usage endpoint is **internal and undocumented**. It can change without notice. If it does, I'll patch and tag.
- **Org auto-detect picks the first org returned by the API.** If you have multiple, set `CLAUDE_ORG_ID` explicitly.
- **Refresh is every 5 minutes.** Lower it if you really need to, but the data doesn't move that fast and you'll just spend cookies.

## License

MIT — see [LICENSE](LICENSE).

## Author

Carlos Pereyra — [@cpereyra82](https://github.com/pereyra-carlos)
