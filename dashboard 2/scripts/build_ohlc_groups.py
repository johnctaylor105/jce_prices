"""Daily OHLC for every JSE counter, one file per sector group, for the
dashboard's candlestick and I-MR charts.

Source: jce_prices data/history.csv (prices in cents, divided by 100).
Open, high, low and close are scaled by adj_close / close so the series is
adjusted for dividends and corporate actions; last_close is the actual close.
Each row is one counter; d, o, h, l, c, v are arrays of equal length
(d = date as YYYYMMDD). Days without an opening price are left out.
"""
import csv, json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from sectors import SECTOR
from etf_categories import NOT_ETF, etf_category

src, outdir = sys.argv[1], sys.argv[2]
GROUPS = {"Basic Materials": "bm", "Financials": "fin", "Property": "prop", "Consumer Services": "cs",
          "Consumer Goods": "cg", "Industrials": "ind", "Technology": "tech", "Telecommunications": "tel",
          "Health Care": "hc", "Oil & Gas": "og", "ETFs": "etf"}
latest = json.load(open(f"{src}/data/latest.json"))
info = {r["code"]: r for r in latest["rows"]}
series = {}
for r in csv.DictReader(open(f"{src}/data/history.csv")):
    if r["code"] in info and r["open"]:
        series.setdefault(r["code"], []).append(r)

def rnd(x):
    return round(x, 2) if abs(x) >= 10 else round(x, 4)

files = {g: [] for g in GROUPS.values()}
for code, s in series.items():
    if len(s) < 20:
        continue
    s.sort(key=lambda r: r["date"])
    i = info[code]
    kind = "Share" if code in NOT_ETF else i["type"]
    group = "ETFs" if kind == "ETF" else SECTOR.get(code)
    if group not in GROUPS:
        continue
    d, o, h, l, c, v = [], [], [], [], [], []
    for r in s:
        f = float(r["adj_close"]) / float(r["close"]) / 100
        d.append(int(r["date"].replace("-", "")))
        o.append(rnd(float(r["open"]) * f)); h.append(rnd(float(r["high"]) * f))
        l.append(rnd(float(r["low"]) * f)); c.append(rnd(float(r["close"]) * f))
        v.append(int(float(r["volume"] or 0)))
    files[GROUPS[group]].append({
        "code": code, "name": i["name"], "type": kind, "group": group,
        "etf_cat": etf_category(code, i["name"]) if kind == "ETF" else None,
        "last_close": round(float(s[-1]["close"]) / 100, 2), "last_date": s[-1]["date"],
        "days": len(d), "d": d, "o": o, "h": h, "l": l, "c": c, "v": v,
    })
tot = 0
for g, rows in files.items():
    rows.sort(key=lambda r: r["name"].lower())
    p = f"{outdir}/ohlc_{g}.json"
    json.dump({"rows": rows, "meta": [
        {"label": "build_ohlc_groups.py", "value": open(__file__).read(), "type": "code", "lang": "python"},
        {"label": "Input", "value": "jce_prices data/history.csv and data/latest.json"},
    ]}, open(p, "w"), separators=(",", ":"))
    sz = os.path.getsize(p); tot += sz
    print(g, len(rows), f"{sz/1e6:.2f} MB")
print("total", f"{tot/1e6:.2f} MB")
