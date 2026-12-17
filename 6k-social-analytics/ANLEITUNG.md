# 6K UNITED! Social Analytics – Einrichtung

Das Tool besteht aus drei Teilen:

1. **Täglicher Abruf** (`fetch_stats.py`): holt jeden Morgen über die offiziellen Schnittstellen die exakten Followerzahlen von Instagram, Facebook, TikTok und YouTube.
2. **Datenablage** (`docs/data/history.csv`): eine Zeile pro Tag und Kanal, wächst automatisch.
3. **Dashboard** (`docs/index.html`): aktueller Stand, Zuwachs über 7 und 30 Tage, Verlauf als Diagramm (7 Tage bis „Alles“) und Tabelle.

Alles läuft kostenlos auf GitHub. Dein Rechner muss dafür nicht an sein.
Zeitaufwand für die Einrichtung: etwa 1,5 bis 2 Stunden, das meiste davon bei Meta und TikTok.

> Meta, TikTok und Google bauen ihre Entwickler-Seiten öfter um. Wenn ein Menüpunkt anders heißt als hier beschrieben, gilt: der Sinn bleibt gleich. Schick mir im Zweifel einen Screenshot.

---

## Schritt 1 – GitHub (15 Min.)

1. Auf [github.com](https://github.com) ein Konto anlegen (falls noch keins da ist).
2. Oben rechts **+ → New repository**. Name: `6k-social-analytics`. Sichtbarkeit: **Public**.
   Kostenlose GitHub-Pages gehen nur mit öffentlichen Repos. Sichtbar sind dann nur Followerzahlen, die ohnehin öffentlich sind. Die Zugangsschlüssel liegen in verschlüsselten „Secrets“ und sind nie öffentlich.
3. Im neuen Repo **Add file → Upload files** und den kompletten Inhalt dieses Ordners hineinziehen (auch den Ordner `.github` – auf dem Mac im Finder mit `Cmd + Shift + .` sichtbar machen). **Commit changes**.
4. **Settings → Pages**: unter „Build and deployment“ *Deploy from a branch*, Branch `main`, Ordner `/docs` → **Save**.
   Nach 1–2 Minuten steht oben die Adresse, etwa `https://DEINNAME.github.io/6k-social-analytics/`. Das ist dein Dashboard (zeigt bis zum ersten Abruf eine Demo-Ansicht).

**Secrets eintragen** (brauchst du in den nächsten Schritten): **Settings → Secrets and variables → Actions → New repository secret**. Name genau so schreiben wie angegeben.

---

## Schritt 2 – YouTube (10 Min., am einfachsten)

1. [console.cloud.google.com](https://console.cloud.google.com) → neues Projekt „6K Analytics“.
2. **APIs & Dienste → Bibliothek** → „YouTube Data API v3“ → **Aktivieren**.
3. **APIs & Dienste → Anmeldedaten → Anmeldedaten erstellen → API-Schlüssel**.
   Empfehlung: den Schlüssel auf „YouTube Data API v3“ beschränken.
4. Secret anlegen: `YT_API_KEY` = der Schlüssel.

Die Kanal-ID von 6K UNITED! (`UCKGDcy_3szhJpmwm49tIZTA`) ist schon eingebaut.

**Einschränkung:** YouTube gibt die Abonnentenzahl über diese Schnittstelle nur auf drei Stellen gerundet heraus (also 21.100, nicht 21.137). Der Verlauf springt deshalb in 100er-Schritten. Die exakten Zahlen kommen über den Insights-Import (Schritt 6) dazu.

---

## Schritt 3 – Facebook + Instagram (30–45 Min.)

Voraussetzung: Das Instagram-Konto ist ein **Business- oder Creator-Konto** und mit der **Facebook-Seite 6K UNITED** verknüpft (in der Meta Business Suite unter *Einstellungen → Konten*). Du brauchst Admin-Rechte auf die Seite.

1. [developers.facebook.com](https://developers.facebook.com) → **Meine Apps → App erstellen**. Als Zweck „Andere“ bzw. App-Typ **Business** wählen, Name z. B. „6K Analytics“.
   Die App bleibt im **Entwicklungsmodus**. Für die eigenen Seiten ist kein App-Review nötig.
2. In der App **Einstellungen → Allgemein**: *App-ID* und *App-Geheimcode* notieren.
3. **Tools → Graph API Explorer** öffnen. Rechts deine App auswählen, dann unter „Berechtigungen“ hinzufügen:
   `pages_show_list`, `pages_read_engagement`, `instagram_basic`, `business_management`
   → **Generate Access Token**, im Popup die Seite 6K UNITED und das Instagram-Konto anhaken und bestätigen.
4. Den angezeigten Token kopieren und im Terminal (Mac: Programme → Dienstprogramme → Terminal) im entpackten Ordner ausführen:
   ```
   python3 setup/meta_setup.py
   ```
   Das Skript fragt App-ID, Geheimcode und Token ab, sucht die Seite und das Instagram-Konto und gibt drei Werte aus.
5. Diese drei als Secrets eintragen: `META_PAGE_TOKEN`, `FB_PAGE_ID`, `IG_USER_ID`.

Der Seiten-Token läuft nicht ab. Er wird nur ungültig, wenn du dein Facebook-Passwort änderst oder die Admin-Rechte auf die Seite verlierst. Dann Schritt 3.3–3.5 wiederholen.

---

## Schritt 4 – TikTok (30 Min.)

1. [developers.tiktok.com](https://developers.tiktok.com) → mit einem TikTok-Konto anmelden → **Manage apps → Connect an app**.
2. Produkt **Login Kit** hinzufügen. Plattform **Web**, als **Redirect URI** deine Dashboard-Adresse aus Schritt 1 eintragen (z. B. `https://DEINNAME.github.io/6k-social-analytics/`).
3. Scopes hinzufügen: `user.info.basic` und **`user.info.stats`** (die liefert die Followerzahl).
4. Oben auf **Sandbox** umstellen und unter *Target users* das Konto **@6k_united** hinzufügen.
   Die Sandbox reicht für den Eigengebrauch. Ein App-Review (Production) brauchst du nur, falls TikTok das später einschränkt.
5. *Client Key* und *Client Secret* notieren, dann im Terminal:
   ```
   python3 setup/tiktok_auth.py
   ```
   Es öffnet sich TikTok → mit **@6k_united** anmelden → zustimmen. Du landest auf deinem Dashboard. Die komplette Adresse aus der Browserzeile ins Terminal kopieren.
6. Secrets anlegen: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`.

**Gut zu wissen:** Der Refresh-Token gilt ein Jahr. Damit du ihn nicht jährlich erneuern musst, kann das Tool ihn selbst aktualisieren. Dafür einmal einen Schlüssel anlegen:
GitHub → Profilbild → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**. Nur dieses Repo auswählen, Berechtigung **Secrets: Read and write**. Als Secret `GH_PAT` eintragen.
Ohne `GH_PAT` läuft alles genauso. Du musst Schritt 4.5 dann nur einmal im Jahr wiederholen. GitHub meldet sich per Mail, wenn der Abruf scheitert.

---

## Schritt 5 – Erster Abruf

Im Repo **Actions → „Followerzahlen abrufen“ → Run workflow**.
Nach etwa einer Minute ist der Lauf grün und das Dashboard zeigt die echten Zahlen. Unten auf der Seite steht, welcher Kanal geklappt hat.

Ab jetzt läuft der Abruf jeden Morgen gegen 6:15 Uhr automatisch.
Schlägt ein Kanal fehl, schickt GitHub dir eine Mail. Die übrigen Kanäle werden trotzdem gespeichert.

---

## Schritt 6 – Vergangenheit nachtragen (optional)

Der automatische Verlauf beginnt mit dem ersten Abruf. Ältere Werte holst du aus den Insights:

| Kanal | Wo exportieren | Was drinsteht |
|---|---|---|
| Instagram & Facebook | Meta Business Suite → Insights → Zielgruppe/Follower → **Exportieren** (CSV) | meist **Zuwächse pro Tag** |
| TikTok | TikTok Studio (Web) → Analysen → Follower → **Daten herunterladen** | je nach Export Gesamtstand oder Zuwachs |
| YouTube | YouTube Studio → Analytics → Erweiterter Modus → Messwert **Abonnenten** → **Exportieren** (CSV) | **Zuwächse pro Tag**, exakt |

Dann im Terminal, z. B.:
```
python3 import_insights.py --platform instagram --file ~/Downloads/Follower.csv --mode gains --dry-run
```
- `--mode gains` bei Zuwächsen, `--mode total` bei Gesamtständen.
- Bei Zuwächsen rechnet das Skript vom ersten API-Wert rückwärts. Oder du gibst selbst einen Anker an: `--anchor 2026-12-17:111234`.
- Erst mit `--dry-run` prüfen, dann ohne ausführen und die geänderte `docs/data/history.csv` auf GitHub hochladen (*Add file → Upload files*).

Bequemer: Schick mir die Export-Dateien, dann trage ich sie ein und gebe dir die fertige `history.csv` zurück.

Importierte Werte sind in der Tabelle mit „·i“ markiert. Gibt es für einen Tag einen API-Wert, hat der Vorrang.

---

## Was wo liegt

```
fetch_stats.py              täglicher Abruf (läuft auf GitHub)
import_insights.py          Historie aus Exporten nachtragen
setup/meta_setup.py         Einmal-Helfer Facebook/Instagram
setup/tiktok_auth.py        Einmal-Helfer TikTok
.github/workflows/daily.yml Zeitplan (täglich 05:17 UTC)
docs/index.html             das Dashboard
docs/data/history.csv       alle Messpunkte
docs/data/status.json       Ergebnis des letzten Abrufs
```

Uhrzeit ändern: in `daily.yml` die Zeile `cron: "17 5 * * *"` anpassen (Stunde in UTC, Berlin = UTC+1 im Winter).
