Output: return ONLY the structured JSON object (no prose around it):
- "summary": exactly "<N> proposals — <one short phrase naming the top one>".
- "proposals": ranked list. For each:
  - "n": 1, 2, 3… in order.
  - "title": short title (no number).
  - "evidence", "proposal", "howToApply": Markdown. Put exact text or config to paste in fenced code blocks.
  - "profiles": which profiles the change applies to, from the profile names in the digest. Empty if none.
  - "files": every file the change touches, as ~/… or absolute paths.
  - "cwd": absolute folder a session applying this should run in; null if unclear.
