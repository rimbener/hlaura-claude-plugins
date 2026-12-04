"""Remove secrets and personal data from text before it is sent to Claude. Best effort."""
import re

_NAME = r"[A-Za-z0-9_]*(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|credential)[A-Za-z0-9_]*"
_PATTERNS = [
    # Private keys: whole block, or an open-ended block when the end marker is missing
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), "[REDACTED-KEY]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*", re.S), "[REDACTED-KEY]"),
    # URL credentials: scheme://user:pass@host
    (re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^\s/:@]+:[^\s/@]+@"), r"\1[REDACTED]@"),
    # Known token shapes
    (re.compile(r"\b(?:sk|pk|rk)[-_](?:live_|test_)?[A-Za-z0-9_-]{16,}"), "[REDACTED-TOKEN]"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"), "[REDACTED-TOKEN]"),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}|\bnpm_[A-Za-z0-9]{30,}|\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"), "[REDACTED-TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b|\bASIA[0-9A-Z]{16}\b"), "[REDACTED-AWS-KEY]"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), "[REDACTED-TOKEN]"),
    (re.compile(r"hooks\.slack\.com/services/[A-Za-z0-9/_-]+"), "hooks.slack.com/services/[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"), "[REDACTED-TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "[REDACTED-JWT]"),
    # Authorization headers and CLI flags
    (re.compile(r"(?i)\bAuthorization:\s*\S+(?:\s+\S+)?"), "Authorization: [REDACTED]"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}"), "Bearer [REDACTED]"),
    (re.compile(r"(?i)(--?(?:token|password|passwd|secret|api-key|apikey)[ =])['\"]?[^\s'\"]+['\"]?"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\bsshpass\s+-p\s*['\"]?[^\s'\"]+['\"]?"), "sshpass -p [REDACTED]"),
    # NAME=value, NAME: value, "NAME": "value" (quoted values may hold spaces)
    (re.compile(r"(?i)(" + _NAME + r")([\"']?\s*[:=]\s*)\"[^\"\n]{2,}\""), r'\1\2"[REDACTED]"'),
    (re.compile(r"(?i)(" + _NAME + r")([\"']?\s*[:=]\s*)'[^'\n]{2,}'"), r"\1\2'[REDACTED]'"),
    (re.compile(r"(?i)(" + _NAME + r")([\"']?\s*[:=]\s*)[^\s\"',;]{4,}"), r"\1\2[REDACTED]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED-EMAIL]"),
    # Long mixed tokens (with / + = allowed from 40 chars)
    (re.compile(r"(?<![A-Za-z0-9/+=_-])(?=[A-Za-z0-9/+=_-]*\d)(?=[A-Za-z0-9/+=_-]*[a-z])(?=[A-Za-z0-9/+=_-]*[A-Z])[A-Za-z0-9/+=_-]{40,}(?![A-Za-z0-9/+=_-])"), "[REDACTED-LONG-TOKEN]"),
    (re.compile(r"\b(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{40,}\b"), "[REDACTED-LONG-TOKEN]"),
]


def redact(text: str, terms=()) -> str:
    for rx, rep in _PATTERNS:
        text = rx.sub(rep, text)
    for t in terms or ():
        if isinstance(t, str) and t.strip():
            text = re.sub(re.escape(t.strip()), "[REDACTED]", text, flags=re.I)
    return text
