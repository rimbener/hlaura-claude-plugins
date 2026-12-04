"""Track which proposals were applied or dismissed, and feed that back into the next review.

  feedback.py              print the prompt section (dismissed / applied lists)
  feedback.py set <id> <applied|dismissed|new>     id looks like 2026-11-26#2

State file: <data dir>/state.json  {"state":{"states":{"<date>#<n>":{"status":..,"updatedAt":..}}},"version":1}
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_dir, ensure_data_dir  # noqa: E402

LIMIT = 80


def _state_path():
    return data_dir() / "state.json"


def _load():
    try:
        return json.loads(_state_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"state": {"states": {}}, "version": 1}
    except (OSError, ValueError) as e:
        print(f"feedback: unreadable state.json ignored: {e}", file=sys.stderr)
        return {"state": {"states": {}}, "version": 1}


def _title(date, n):
    d = data_dir() / "reports"
    try:
        for p in json.loads((d / f"{date}.json").read_text(encoding="utf-8")).get("proposals", []):
            if int(p["n"]) == n:
                return p["title"]
    except Exception:
        pass
    try:
        for line in (d / f"{date}.md").read_text(encoding="utf-8").splitlines():
            m = re.match(r"^## (\d+)\.\s+(.*)", line)
            if m and int(m.group(1)) == n:
                return m.group(2).strip()
    except Exception:
        pass
    return None


def prompt_section() -> str:
    st = _load()
    states = ((st.get("state") if isinstance(st, dict) else None) or {}).get("states") or {}
    if not isinstance(states, dict):
        states = {}
    lists = {"dismissed": [], "applied": []}
    for pid, s in states.items():
        s = s if isinstance(s, dict) else {}
        st = s.get("status")
        m = re.match(r"^(\d{4}-\d{2}-\d{2}(?:-\d{4})?)#(\d+)$", pid)
        if st in lists and m:
            t = _title(m.group(1), int(m.group(2)))
            if t:
                lists[st].append((str(s.get("updatedAt") or ""), f"- {t} ({pid})"))
    blocks = []
    if lists["dismissed"]:
        blocks.append("Do not propose these again (the user dismissed them):")
        blocks += [t for _, t in sorted(lists["dismissed"], reverse=True)[:LIMIT]]
    if lists["applied"]:
        if blocks:
            blocks.append("")
        blocks.append("Already applied (do not propose again; only flag them if the evidence shows the fix is not working):")
        blocks += [t for _, t in sorted(lists["applied"], reverse=True)[:LIMIT]]
    return "\n".join(blocks)


def set_status(pid: str, status: str):
    if not re.match(r"^\d{4}-\d{2}-\d{2}(?:-\d{4})?#\d+$", pid) or status not in ("applied", "dismissed", "new"):
        sys.exit("usage: feedback.py set <YYYY-MM-DD[-HHMM]#n> <applied|dismissed|new>")
    st = _load()
    if not isinstance(st, dict) or not isinstance(st.get("state", {}), dict):
        st = {"state": {"states": {}}, "version": 1}
    st.setdefault("state", {}).setdefault("states", {})[pid] = {
        "status": status, "updatedAt": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")}
    ensure_data_dir()
    p = _state_path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2), encoding="utf-8")
    tmp.replace(p)
    print(f"{pid} -> {status}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "set":
        set_status(sys.argv[2], sys.argv[3])
    else:
        s = prompt_section()
        if s:
            print(s)
