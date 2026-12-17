#!/usr/bin/env python3
"""
Einmal-Helfer für TikTok.

1. Öffnet den TikTok-Login für deine Entwickler-App.
2. Du meldest dich mit dem 6K-UNITED-Konto an und bestätigst.
3. Du kopierst die Adresse, auf der du danach landest, hier hinein.
4. Das Skript holt den Refresh-Token (ein Jahr gültig) für das GitHub-Secret.

Aufruf:  python3 setup/tiktok_auth.py
"""
import getpass
import json
import secrets
import urllib.parse
import urllib.request
import webbrowser


def main():
    print("TikTok-Setup für 6K UNITED! Social Analytics\n")
    client_key = input("Client Key (TikTok Developer Portal → deine App): ").strip()
    client_secret = getpass.getpass("Client Secret (wird nicht angezeigt): ").strip()
    redirect = input("Redirect-URI (genau wie in der App eingetragen, z. B. https://NAME.github.io/6k-social-analytics/): ").strip()

    state = secrets.token_urlsafe(12)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": client_key, "scope": "user.info.basic,user.info.stats",
        "response_type": "code", "redirect_uri": redirect, "state": state,
    })
    print("\nIm Browser öffnet sich jetzt TikTok. Mit dem 6K-UNITED-Konto anmelden und zustimmen.")
    print(f"Falls sich nichts öffnet, diese Adresse aufrufen:\n{url}\n")
    webbrowser.open(url)

    back = input("Danach die komplette Adresse aus der Browserzeile hier einfügen: ").strip()
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(back).query)
    if qs.get("state", [""])[0] != state:
        raise SystemExit("Die Adresse passt nicht zu diesem Login-Versuch. Bitte noch einmal starten.")
    code = qs.get("code", [""])[0]
    if not code:
        raise SystemExit(f"Kein Code in der Adresse gefunden: {qs}")

    body = urllib.parse.urlencode({
        "client_key": client_key, "client_secret": client_secret, "code": code,
        "grant_type": "authorization_code", "redirect_uri": redirect,
    }).encode()
    req = urllib.request.Request("https://open.tiktokapis.com/v2/oauth/token/", data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        tok = json.loads(r.read().decode())
    if "refresh_token" not in tok:
        raise SystemExit(f"TikTok hat keinen Token geliefert: {tok}")
    if "user.info.stats" not in tok.get("scope", ""):
        print("\n!! Achtung: Die Berechtigung user.info.stats fehlt – ohne sie gibt es keine Followerzahl.")

    print("\n──────── Diese Werte als GitHub-Secrets eintragen ────────")
    print(f"TIKTOK_CLIENT_KEY     = {client_key}")
    print("TIKTOK_CLIENT_SECRET  = (dein Client Secret)")
    print(f"TIKTOK_REFRESH_TOKEN  = {tok['refresh_token']}")
    days = int(tok.get("refresh_expires_in", 0)) // 86400
    print(f"\nRefresh-Token gültig für ca. {days} Tage.")


if __name__ == "__main__":
    main()
