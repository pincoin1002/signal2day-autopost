"""Daily auto-poster for @signal2day (Threads): main post with the fortune image + two chained replies.

Flow per run:
  1. Pick today's entry (Asia/Taipei) from schedule.json; skip parts already recorded in posted.json.
  2. Draw img/<date>.jpg, push it so Threads can fetch it from this public repo.
  3. Threads: image post -> reply 1 (牡羊-處女) -> reply 2 (天秤-雙魚, replies to reply 1).
  4. Refresh the long-lived token (60-day expiry).
Env: THREADS_TOKEN (required); FORCE_DATE=YYYY-MM-DD, DRY_RUN=1 (optional).
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).parent
TH = "https://graph.threads.net/v1.0"
REPO = os.environ.get("GITHUB_REPOSITORY", "pincoin1002/signal2day-autopost")
MEDIA_BASE = os.environ.get("MEDIA_BASE", f"https://raw.githubusercontent.com/{REPO}/main/img/")
POST_TIME = "08:00"
TZ = dt.timezone(dt.timedelta(hours=8))
TOKEN = os.environ.get("THREADS_TOKEN", "").strip()
DRY = os.environ.get("DRY_RUN") == "1"
WINDOW = 5.2 * 3600  # a run this close to the post time waits for it itself


def call(method, url, **kw):
    r = requests.request(method, url, timeout=120, **kw)
    try:
        data = r.json()
    except ValueError:
        data = {"raw": r.text[:300]}
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(f"{method} {url.split('?')[0]} -> {r.status_code} {data}")
    return data


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, check=check, capture_output=True, text=True)


def publish_image(date, entry):
    """Draw today's image, commit it, and wait until the raw URL serves it."""
    from render import render
    (ROOT / "img").mkdir(exist_ok=True)
    path = ROOT / "img" / f"{date}.jpg"
    render(entry, path)
    git("config", "user.name", "autopost-bot")
    git("config", "user.email", "autopost-bot@users.noreply.github.com")
    for attempt in range(5):
        git("add", str(path))
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            break
        git("commit", "-q", "-m", f"img {date}")
        if git("push", "-q", "origin", "HEAD:main", check=False).returncode == 0:
            break
        git("pull", "--rebase", "-q", check=False)
    url = MEDIA_BASE + f"{date}.jpg"
    size = path.stat().st_size
    for _ in range(40):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) == size:
                return url
        except requests.RequestException:
            pass
        time.sleep(15)
    raise RuntimeError(f"image not reachable: {url}")


def create_and_publish(payload, label):
    c = call("POST", f"{TH}/me/threads", data=dict(payload, access_token=TOKEN))
    cid = c["id"]
    for _ in range(40):
        d = call("GET", f"{TH}/{cid}", params={"fields": "status,error_message", "access_token": TOKEN})
        if d.get("status") == "FINISHED":
            break
        if d.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"{label} container {d.get('status')}: {d.get('error_message')}")
        time.sleep(5)
    else:
        raise RuntimeError(f"{label} container timed out")
    return call("POST", f"{TH}/me/threads_publish", data={"creation_id": cid, "access_token": TOKEN})["id"]


def find_existing(today, text):
    """Double-post guard: a post or reply made today (Taipei) whose text starts like `text`."""
    head = text.split("\n")[0].strip()[:30]
    for edge in ("threads", "replies"):
        try:
            data = call("GET", f"{TH}/me/{edge}", params={"fields": "id,text,timestamp", "limit": 15, "access_token": TOKEN})
        except RuntimeError as e:
            print(f"duplicate check ({edge}) skipped:", e)
            continue
        for m in data.get("data", []):
            try:
                day = dt.datetime.strptime(m.get("timestamp"), "%Y-%m-%dT%H:%M:%S%z").astimezone(TZ).date().isoformat()
            except (TypeError, ValueError):
                continue
            if day == today and head and (m.get("text") or "").strip().startswith(head):
                return m["id"]
    return None


def step(key, today, text, fn, done, save, tries=3, gap=120):
    """Run one part (main / r1 / r2) with retries; never post a part twice."""
    if key in done:
        return done[key]
    for i in range(1, tries + 1):
        hit = find_existing(today, text)
        if hit:
            print(f"{key}: already on Threads ({hit})")
            done[key] = hit
            save()
            return hit
        try:
            done[key] = fn()
            save()
            print(f"{key} posted: {done[key]}")
            return done[key]
        except RuntimeError as e:
            print(f"{key} attempt {i}/{tries} failed: {e}")
            if i == tries:
                raise
            time.sleep(gap)


def refresh_token():
    if not TOKEN:
        return
    try:
        d = call("GET", "https://graph.threads.net/refresh_access_token",
                 params={"grant_type": "th_refresh_token", "access_token": TOKEN})
        days = int(d.get("expires_in", 0)) // 86400
        same = d.get("access_token") == TOKEN
        print(f"Threads token refreshed, valid ~{days} days{'' if same else ' (NEW TOKEN STRING: update the secret)'}")
    except RuntimeError as e:
        print("Threads token refresh failed:", e)


def nap(seconds):
    s = max(0, min(seconds, 5 * 3600))
    if s and not DRY:
        print(f"Napping {int(s)} s before handing over to the next run")
        time.sleep(s)


def main():
    today = os.environ.get("FORCE_DATE") or dt.datetime.now(TZ).date().isoformat()
    sched = json.loads((ROOT / "schedule.json").read_text())
    log_path = ROOT / "posted.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    entry = next((e for e in sched if e["d"] == today), None)
    chained = (os.environ.get("GITHUB_EVENT_NAME") == "schedule" or os.environ.get("CHAIN") == "1") and not os.environ.get("FORCE_DATE")
    if not entry:
        print(f"No post scheduled for {today}")
        refresh_token()
        if chained:
            nap(3600)
        return
    done = log.get(today, {})
    complete = all(k in done for k in ("main", "r1", "r2"))
    hh, mm = map(int, POST_TIME.split(":"))
    target = dt.datetime.combine(dt.date.fromisoformat(today), dt.time(hh, mm), TZ)
    if chained:
        if complete:
            print("Already posted today")
            nxt = next((e for e in sched if e["d"] > today), None)
            if nxt:
                t2 = dt.datetime.combine(dt.date.fromisoformat(nxt["d"]), dt.time(hh, mm), TZ)
                nap((t2 - dt.datetime.now(TZ)).total_seconds() - WINDOW)
            return
        wait = (target - dt.datetime.now(TZ)).total_seconds()
        if wait > WINDOW:
            print(f"Too early (post time {POST_TIME})")
            nap(wait - WINDOW)
            return
        if wait > 0:
            print(f"Waiting {int(wait)} s until {target:%H:%M}")
            time.sleep(wait)
            git("pull", "--rebase", "-q", check=False)
            log = json.loads(log_path.read_text()) if log_path.exists() else {}
            done = log.get(today, {})
    for k in ("t", "r1", "r2"):
        if len(entry[k]) > 500:
            sys.exit(f"{today} {k} is {len(entry[k])} chars (limit 500)")
    if DRY:
        print(entry["t"], entry["r1"], entry["r2"], sep="\n---\n")
        return
    if not TOKEN:
        sys.exit("THREADS_TOKEN is not set")

    def save():
        log[today] = done
        log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2))

    try:
        if "main" not in done:
            url = publish_image(today, entry)
        main_id = step("main", today, entry["t"], lambda: create_and_publish(
            {"media_type": "IMAGE", "image_url": url, "text": entry["t"]}, "main"), done, save)
        time.sleep(8)
        r1_id = step("r1", today, entry["r1"], lambda: create_and_publish(
            {"media_type": "TEXT", "text": entry["r1"], "reply_to_id": main_id}, "r1"), done, save)
        time.sleep(8)
        step("r2", today, entry["r2"], lambda: create_and_publish(
            {"media_type": "TEXT", "text": entry["r2"], "reply_to_id": r1_id}, "r2"), done, save)
    finally:
        refresh_token()


if __name__ == "__main__":
    main()
