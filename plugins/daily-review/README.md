# daily-review

Daily review of your Claude Code sessions. A scheduled job reads the last 24 hours of local transcripts, asks Claude for up to 7 improvements (CLAUDE.md rules, skills, permission entries, fixes), and shows the report at your next session start. Nothing is applied without your approval.

## Install

```
/plugin marketplace add rimbener/hlaura-claude-plugins
/plugin install daily-review@hlaura-claude-plugins
/daily-review:setup
```

Needs Python 3.9+ and the `claude` CLI on the machine.

## Skills

- `/daily-review:setup` install or change the daily schedule
- `/daily-review:uninstall` remove the daily schedule and, if you want, the data
- `/daily-review:run` run a review now
- `/daily-review:apply` walk through the latest report, check each cause, apply what you approve

## Uninstall

1. Run `/daily-review:uninstall`. It removes the daily job and asks before it deletes anything else.
2. Run `/plugin uninstall daily-review`. Do this last. The script path goes away with the plugin.

By hand: `python3 <plugin path>/scripts/schedule.py uninstall`.

The data folder `~/.claude-daily-review` stays unless you delete it. Reports may hold private data. To delete: `rm -rf ~/.claude-daily-review`.

## How it works

1. Scheduler (launchd on macOS, systemd user timer or cron on Linux, Task Scheduler on Windows) runs `~/.claude-daily-review/bin/review.py` daily.
2. `extract.py` builds a digest from `~/.claude*/projects/*/*.jsonl`.
3. `redact.py` masks tokens, keys, emails and your `redact_terms`.
4. `claude -p` returns structured JSON. The run is isolated: no built-in tools, no MCP servers, no skills or slash commands, an empty working folder, no session saved. The prompt and digest go in on stdin. Fallback: Markdown run.
5. Report goes to `~/.claude-daily-review/reports/<date>.md` and `.json` (`<date>-HHMM` on a second run the same day). The window covers the time since the last success, up to 72 hours, so a closed laptop loses nothing.
6. A SessionStart hook tells Claude about the unread report once. If a run fails, the hook reports that instead, and the error is in `logs/review.err`.
7. `apply` records applied or dismissed ids in `state.json`. The next review does not repeat them.

## Privacy

- The digest (redacted) is sent to Claude through your own `claude` login. No other service, no extra key.
- Redaction is best effort. Add company and client names to `redact_terms`.
- Folder paths (`cwd`) are sent. They can contain your user name and project names. Add them to `redact_terms` if that matters.
- The `apply` skill treats the report as untrusted and only edits CLAUDE.md, settings, skills and commands files.
- The data folder is created with owner-only permissions on macOS and Linux.
- Reports and state stay on your machine in `~/.claude-daily-review/`.

## Config

`~/.claude-daily-review/config.json`, all keys optional: `hours`, `profiles` (list of config dirs), `claude_config_dir`, `claude_bin`, `redact_terms`, `extra_instructions`, `max_proposals`, `notify`. Set `DAILY_REVIEW_DIR` to move the data folder.

## Limits

- The reviewer sees a digest, not your code. Its stated cause can be wrong. `apply` checks the cause first.
- Logs rotate once at 1 MB (one old copy is kept).
- Linux systemd: the timer does not run while you are logged out unless you run `loginctl enable-linger $USER`. Missed runs catch up at the next login.
- Windows: enable "run as soon as possible after a missed start" in the task settings. The `claude` on PATH should be the native `claude.exe`.
- Notifications: macOS and Linux (`notify-send`) only. On Windows, the hook shows the report at session start.
- After a plugin update, run `/daily-review:setup` again to refresh the copied scripts.
- Windows and Linux paths are written but not yet tested on real machines.
