"""Shared paths and config for the daily-review plugin. Standard library only."""
import json
import os
import re
from pathlib import Path

DEFAULTS = {
    "hours": 24,                 # minimum look-back window (the run also covers time since the last success, up to 72h)
    "profiles": None,            # list of Claude config dirs; None = auto-detect ~/.claude*
    "claude_config_dir": None,   # CLAUDE_CONFIG_DIR for the review run (your login); None = default login
    "claude_bin": None,          # full path to claude; None = auto-detect
    "extra_instructions": "",    # extra rules appended to the review prompt
    "redact_terms": [],          # words (company names, etc.) masked before the digest leaves the machine
    "max_proposals": 7,
    "notify": True,
    "per_session_chars": 12000,
    "total_chars": 350000,
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def data_dir() -> Path:
    return Path(os.environ.get("DAILY_REVIEW_DIR") or Path.home() / ".claude-daily-review")


def ensure_data_dir() -> Path:
    d = data_dir()
    d.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
    return d


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    p = data_dir() / "config.json"
    try:
        user = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(user, dict):
            raise ValueError("config.json must be a JSON object")
        cfg.update(user)
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        print(f"config.json ignored: {e}", flush=True)
    # type checks: a bad value falls back to the default
    for k, kind in (("hours", int), ("max_proposals", int), ("per_session_chars", int), ("total_chars", int)):
        try:
            cfg[k] = max(1, int(cfg[k]))
        except (TypeError, ValueError):
            cfg[k] = DEFAULTS[k]
    if cfg["profiles"] is not None and not (isinstance(cfg["profiles"], list) and all(isinstance(x, str) for x in cfg["profiles"])):
        print("config.json: 'profiles' must be a list of strings; using auto-detect", flush=True)
        cfg["profiles"] = None
    if not isinstance(cfg["redact_terms"], list):
        cfg["redact_terms"] = []
    cfg["notify"] = bool(cfg["notify"])
    return cfg


def detect_profiles() -> list[Path]:
    """Claude config dirs that hold transcripts: ~/.claude, ~/.claude-*, and $CLAUDE_CONFIG_DIR."""
    found = []
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    if env:
        found.append(Path(env).expanduser())
    found += sorted(Path.home().glob(".claude*"))
    out = []
    for p in found:
        if (p / "projects").is_dir() and p not in out:
            out.append(p)
    return out


def profile_name(root: Path) -> str:
    n = root.name
    if n == ".claude":
        return "default"
    return n[len(".claude-"):] if n.startswith(".claude-") else n
