"""Commit posted.json and push, merging with whatever another run pushed in between."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
MSG = sys.argv[1] if len(sys.argv) > 1 else "log"


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, check=check, capture_output=True, text=True)


def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def main():
    ours = load(ROOT / "posted.json") or {}
    for attempt in range(1, 6):
        git("fetch", "-q", "origin", "main")
        git("reset", "-q", "--hard", "origin/main")
        posted = load(ROOT / "posted.json") or {}
        for date, ids in ours.items():
            posted[date] = {**posted.get(date, {}), **ids}
        (ROOT / "posted.json").write_text(json.dumps(posted, ensure_ascii=False, indent=2))
        git("add", "posted.json")
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            print("Nothing to save")
            return
        git("commit", "-q", "-m", MSG)
        if git("push", "-q", "origin", "HEAD:main", check=False).returncode == 0:
            print(f"Saved ({MSG}) on attempt {attempt}")
            return
        print(f"Push rejected on attempt {attempt}, retrying")
    sys.exit("Could not push the log after 5 attempts")


if __name__ == "__main__":
    main()
