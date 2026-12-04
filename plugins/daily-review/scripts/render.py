"""Turn `claude -p --output-format json --json-schema` output into reports/<date>.json and .md."""
import json
import os
import re
import sys
from pathlib import Path

TEXT_FIELDS = ("title", "evidence", "proposal", "howToApply")


class RenderError(Exception):
    pass


def normalize(raw, date, max_n=7):
    if not isinstance(raw, dict) or not isinstance(raw.get("proposals"), list):
        raise RenderError("structured output has no proposals list")
    props = []
    for i, p in enumerate(raw["proposals"][:max_n], 1):
        if not isinstance(p, dict):
            raise RenderError(f"proposal {i} is not an object")
        for k in TEXT_FIELDS:
            if not isinstance(p.get(k), str) or not p[k].strip():
                raise RenderError(f"proposal {i} missing {k}")
        cwd = p.get("cwd")
        props.append({
            "n": i,
            "title": p["title"].strip(),
            "evidence": p["evidence"].strip(),
            "proposal": p["proposal"].strip(),
            "howToApply": p["howToApply"].strip(),
            "profiles": list(dict.fromkeys(x for x in p.get("profiles") or [] if isinstance(x, str))),
            "files": list(dict.fromkeys(x for x in p.get("files") or [] if isinstance(x, str) and x.strip())),
            "cwd": cwd if isinstance(cwd, str) and os.path.isabs(cwd) else None,
        })
    lines = str(raw.get("summary") or "").strip().splitlines()
    summary = lines[0] if lines else ""
    phrase = re.sub(r"^\d+\s+proposals?\s*[—–-]\s*", "", re.sub(r"^SUMMARY:\s*", "", summary)).strip()
    n = len(props)
    if not phrase:
        phrase = props[0]["title"] if props else "nothing worth changing today"
    return {"version": 1, "date": date, "summary": f"{n} proposal{'' if n == 1 else 's'} — {phrase}", "proposals": props}


_BLOCK = re.compile(r"^(\s*[-*+] |\s*\d+[.)] |```|\||#)")


def _field(label, text):
    return f"**{label}:**\n{text}" if _BLOCK.match(text) else f"**{label}:** {text}"


def to_md(report):
    out = [f"SUMMARY: {report['summary']}", "", f"# Claude Code daily review — {report['date']}", ""]
    for p in report["proposals"]:
        out += [f"## {p['n']}. {p['title']}", "", _field("Evidence", p["evidence"]), "",
                _field("Proposal", p["proposal"]), "", _field("How to apply", p["howToApply"]), ""]
    return "\n".join(out)


def _write_atomic(path: Path, text: str):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    return tmp


def render_claude_output(src_text: str, date: str, reports: Path, max_n=7, stem=None) -> str:
    """Validate Claude's JSON output and write <stem>.json + <stem>.md (stem defaults to date). Returns the summary."""
    stem = stem or date
    try:
        out = json.loads(src_text)
    except ValueError as e:
        raise RenderError(f"cannot parse claude output: {e}")
    if not isinstance(out, dict):
        raise RenderError("claude output is not a JSON object")
    if out.get("is_error") or out.get("subtype") != "success":
        raise RenderError(f"claude run failed: subtype={out.get('subtype')} is_error={out.get('is_error')}")
    raw = out.get("structured_output")
    if raw is None:
        try:
            raw = json.loads(out.get("result") or "")
        except (ValueError, TypeError):
            raise RenderError("no structured_output in claude output")
    report = normalize(raw, date, max_n)
    jp, mp = reports / f"{stem}.json", reports / f"{stem}.md"
    jt = _write_atomic(jp, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    mt = _write_atomic(mp, to_md(report))
    os.replace(jt, jp)
    os.replace(mt, mp)
    return report["summary"]


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "md":
    sys.stdout.write(to_md(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))))
