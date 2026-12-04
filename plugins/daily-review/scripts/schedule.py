"""Install, remove or show the daily schedule. macOS: launchd. Linux: systemd user timer, else cron. Windows: Task Scheduler.

  python3 schedule.py install [--time HH:MM] [--dry-run]
  python3 schedule.py uninstall [--dry-run]
  python3 schedule.py status

install copies the scripts to <data dir>/bin so the schedule survives plugin updates.
Run `install` again after you update the plugin. The job runs `review.py --data-dir <data dir>`.
If CLAUDE_CONFIG_DIR is set when you install, it is saved in config.json as claude_config_dir
(that is the Claude login the scheduled job uses).
"""
import argparse
import json
import os
import platform
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_dir, ensure_data_dir  # noqa: E402

HERE = Path(__file__).resolve().parent
LABEL = "com.claude-daily-review"
TASK = "ClaudeDailyReview"
CRON_TAG = "# claude-daily-review"
FILES = ["common.py", "redact.py", "extract.py", "feedback.py", "render.py", "review.py",
         "morning_check.py", "schema.json", "prompt.md", "prompt-json.md", "prompt-markdown.md"]


def sh(cmd, dry, check=True, **kw):
    print("  $ " + " ".join(map(str, cmd)))
    if dry:
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return subprocess.run(cmd, check=check, text=True, capture_output=True, **kw)


def copy_scripts(dry):
    dest = data_dir() / "bin"
    print(f"copy scripts -> {dest}")
    if not dry:
        ensure_data_dir()
        dest.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            shutil.copy2(HERE / f, dest / f)
        (data_dir() / "logs").mkdir(exist_ok=True)
        cfgp = data_dir() / "config.json"
        try:
            cfg = json.loads(cfgp.read_text(encoding="utf-8")) if cfgp.exists() else {}
            if not isinstance(cfg, dict):
                raise ValueError("not an object")
        except (OSError, ValueError) as e:
            sys.exit(f"config.json is unreadable ({e}). Fix or delete {cfgp}, then run install again.")
        changed = False
        claude = shutil.which("claude")
        if claude and not cfg.get("claude_bin"):
            cfg["claude_bin"] = claude  # schedulers have a minimal PATH
            changed = True
        env_cfg = os.environ.get("CLAUDE_CONFIG_DIR")
        if env_cfg and not cfg.get("claude_config_dir"):
            cfg["claude_config_dir"] = env_cfg  # the login the job uses
            print(f"claude_config_dir saved: {env_cfg}")
            changed = True
        if changed:
            cfgp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return dest / "review.py"


def hhmm(s):
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", s)
    if not m:
        sys.exit("time must be HH:MM (24h)")
    return int(m[1]), int(m[2])


def mac_plist():
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def systemd_dir():
    return Path.home() / ".config" / "systemd" / "user"


def has_systemd():
    return bool(shutil.which("systemctl")) and subprocess.run(
        ["systemctl", "--user", "show-environment"], capture_output=True).returncode == 0


def read_crontab():
    """Current crontab text. Stops (never returns '') when crontab fails for a reason other than 'no crontab'."""
    if not shutil.which("crontab"):
        sys.exit("crontab is not installed. Install cron or use a systemd user session.")
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    if r.returncode == 0:
        return r.stdout
    if "no crontab" in (r.stderr or "").lower():
        return ""
    sys.exit(f"crontab -l failed, so I will not touch your crontab: {r.stderr.strip()}")


def write_crontab(lines):
    subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=True)


def job_command(script):
    return [sys.executable, str(script), "--data-dir", str(data_dir())]


def install(time, dry):
    h, m = hhmm(time)
    script = copy_scripts(dry)
    cmd, log = job_command(script), data_dir() / "logs"
    path_env = os.environ.get("PATH", "")  # npm-installed claude needs node on PATH
    osn = platform.system()
    if osn == "Darwin":
        launcher = data_dir() / "bin" / "claude-daily-review"  # macOS shows this name, not "python3.x", in Login Items
        print(f"write {launcher}")
        if not dry:
            launcher.write_text("#!/bin/sh\nexec " + " ".join(shlex.quote(c) for c in cmd) + "\n", encoding="utf-8")
            launcher.chmod(0o755)
        plist = {"Label": LABEL, "ProgramArguments": [str(launcher)],
                 "StartCalendarInterval": {"Hour": h, "Minute": m},
                 "EnvironmentVariables": {"PATH": path_env},
                 "StandardOutPath": str(log / "review.log"), "StandardErrorPath": str(log / "review.err")}
        print(f"write {mac_plist()}")
        if not dry:
            mac_plist().parent.mkdir(parents=True, exist_ok=True)
            with open(mac_plist(), "wb") as f:
                plistlib.dump(plist, f)
        dom = f"gui/{os.getuid()}"
        sh(["launchctl", "bootout", dom, str(mac_plist())], dry, check=False)
        r = sh(["launchctl", "bootstrap", dom, str(mac_plist())], dry, check=False)
        if r.returncode != 0 and not dry:  # bootout can still be settling
            import time as _t
            _t.sleep(2)
            sh(["launchctl", "bootstrap", dom, str(mac_plist())], dry)
    elif osn == "Linux" and has_systemd():
        d = systemd_dir()
        exec_start = " ".join(shlex.quote(c).replace("%", "%%") for c in cmd)
        svc = (f"[Unit]\nDescription=Claude daily review\n\n[Service]\nType=oneshot\nExecStart={exec_start}\n"
               f"Environment=\"PATH={path_env}\"\n"
               f"StandardOutput=append:{log / 'review.log'}\nStandardError=append:{log / 'review.err'}\n")
        tmr = (f"[Unit]\nDescription=Claude daily review timer\n\n[Timer]\nOnCalendar=*-*-* {h:02d}:{m:02d}:00\n"
               "Persistent=true\n\n[Install]\nWantedBy=timers.target\n")
        print(f"write {d}/claude-daily-review.service and .timer")
        if not dry:
            d.mkdir(parents=True, exist_ok=True)
            (d / "claude-daily-review.service").write_text(svc, encoding="utf-8")
            (d / "claude-daily-review.timer").write_text(tmr, encoding="utf-8")
        sh(["systemctl", "--user", "daemon-reload"], dry)
        sh(["systemctl", "--user", "enable", "--now", "claude-daily-review.timer"], dry)
        print("note: the timer does not run while you are logged out unless you run: loginctl enable-linger $USER")
        print("      missed runs are caught up at the next login (Persistent=true)")
    elif osn == "Linux":
        quoted = " ".join(shlex.quote(c) for c in cmd).replace("%", "\\%")
        line = (f"{m} {h} * * * PATH={shlex.quote(path_env).replace('%', chr(92) + '%')} {quoted} "
                f">> {shlex.quote(str(log / 'review.log'))} 2>> {shlex.quote(str(log / 'review.err'))} {CRON_TAG}")
        print("add cron line: " + line)
        if not dry:
            keep = [l for l in read_crontab().splitlines() if CRON_TAG not in l]
            write_crontab(keep + [line])
        else:
            read_crontab() if shutil.which("crontab") else None
    elif osn == "Windows":
        pyw = Path(sys.executable).with_name("pythonw.exe")  # no console window
        exe = str(pyw) if pyw.exists() else sys.executable
        tr = subprocess.list2cmdline([exe, str(script), "--data-dir", str(data_dir())])
        if len(tr) > 255:
            sys.exit("task command is longer than 261 characters (Task Scheduler limit). Use a shorter DAILY_REVIEW_DIR.")
        sh(["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST", f"{h:02d}:{m:02d}", "/TN", TASK, "/TR", tr], dry)
        print("note: Task Scheduler skips a missed run by default. In the task settings, enable 'Run task as soon as possible after a scheduled start is missed'.")
    else:
        sys.exit(f"unsupported OS: {osn}")
    print(f"installed: daily at {h:02d}:{m:02d}" + (" (dry run, nothing changed)" if dry else ""))


def uninstall(dry):
    osn = platform.system()
    if osn == "Darwin":
        sh(["launchctl", "bootout", f"gui/{os.getuid()}", str(mac_plist())], dry, check=False)
        print(f"remove {mac_plist()}")
        if not dry:
            mac_plist().unlink(missing_ok=True)
    elif osn == "Linux" and has_systemd():
        sh(["systemctl", "--user", "disable", "--now", "claude-daily-review.timer"], dry, check=False)
        if not dry:
            for n in ("service", "timer"):
                (systemd_dir() / f"claude-daily-review.{n}").unlink(missing_ok=True)
        sh(["systemctl", "--user", "daemon-reload"], dry, check=False)
    elif osn == "Linux":
        print("remove cron line")
        cur = read_crontab()
        if not dry:
            write_crontab([l for l in cur.splitlines() if CRON_TAG not in l])
    elif osn == "Windows":
        sh(["schtasks", "/Delete", "/F", "/TN", TASK], dry, check=False)
    print("uninstalled" + (" (dry run)" if dry else "") + f". Your data stays in {data_dir()} (reports may hold private data; delete it yourself if you want).")


def status():
    osn = platform.system()
    if osn == "Darwin":
        print("plist:", mac_plist(), "exists" if mac_plist().exists() else "missing")
        r = subprocess.run(["launchctl", "list", LABEL], capture_output=True, text=True)
        print("loaded" if r.returncode == 0 else "not loaded")
    elif osn == "Linux" and has_systemd():
        print(subprocess.run(["systemctl", "--user", "list-timers", "claude-daily-review.timer", "--no-pager"],
                             capture_output=True, text=True).stdout)
    elif osn == "Linux":
        print([l for l in read_crontab().splitlines() if CRON_TAG in l] or "no cron line")
    elif osn == "Windows":
        print(subprocess.run(["schtasks", "/Query", "/TN", TASK], capture_output=True, text=True).stdout or "not installed")
    print("data dir:", data_dir())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["install", "uninstall", "status"])
    ap.add_argument("--time", default="09:00")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"install": lambda: install(a.time, a.dry_run), "uninstall": lambda: uninstall(a.dry_run), "status": status}[a.cmd]()
