#!/usr/bin/env python3
"""Record this machine's token usage, and push it once a week.

Runs daily because the agents delete their logs; pushes weekly because nobody
needs a commit a day. Usage: publish.py <machine> [--now] [ledger options]
"""

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LOG = Path.home() / ".usage-card.log"
QUIET = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def log(message: str) -> None:
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}\n")
    if sys.stdout:
        print(message)


def call(*command: str) -> str:
    done = subprocess.run(command, cwd=REPO, capture_output=True, text=True, encoding="utf-8", timeout=900, **QUIET)
    if done.returncode:
        raise RuntimeError(f"{' '.join(command[:3])} failed: {(done.stderr or done.stdout).strip()[-600:]}")
    return done.stdout.strip()


def main() -> None:
    machine, *options = [arg for arg in sys.argv[1:] if arg != "--now"]
    ledger = f"data/usage/{machine}.json"
    try:
        call("git", "pull", "--rebase", "--autostash", "--quiet")
        log(call(sys.executable, "scripts/usage_ledger.py", machine, *options))
        last = int(call("git", "log", "-1", "--format=%ct", "--", ledger) or 0)
        if "--now" not in sys.argv and time.time() - last < 6.5 * 86400:
            return
        call("git", "add", ledger)
        if not call("git", "diff", "--cached", "--name-only", "--", ledger):
            return
        call("git", "commit", "--quiet", "-m", f"Update usage from {machine}", "--", ledger)
        for attempt in range(3):     # another machine may push first
            try:
                call("git", "push", "--quiet")
                log("pushed")
                return
            except RuntimeError:
                if attempt == 2:
                    raise
                call("git", "pull", "--rebase", "--autostash", "--quiet")
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        log(f"ERROR {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
