
import time
import subprocess
import threading
import sys
from pathlib import Path
from datetime import datetime

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_DIR = Path(
    r"E:\Project\Countener UAV AKM"
)

DEBOUNCE_SECONDS = 10

# ==========================================
# GIT FUNCTIONS
# ==========================================

def git(*args):
    return subprocess.run(
        ["git", *args],
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True
    )


def sync_to_github():

    print("\n[SYNC] Checking changes...")

    result = git("add", "-A")

    if result.returncode != 0:
        print("[ERROR]", result.stderr)
        return

    # Check staged changes
    result = git("diff", "--cached", "--quiet")

    if result.returncode == 0:
        print("[SYNC] No changes detected.")
        return

    if result.returncode != 1:
        print("[ERROR] Git diff failed.")
        return

    timestamp = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    result = git(
        "commit",
        "-m",
        f"KiCad Auto-Sync: {timestamp}"
    )

    if result.returncode != 0:
        print("[ERROR]", result.stderr)
        return

    print("[GIT] Commit successful.")

    # Push to existing upstream
    upstream = git(
        "rev-parse",
        "--abbrev-ref",
        "--symbolic-full-name",
        "@{u}"
    )

    if upstream.returncode == 0:
        result = git("push")
    else:
        branch = git(
            "branch",
            "--show-current"
        ).stdout.strip()

        result = git(
            "push",
            "-u",
            "origin",
            branch
        )

    if result.returncode == 0:
        print("[SUCCESS] GitHub synchronized!")
    else:
        print("[PUSH ERROR]", result.stderr)


# ==========================================
# FILE WATCHER
# ==========================================

class KiCadHandler(FileSystemEventHandler):

    def __init__(self):
        self.timer = None
        self.lock = threading.Lock()

    def should_ignore(self, path):

        p = Path(path)

        if ".git" in p.parts:
            return True

        if "fp-info-cache" in p.name:
            return True

        if p.name.endswith(".lck"):
            return True

        if p.name.endswith("~"):
            return True

        if "-backups" in p.parts:
            return True

        return False

    def on_any_event(self, event):

        if event.is_directory:
            return

        if self.should_ignore(event.src_path):
            return

        if event.event_type not in (
            "modified",
            "created",
            "deleted",
            "moved"
        ):
            return

        self.schedule_sync()

    def schedule_sync(self):

        with self.lock:

            if self.timer:
                self.timer.cancel()

            self.timer = threading.Timer(
                DEBOUNCE_SECONDS,
                self.run_sync
            )

            self.timer.daemon = True
            self.timer.start()

        print("[WATCHER] Change detected. Waiting...")

    def run_sync(self):
        sync_to_github()


# ==========================================
# MAIN
# ==========================================

if not PROJECT_DIR.is_dir():
    sys.exit("Project directory not found!")

if not (PROJECT_DIR / ".git").exists():
    sys.exit("This folder is not a Git repository!")

print("================================")
print("       KICAD AUTO SYNC")
print("================================")
print("Project:", PROJECT_DIR)
print("Debounce:", DEBOUNCE_SECONDS, "seconds")
print("Status: ACTIVE")
print("Press CTRL+C to stop.")
print("================================")

observer = Observer()

observer.schedule(
    KiCadHandler(),
    str(PROJECT_DIR),
    recursive=True
)

observer.start()

try:
    while True:
        time.sleep(1)

except KeyboardInterrupt:
    observer.stop()
    print("\nAuto-Sync stopped.")

observer.join()
s