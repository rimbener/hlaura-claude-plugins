---
name: setup
description: Install, change or remove the daily schedule for the review. Run once after installing the plugin.
disable-model-invocation: true
---

Set up the daily review schedule. Use `python3`; on Windows use `python`.

1. Ask which Claude login the scheduled job should use. The job runs with no terminal, so it needs a fixed login.
   - If the user has one login, use the default.
   - If they use several profiles (for example `CLAUDE_CONFIG_DIR=~/.claude-work`), ask which folder. Install with that variable set, or write `claude_config_dir` in `config.json`.
2. Tell the user what will happen, then ask before you run anything:
   - Scripts copy to `~/.claude-daily-review/bin`. `config.json` there is created or updated (`claude_bin`, `claude_config_dir`).
   - A daily job is created: launchd (macOS), systemd user timer or cron (Linux), Task Scheduler (Windows). Default time 09:00; ask if they want another (24h HH:MM).
   - The job reads local Claude Code transcripts, masks secrets (best effort), and sends the digest to `claude -p` with their own login. The run has no tools, no MCP servers and no skills.
   - Folder paths (cwd) are sent too, so the home folder user name is visible to Claude.
3. Run the installer, first with `--dry-run` if the user wants to see the actions:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schedule.py" install --time 09:00`
4. Run `schedule.py status` and show the result.
5. Prove it works: run `python3 ~/.claude-daily-review/bin/review.py --dry-run`. It builds the digest and sends nothing. Show the session count.
6. Tell the user about `config.json` (optional keys: `hours`, `profiles`, `claude_config_dir`, `claude_bin`, `redact_terms`, `extra_instructions`, `max_proposals`, `notify`). Suggest `redact_terms` for company or client names.
7. To remove: `schedule.py uninstall`. It leaves `~/.claude-daily-review` (reports may hold private data). Run `install` again after a plugin update to refresh the copied scripts.
