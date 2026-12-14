"""Build JSE heatmap data for trailing periods from jce_prices data/history.csv.

For each period of N trading days ending on the latest date (as_of):
  base date  = the trading day N days before as_of (market calendar from the file)
  change     = dividend-adjusted close on the counter's last trading day in the
               window / adjusted close on or before the base date, minus 1
  value      = sum of close x volume over the window (base date excluded)
Prices in the history file are in cents, so every price is divided by 100.
"""
import csv, json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from sectors import SECTOR
from etf_categories import etf_category, NOT_ETF

src, outdir = sys.argv[1], sys.argv[2]
PERIODS = {"1w": 5, "1m": 21, "3m": 63, "6m": 126, "1y": 252, "2y": 504}

latest = json.load(open(f"{src}/data/latest.json"))
info = {r["code"]: r for r in latest["rows"]}
series = {}
for r in csv.DictReader(open(f"{src}/data/history.csv")):
    if r["code"] in info:
        series.setdefault(r["code"], []).append(r)
for s in series.values():
    s.sort(key=lambda r: r["date"])
cal = sorted({r["date"] for s in series.values() for r in s})
as_of = latest["meta"]["as_of"]
cal = [d for d in cal if d <= as_of]

def f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None

for key, n in PERIODS.items():
    base_date = cal[-1 - n]
    rows = []
    for code, s in series.items():
        before = [r for r in s if r["date"] <= base_date]
        win = [r for r in s if base_date < r["date"] <= as_of]
        if not before or not win:
            continue
        value = sum(f(r["close"]) * int(float(r["volume"] or 0)) for r in win) / 100
        if value <= 0:
            continue
        i = info[code]
        kind = "Share" if code in NOT_ETF else i["type"]
        base, last = before[-1], win[-1]
        highs = [f(r["high"]) for r in win if f(r["high"])]
        lows = [f(r["low"]) for r in win if f(r["low"])]
        rows.append({
            "code": code, "name": i["name"], "type": kind,
            "sector": "ETFs" if kind == "ETF" else SECTOR.get(code, "Other"),
            "etf_cat": etf_category(code, i["name"]) if kind == "ETF" else None,
            "base_date": base_date,
            "base_close_zar": round(f(base["close"]) / 100, 2),
            "close_zar": round(f(last["close"]) / 100, 2),
            "high_zar": round(max(highs) / 100, 2) if highs else None,
            "low_zar": round(min(lows) / 100, 2) if lows else None,
            "chg_pct": round((f(last["adj_close"]) / f(base["adj_close"]) - 1) * 100, 2),
            "value_traded_zar": round(value),
            "days_traded": sum(1 for r in win if int(float(r["volume"] or 0)) > 0),
            "last_date": last["date"],
        })
    rows.sort(key=lambda x: -x["value_traded_zar"])
    meta = [
        {"label": "build_periods.py", "value": open(__file__).read(), "type": "code", "lang": "python"},
        {"label": "sectors.py", "value": open(os.path.join(here, "sectors.py")).read(), "type": "code", "lang": "python"},
        {"label": "Input", "value": f"jce_prices data/history.csv, {n} trading days from the close on {base_date} to {as_of}"},
    ]
    json.dump({"rows": rows, "meta": meta}, open(f"{outdir}/jse_{key}.json", "w"), ensure_ascii=False)
    up = sum(r["chg_pct"] > 0 for r in rows); dn = sum(r["chg_pct"] < 0 for r in rows)
    print(key, "base", base_date, len(rows), "rows; up", up, "down", dn,
          "value R%.1fbn" % (sum(r["value_traded_zar"] for r in rows) / 1e9),
          "chg p5/p95", sorted(r["chg_pct"] for r in rows)[len(rows)//20], sorted(r["chg_pct"] for r in rows)[-len(rows)//20])
