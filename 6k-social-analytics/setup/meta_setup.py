#!/usr/bin/env python3
"""
Einmal-Helfer für Facebook + Instagram.

Macht aus einem kurzlebigen Token aus dem Graph API Explorer einen dauerhaften
Seiten-Token und findet die IDs der 6K-UNITED-Facebook-Seite und des verknüpften
Instagram-Kontos. Am Ende stehen die drei Werte da, die du als GitHub-Secrets einträgst.

Aufruf:  python3 setup/meta_setup.py
"""
import getpass
import json
import urllib.parse
import urllib.request

V = "v25.0"


def get(path, **params):
    url = f"https://graph.facebook.com/{V}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"\nFehler von Meta ({e.code}): {e.read().decode(errors='replace')}")


def main():
    print("Meta-Setup für 6K UNITED! Social Analytics\n")
    app_id = input("App-ID (developers.facebook.com → deine App → Einstellungen → Allgemein): ").strip()
    app_secret = getpass.getpass("App-Geheimcode (wird nicht angezeigt): ").strip()
    short = getpass.getpass("Token aus dem Graph API Explorer (wird nicht angezeigt): ").strip()

    long_user = get("oauth/access_token", grant_type="fb_exchange_token",
                    client_id=app_id, client_secret=app_secret, fb_exchange_token=short)["access_token"]
    pages = get("me/accounts", access_token=long_user,
                fields="id,name,access_token,instagram_business_account{id,username}")["data"]
    if not pages:
        raise SystemExit("Keine Facebook-Seiten gefunden. Hat der Token die Berechtigung pages_show_list?")

    for i, p in enumerate(pages, 1):
        ig = p.get("instagram_business_account") or {}
        print(f"  {i}. {p['name']}  (Instagram: @{ig.get('username', '– nicht verknüpft')})")
    pick = pages[int(input("\nWelche Seite ist 6K UNITED? Nummer: ")) - 1]
    ig = pick.get("instagram_business_account") or {}

    info = get("debug_token", input_token=pick["access_token"], access_token=f"{app_id}|{app_secret}")["data"]
    expires = "läuft nicht ab ✓" if info.get("expires_at", 0) == 0 else f"läuft ab (Unix-Zeit {info['expires_at']})"

    print("\n──────── Diese Werte als GitHub-Secrets eintragen ────────")
    print(f"FB_PAGE_ID        = {pick['id']}")
    print(f"IG_USER_ID        = {ig.get('id', '!! Instagram nicht mit der Seite verknüpft')}")
    print(f"META_PAGE_TOKEN   = {pick['access_token']}")
    print(f"\nSeiten-Token: {expires}")
    print("Wichtig: Den Token niemandem schicken und nirgends öffentlich ablegen.")


if __name__ == "__main__":
    main()
