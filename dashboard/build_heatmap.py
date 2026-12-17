"""Build the JSE daily heatmap data from jce_prices data/latest.json.

Keeps instruments whose last trade is on the as_of date with value traded > 0.
Prices are in rand (fetch_jse.py divides every JSE price by 100). The colour
measure is chg_1d, the change from the previous close (dividend-adjusted).
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sectors import SECTOR
from etf_categories import etf_category, NOT_ETF

src = sys.argv[1]  # path to the cloned jce_prices repo
latest = json.load(open(f"{src}/data/latest.json"))
as_of = latest["meta"]["as_of"]

rows = []
for r in latest["rows"]:
    if r["date"] != as_of or not r.get("value_traded") or r.get("chg_1d") is None:
        continue
    kind = "Share" if r["code"] in NOT_ETF else r["type"]
    rows.append({
        "code": r["code"],
        "date": as_of,
        "name": r["name"],
        "type": kind,
        "sector": "ETFs" if kind == "ETF" else SECTOR.get(r["code"], "Other"),
        "etf_cat": etf_category(r["code"], r["name"]) if kind == "ETF" else None,
        "open_zar": r["open"],
        "high_zar": r["high"],
        "low_zar": r["low"],
        "close_zar": r["close"],
        "chg_oc_pct": r["chg_oc"],
        "chg_1d_pct": r["chg_1d"],
        "value_traded_zar": r["value_traded"],
    })
rows.sort(key=lambda x: -x["value_traded_zar"])

out = {
    "rows": rows,
    "meta": [
        {"label": "build_heatmap.py", "value": open(__file__).read(), "type": "code", "lang": "python"},
        {"label": "sectors.py", "value": open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sectors.py")).read(), "type": "code", "lang": "python"},
        {"label": "etf_categories.py", "value": open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "etf_categories.py")).read(), "type": "code", "lang": "python"},
        {"label": "Input", "value": f"jce_prices data/latest.json, prices as of {as_of}, generated {latest['meta']['generated_at']}"},
    ],
}
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)
print(as_of, len(rows), "rows; up", sum(x["chg_1d_pct"] > 0 for x in rows),
      "down", sum(x["chg_1d_pct"] < 0 for x in rows),
      "total R%.0f" % sum(x["value_traded_zar"] for x in rows))
