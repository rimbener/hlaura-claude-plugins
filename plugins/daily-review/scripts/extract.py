"""Condense the last N hours of Claude Code transcripts into a redacted text digest."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from common import detect_profiles, profile_name
from redact import redact


def _clip(s, n):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n] + "…"


def _ts(o):
    try:
        t = datetime.fromisoformat(str(o["timestamp"]).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _session_lines(raw_lines, cutoff, rd):
    """Return (lines, cwd). Redacts each raw text BEFORE clipping so a clipped secret cannot leak."""
    lines, cwd = [], None
    clip = lambda s, n: _clip(rd(str(s)), n)  # noqa: E731
    for raw in raw_lines:
        try:
            o = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(o, dict) or o.get("type") not in ("user", "assistant") or o.get("isSidechain"):
            continue
        t = _ts(o)
        if not t or t < cutoff:
            continue
        cwd = cwd or (o.get("cwd") if isinstance(o.get("cwd"), str) else None)
        msg = o.get("message")
        content = msg.get("content") if isinstance(msg, dict) else None
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        if not isinstance(content, list):
            continue
        for b in content:
            if isinstance(b, str):
                b = {"type": "text", "text": b}
            if not isinstance(b, dict):
                continue
            k = b.get("type")
            if o["type"] == "user" and k == "text":
                txt = str(b.get("text", ""))
                if txt.startswith("<system-reminder>") or txt.startswith("<local-command"):
                    continue
                lines.append("USER: " + clip(txt, 1500))
            elif o["type"] == "user" and k == "tool_result" and b.get("is_error"):
                c = b.get("content")
                c = c if isinstance(c, str) else json.dumps(c)
                lines.append("TOOL ERROR: " + clip(c, 300))
            elif o["type"] == "assistant" and k == "text":
                lines.append("CLAUDE: " + clip(b.get("text", ""), 600))
            elif o["type"] == "assistant" and k == "tool_use":
                lines.append(f"  [tool {b.get('name')}] " + clip(json.dumps(b.get("input", {})), 200))
    return lines, cwd


def build(cfg: dict) -> tuple[str, int]:
    """Return (digest_text, session_count). The digest is already redacted."""
    hours = int(cfg["hours"])
    per, total_cap = int(cfg["per_session_chars"]), int(cfg["total_chars"])
    terms = cfg.get("redact_terms")
    rd = lambda s: redact(s, terms)  # noqa: E731
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    roots = [Path(p).expanduser() for p in cfg["profiles"]] if cfg.get("profiles") else detect_profiles()

    files = []
    for root in roots:
        for f in root.glob("projects/*/*.jsonl"):
            try:
                mt = f.stat().st_mtime
            except OSError:
                continue
            if mt >= cutoff.timestamp():
                files.append((mt, root, f))
    files.sort(key=lambda x: x[0], reverse=True)  # newest sessions first

    out, total, sessions, omitted = [], 0, 0, 0
    for _, root, f in files:
        try:
            lines, cwd = _session_lines(f.read_text(encoding="utf-8", errors="replace").splitlines(), cutoff, rd)
        except Exception:
            continue  # one bad file never kills the run
        if not any(l.startswith("USER:") for l in lines):
            continue
        body = "\n".join(lines)
        if len(body) > per:
            body = body[: per // 2] + "\n…[middle trimmed]…\n" + body[-(per // 2):]
        block = f"\n===== SESSION profile={profile_name(root)} cwd={rd(str(cwd))} file={f.name} =====\n{body}\n"
        if total + len(block) > total_cap:
            omitted += 1
            continue
        out.append(block)
        total += len(block)
        sessions += 1
    note = f"\n[digest truncated: {omitted} older sessions omitted]\n" if omitted else ""
    return f"# Transcript digest: last {hours}h, {sessions} sessions\n" + "".join(out) + note, sessions
