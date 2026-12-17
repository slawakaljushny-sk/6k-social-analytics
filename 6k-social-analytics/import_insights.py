#!/usr/bin/env python3
"""
Historie nachtragen aus Insights-Exporten (Meta Business Suite, TikTok Studio, YouTube Studio)
oder aus einer selbst gepflegten Tabelle.

Zwei Arten von Exporten gibt es:
  --mode total   Die Spalte enthält den Gesamtstand pro Tag (z. B. 21.480 Follower).
  --mode gains   Die Spalte enthält Zuwächse pro Tag (z. B. +35). Dann braucht das Skript
                 einen bekannten Gesamtstand als Anker (--anchor) und rechnet rückwärts.
                 Ohne --anchor nimmt es den frühesten API-Wert dieser Plattform aus history.csv.

Beispiele:
  python3 import_insights.py --platform instagram --file Follower.csv --mode gains
  python3 import_insights.py --platform youtube --file Tabellendaten.csv --mode gains \
          --value-col "Abonnenten" --anchor 2026-12-17:21137
  python3 import_insights.py --platform facebook --file meine_liste.csv --mode total

Das Skript zeigt vorher die erkannten Spalten an. Mit --dry-run wird nichts gespeichert.
"""
import argparse
import csv
import datetime as dt
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_stats import load_rows, save_rows, upsert  # noqa: E402

DATE_HINTS = ("date", "datum", "day", "tag")
DATE_RE = re.compile(r"\b(date|datum|day|tag)\b", re.I)
VALUE_HINTS = ("follower", "abonnent", "subscriber", "fans", "gefällt", "likes", "follows", "zuwachs", "gained")


def read_table(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    lines = [l for l in text.splitlines() if l.strip() and not l.lower().startswith("sep=")]
    sample = "\n".join(lines[:20])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO("\n".join(lines)), dialect))
    # Kopfzeile = erste Zeile, die nach Datum klingt (Meta-Exporte haben oft eine Titelzeile davor)
    for i, r in enumerate(rows):
        if any(DATE_RE.search(c) for c in r):
            return rows[i], rows[i + 1:]
    return rows[0], rows[1:]


def pick(header, wanted, hints, label):
    if wanted:
        if wanted not in header:
            raise SystemExit(f"Spalte '{wanted}' nicht gefunden. Vorhanden: {header}")
        return header.index(wanted)
    for i, h in enumerate(header):
        if (DATE_RE.search(h) if hints is DATE_HINTS else any(k in h.lower() for k in hints)):
            return i
    raise SystemExit(f"Keine {label}-Spalte erkannt. Bitte mit --{label}-col angeben. Vorhanden: {header}")


def parse_date(s):
    s = s.strip().split("T")[0].split(" ")[0]
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%y", "%b %d, %Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def parse_num(s):
    s = re.sub(r"[^\d,.\-+]", "", s.strip())
    if not s or s in "+-":
        return None
    s = s.replace(".", "").replace(",", "") if re.fullmatch(r"[+-]?\d{1,3}([.,]\d{3})+", s) else s.replace(",", ".")
    try:
        return round(float(s))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", required=True, choices=["instagram", "tiktok", "youtube", "facebook"])
    ap.add_argument("--file", required=True)
    ap.add_argument("--mode", required=True, choices=["total", "gains"])
    ap.add_argument("--date-col")
    ap.add_argument("--value-col")
    ap.add_argument("--anchor", help="bekannter Gesamtstand, Format JJJJ-MM-TT:ZAHL")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    header, body = read_table(a.file)
    di = pick(header, a.date_col, DATE_HINTS, "date")
    vi = pick(header, a.value_col, VALUE_HINTS, "value")
    print(f"Datum aus Spalte '{header[di]}', Werte aus Spalte '{header[vi]}'")

    series = {}
    for r in body:
        if len(r) <= max(di, vi):
            continue
        d, v = parse_date(r[di]), parse_num(r[vi])
        if d and v is not None:
            series[d] = series.get(d, 0) + v if a.mode == "gains" else v
    if not series:
        raise SystemExit("Keine verwertbaren Zeilen gefunden.")

    rows = load_rows()
    if a.mode == "gains":
        if a.anchor:
            ad, av = a.anchor.split(":")
            anchor_date, anchor_val = dt.date.fromisoformat(ad), int(av)
        else:
            api = sorted((r for r in rows if r["platform"] == a.platform and r["source"] == "api"),
                         key=lambda r: r["date"])
            if not api:
                raise SystemExit("Kein Anker vorhanden. Bitte --anchor JJJJ-MM-TT:ZAHL angeben "
                                 "(z. B. heutiger Stand aus der App).")
            anchor_date, anchor_val = dt.date.fromisoformat(api[0]["date"]), int(float(api[0]["followers"]))
        # Stand am Ende von Tag d = Anker − Summe der Zuwächse nach d bis einschließlich Ankertag
        days = sorted(series)
        totals = {}
        for d in days:
            if d > anchor_date:
                continue
            later = sum(series[x] for x in days if d < x <= anchor_date)
            totals[d] = anchor_val - later
        series = totals
        print(f"Anker: {anchor_val} am {anchor_date}")

    for d, v in sorted(series.items()):
        upsert(rows, {"date": d.isoformat(), "platform": a.platform, "source": "import",
                      "followers": v, "posts": "", "extra": ""})
    first, last = min(series), max(series)
    print(f"{len(series)} Tage für {a.platform}: {first} ({series[first]}) bis {last} ({series[last]})")
    if a.dry_run:
        print("Testlauf – nichts gespeichert.")
    else:
        save_rows(rows)
        print("Gespeichert in docs/data/history.csv. Jetzt committen und pushen (oder auf GitHub hochladen).")


if __name__ == "__main__":
    main()
