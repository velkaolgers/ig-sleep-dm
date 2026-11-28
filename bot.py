"""
Comment keyword -> one private DM with the free guide.
Uses only Meta's official Instagram API (Instagram Login, graph.instagram.com).
No external packages needed.

Secrets / variables (set in GitHub):
  IG_TOKEN    (secret)   long-lived Instagram user access token
  GUIDE_URL   (variable) link to The Deep Sleep Method
  KEYWORDS    (variable) optional, comma separated, default "SLEEP"
  DM_TEXT     (variable) optional, message text; {link} is replaced by GUIDE_URL
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

TOKEN = os.environ["IG_TOKEN"].strip()
VERSION = os.environ.get("IG_API_VERSION") or "v23.0"
# Instagram Login tokens start with "IG"; Facebook Page tokens (Page route) start with "EA".
PAGE_ROUTE = not TOKEN.startswith("IG")
API = ("https://graph.facebook.com/" if PAGE_ROUTE else "https://graph.instagram.com/") + VERSION
GUIDE_URL = os.environ.get("GUIDE_URL", "").strip() or "https://mylife.coach/deep-sleep-guide"
KEYWORDS = [k.strip().lower() for k in (os.environ.get("KEYWORDS") or "SLEEP").split(",") if k.strip()]
DM_TEXT = os.environ.get("DM_TEXT", "").strip() or (
    "Hi, so lovely that you're here! 🌙\n\n"
    "Here is your free guide, The Deep Sleep Method:\n{link}\n\n"
    "Sweet dreams,\nVelka"
)
DRY_RUN = os.environ.get("DRY_RUN", "") == "1"
STATE_FILE = "state.json"
MAX_POSTS = int(os.environ.get("MAX_POSTS") or "15")
WINDOW = timedelta(days=7)  # Meta allows a private reply within 7 days of the comment


def call(method, path, params=None, body=None):
    params = dict(params or {})
    params["access_token"] = TOKEN
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise RuntimeError(f"{method} {path} -> {e.code}: {detail}") from None


def paged(path, params, limit_pages=5):
    out, nxt = [], None
    res = call("GET", path, params)
    for _ in range(limit_pages):
        out.extend(res.get("data", []))
        nxt = res.get("paging", {}).get("next")
        if not nxt:
            break
        with urllib.request.urlopen(nxt, timeout=30) as r:
            res = json.loads(r.read())
    return out


def has_keyword(text):
    t = (text or "").lower()
    return any(re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", t) for k in KEYWORDS)


def parse_time(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"replied": {}}


def save_state(state):
    now = datetime.now(timezone.utc)
    # forget comment ids older than 14 days, keeps the file small
    state["replied"] = {
        cid: ts for cid, ts in state["replied"].items()
        if now - parse_time(ts) < timedelta(days=14)
    }
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=1, sort_keys=True)
        f.write("\n")


def main():
    if not GUIDE_URL:
        sys.exit("GUIDE_URL is not set")
    if PAGE_ROUTE:
        page = call("GET", "me", {"fields": "id,name,instagram_business_account{id,username}"})
        ig = page.get("instagram_business_account") or {}
        if not ig:
            sys.exit(f"Page {page.get('name')} has no Instagram account linked")
        my_id, sender_id, username = str(ig["id"]), str(page["id"]), ig.get("username")
    else:
        me = call("GET", "me", {"fields": "user_id,username"})
        my_id = str(me.get("user_id") or me.get("id"))
        sender_id, username = my_id, me.get("username")
    print(f"Account: @{username}  route: {'page' if PAGE_ROUTE else 'instagram'}  keywords: {KEYWORDS}")

    state = load_state()
    now = datetime.now(timezone.utc)
    sent = 0
    errors = 0

    media = call("GET", f"{my_id}/media", {"fields": "id,timestamp", "limit": MAX_POSTS}).get("data", [])
    for m in media:
        comments = paged(f"{m['id']}/comments", {"fields": "id,text,timestamp,from{id,username}", "limit": 50})
        for c in comments:
            cid = c["id"]
            if cid in state["replied"]:
                continue
            if str(c.get("from", {}).get("id")) == my_id:
                continue  # my own comments
            if now - parse_time(c["timestamp"]) > WINDOW:
                continue
            if not has_keyword(c.get("text")):
                continue
            text = DM_TEXT.replace("{link}", GUIDE_URL)
            who = c.get("from", {}).get("username", "?")
            if DRY_RUN:
                print(f"[dry run] would DM @{who} for comment {cid}")
                continue
            try:
                call("POST", f"{sender_id}/messages", body={
                    "recipient": {"comment_id": cid},
                    "message": {"text": text},
                })
                print(f"Sent guide to @{who} (comment {cid})")
                sent += 1
                state["replied"][cid] = c["timestamp"]
            except RuntimeError as e:
                print(f"Could not DM @{who} (comment {cid}): {e}")
                errors += 1  # not marked as done, so it is tried again next run

    save_state(state)
    print(f"Done. Sent: {sent}, errors: {errors}")


if __name__ == "__main__":
    main()
