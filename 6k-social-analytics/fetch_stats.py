#!/usr/bin/env python3
"""
6K UNITED! Social Analytics – täglicher Abruf der Followerzahlen über die offiziellen APIs.

Liest Zugangsdaten aus Umgebungsvariablen (in GitHub: Settings → Secrets → Actions)
und schreibt einen Messpunkt pro Plattform und Tag in docs/data/history.csv.

Fehlt für eine Plattform ein Zugang, wird sie einfach übersprungen.
Nur Python-Standardbibliothek, keine Installation nötig.
"""
import csv
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "docs" / "data"
HISTORY = DATA_DIR / "history.csv"
STATUS = DATA_DIR / "status.json"
FIELDS = ["date", "platform", "followers", "posts", "extra", "source"]

GRAPH_VERSION = os.environ.get("META_GRAPH_VERSION", "v25.0")
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).date().isoformat()  # Berlin (Winterzeit reicht)


def http_json(url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise RuntimeError(f"HTTP {e.code}: {detail}") from None


# ---------------------------------------------------------------- Plattformen

def fetch_facebook():
    token, page_id = os.environ.get("META_PAGE_TOKEN"), os.environ.get("FB_PAGE_ID")
    if not (token and page_id):
        return None
    q = urllib.parse.urlencode({"fields": "followers_count,fan_count", "access_token": token})
    d = http_json(f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}?{q}")
    return {"followers": d.get("followers_count"), "posts": "", "extra": d.get("fan_count", "")}


def fetch_instagram():
    token, ig_id = os.environ.get("META_PAGE_TOKEN"), os.environ.get("IG_USER_ID")
    if not (token and ig_id):
        return None
    q = urllib.parse.urlencode({"fields": "followers_count,media_count", "access_token": token})
    d = http_json(f"https://graph.facebook.com/{GRAPH_VERSION}/{ig_id}?{q}")
    return {"followers": d.get("followers_count"), "posts": d.get("media_count", ""), "extra": ""}


def fetch_youtube():
    key = os.environ.get("YT_API_KEY")
    channel = os.environ.get("YT_CHANNEL_ID", "UCKGDcy_3szhJpmwm49tIZTA")
    if not key:
        return None
    q = urllib.parse.urlencode({"part": "statistics", "id": channel, "key": key})
    d = http_json(f"https://www.googleapis.com/youtube/v3/channels?{q}")
    s = d["items"][0]["statistics"]
    # Hinweis: YouTube rundet subscriberCount öffentlich auf 3 signifikante Stellen.
    return {"followers": s.get("subscriberCount"), "posts": s.get("videoCount", ""), "extra": s.get("viewCount", "")}


def fetch_tiktok():
    ck, cs, rt = (os.environ.get(k) for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"))
    if not (ck and cs and rt):
        return None
    tok = http_json(
        "https://open.tiktokapis.com/v2/oauth/token/",
        data={"client_key": ck, "client_secret": cs, "grant_type": "refresh_token", "refresh_token": rt},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if "access_token" not in tok:
        raise RuntimeError(f"Token-Erneuerung fehlgeschlagen: {tok}")
    new_rt = tok.get("refresh_token")
    if new_rt and new_rt != rt:
        rotate_tiktok_secret(new_rt)
    q = urllib.parse.urlencode({"fields": "follower_count,following_count,likes_count,video_count"})
    d = http_json(
        f"https://open.tiktokapis.com/v2/user/info/?{q}",
        headers={"Authorization": f"Bearer {tok['access_token']}"},
    )
    u = d.get("data", {}).get("user", {})
    if "follower_count" not in u:
        raise RuntimeError(f"Unerwartete Antwort: {d}")
    return {"followers": u["follower_count"], "posts": u.get("video_count", ""), "extra": u.get("likes_count", "")}


def rotate_tiktok_secret(new_token):
    """Speichert einen neuen TikTok-Refresh-Token automatisch, falls GH_PAT gesetzt ist."""
    if not (os.environ.get("GH_PAT") and os.environ.get("GITHUB_REPOSITORY")):
        print("  Hinweis: TikTok hat einen neuen Refresh-Token ausgegeben. Ohne GH_PAT wird er nicht gespeichert.")
        return
    env = dict(os.environ, GH_TOKEN=os.environ["GH_PAT"])
    subprocess.run(
        ["gh", "secret", "set", "TIKTOK_REFRESH_TOKEN", "--repo", os.environ["GITHUB_REPOSITORY"]],
        input=new_token.encode(), env=env, check=True,
    )
    print("  TikTok-Refresh-Token automatisch aktualisiert.")


PLATFORMS = {
    "instagram": fetch_instagram,
    "tiktok": fetch_tiktok,
    "youtube": fetch_youtube,
    "facebook": fetch_facebook,
}


# ---------------------------------------------------------------- Speichern

def load_rows():
    if not HISTORY.exists():
        return []
    with HISTORY.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_rows(rows):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["date"], r["platform"], r["source"]))
    with HISTORY.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in FIELDS} for r in rows)


def upsert(rows, new):
    key = (new["date"], new["platform"], new["source"])
    rows[:] = [r for r in rows if (r["date"], r["platform"], r["source"]) != key]
    rows.append(new)


def main():
    rows = load_rows()
    status = {"last_run": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "platforms": {}}
    for name, fn in PLATFORMS.items():
        try:
            res = fn()
            if res is None:
                status["platforms"][name] = {"ok": False, "message": "nicht eingerichtet"}
                print(f"– {name}: nicht eingerichtet, übersprungen")
                continue
            upsert(rows, {"date": TODAY, "platform": name, "source": "api",
                          "followers": res["followers"], "posts": res["posts"], "extra": res["extra"]})
            status["platforms"][name] = {"ok": True, "followers": int(res["followers"])}
            print(f"✓ {name}: {res['followers']}")
        except Exception as e:  # eine Plattform darf die anderen nicht blockieren
            status["platforms"][name] = {"ok": False, "message": str(e)[:300]}
            print(f"✗ {name}: {e}", file=sys.stderr)
    save_rows(rows)
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = [n for n, p in status["platforms"].items() if not p["ok"] and p.get("message") != "nicht eingerichtet"]
    # Fehlercode, damit GitHub per Mail Bescheid gibt (die Daten werden trotzdem gespeichert).
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
