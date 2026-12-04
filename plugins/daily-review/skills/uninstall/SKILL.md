---
name: uninstall
description: Remove the daily schedule and, if the user wants, the data folder. Run before you remove the plugin.
disable-model-invocation: true
---

Remove the daily review. Use `python3`; on Windows use `python`.

1. Tell the user what will happen, then ask before you run anything:
   - The daily job is removed: launchd plist (macOS), systemd user timer or cron line (Linux), Task Scheduler task (Windows).
   - `~/.claude-daily-review` stays unless they say to delete it. It holds copied scripts, `config.json`, logs, `state.json` and reports. Reports may hold private data.
2. Run: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schedule.py" uninstall`
3. Run `schedule.py status`. Show the result. The job must be gone.
4. Ask if they want to delete the data folder. Only after a yes, delete it. Show the exact path first (`DAILY_REVIEW_DIR` can move it). Do not delete anything else.
5. Tell the user to run `/plugin uninstall daily-review` last. Do it after step 2, because the script path goes away with the plugin.
