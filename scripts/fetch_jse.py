"""Nightly JSE price collector for EODHD.

Keeps data/history.csv (every share and ETF, daily open, high, low, close and
volume) and writes data/latest.json (one row per instrument with returns) and
data/closes_1y.csv (last year of closes in rand, for charts).

Needs the EODHD_API_TOKEN environment variable. Standard library only.
"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://eodhd.com/api"
TOKEN = os.environ.get("EODHD_API_TOKEN", "").strip()
BACKFILL_DAYS = int(os.environ.get("BACKFILL_DAYS", "700"))
FORCE_BACKFILL = os.environ.get("FORCE_BACKFILL", "false").lower() == "true"
KEEP_TYPES = {"Common Stock", "ETF"}
STALE_DAYS = 10

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
HISTORY = os.path.join(DATA, "history.csv")
LATEST = os.path.join(DATA, "latest.json")
CLOSES = os.path.join(DATA, "closes_1y.csv")
FIELDS = ["date", "code", "open", "high", "low", "close", "adj_close", "volume"]

calls = 0


def get(path, **params):
    global calls
    params.update(api_token=TOKEN, fmt="json")
    query = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"{API}/{path}?{query}"
    for attempt in range(3):
        try:
            calls += 1
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 402, 403, 404):
                raise
            time.sleep(2 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"failed after retries: {path}")


def num(v):
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def load_history():
    rows = {}
    if os.path.exists(HISTORY):
        with open(HISTORY, newline="") as f:
            for r in csv.DictReader(f):
                rows[(r["date"], r["code"])] = r
    return rows


def save_history(rows):
    with open(HISTORY, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for key in sorted(rows):
            w.writerow(rows[key])


def add(rows, code, rec):
    close = num(rec.get("close"))
    if close is None or close <= 0:
        return
    adj = num(rec.get("adjusted_close")) or close
    rows[(rec["date"], code)] = {
        "date": rec["date"],
        "code": code,
        "open": num(rec.get("open")),
        "high": num(rec.get("high")),
        "low": num(rec.get("low")),
        "close": close,
        "adj_close": adj,
        "volume": int(num(rec.get("volume")) or 0),
    }


def per_ticker(rows, codes, start):
    failed = []
    for i, code in enumerate(codes, 1):
        try:
            for rec in get(f"eod/{code}.JSE", **{"from": start, "order": "a"}) or []:
                add(rows, code, rec)
        except Exception as e:  # noqa: BLE001
            failed.append(f"{code}: {e}")
        if i % 50 == 0:
            print(f"  {i}/{len(codes)} done", flush=True)
        time.sleep(0.05)
    return failed


def main():
    if not TOKEN:
        sys.exit("EODHD_API_TOKEN is not set")
    os.makedirs(DATA, exist_ok=True)
    today = dt.date.today()

    symbols = get("exchange-symbol-list/JSE")
    universe = {s["Code"]: s for s in symbols if s.get("Type") in KEEP_TYPES}
    codes = sorted(universe)
    print(f"{len(codes)} shares and ETFs listed", flush=True)

    rows = load_history()
    have = {code for _, code in rows}
    failed = []

    # Saturday run re-downloads the year so dividend adjustments stay current.
    if FORCE_BACKFILL or not rows or today.weekday() == 5:
        start = (today - dt.timedelta(days=BACKFILL_DAYS)).isoformat()
        print(f"Backfilling from {start}", flush=True)
        failed = per_ticker(rows, codes, start)
    else:
        new = [c for c in codes if c not in have]
        if new:
            start = (today - dt.timedelta(days=BACKFILL_DAYS)).isoformat()
            print(f"Backfilling {len(new)} new codes", flush=True)
            failed += per_ticker(rows, new, start)
        try:
            bulk = get("eod-bulk-last-day/JSE")
            n = 0
            for rec in bulk or []:
                code = rec.get("code")
                if code in universe:
                    add(rows, code, rec)
                    n += 1
            print(f"Bulk endpoint gave {n} rows", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"Bulk endpoint unavailable ({e}); fetching per ticker", flush=True)
            start = (today - dt.timedelta(days=10)).isoformat()
            failed += per_ticker(rows, [c for c in codes if c not in new], start)

    save_history(rows)

    by_code = {}
    for (date, code), r in rows.items():
        by_code.setdefault(code, []).append(r)
    all_dates = sorted({d for d, _ in rows})
    as_of = all_dates[-1] if all_dates else None
    as_of_d = dt.date.fromisoformat(as_of) if as_of else today

    def back(series, days):
        """Adjusted close on the last trading day at or before as_of minus days."""
        target = (as_of_d - dt.timedelta(days=days)).isoformat()
        prior = [r for r in series if r["date"] <= target]
        return float(prior[-1]["adj_close"]) if prior else None

    def ytd_base(series):
        cut = f"{as_of_d.year - 1}-12-31"
        prior = [r for r in series if r["date"] <= cut]
        return float(prior[-1]["adj_close"]) if prior else None

    def pct(now, then):
        return round((now / then - 1) * 100, 2) if now and then else None

    def rand(v, div):
        """Price in rand, or None when missing. History rows written before
        open, high and low were kept have empty cells for them."""
        v = num(v)
        return round(v / div, 2) if v else None

    out = []
    year_ago = (as_of_d - dt.timedelta(days=366)).isoformat()
    chart = []
    for code, series in by_code.items():
        if code not in universe:
            continue
        series.sort(key=lambda r: r["date"])
        last = series[-1]
        if (as_of_d - dt.date.fromisoformat(last["date"])).days > STALE_DAYS:
            continue
        info = universe[code]
        # EODHD sends every JSE price in cents, but its Currency field says "ZAC"
        # for only some counters, so divide them all to get rand.
        div = 100.0
        close = float(last["close"])
        adj = float(last["adj_close"])
        prev = float(series[-2]["adj_close"]) if len(series) > 1 else None
        vol = int(float(last["volume"]))
        opn = num(last.get("open"))
        out.append({
            "code": code,
            "name": info.get("Name") or code,
            "type": "ETF" if info.get("Type") == "ETF" else "Share",
            "date": last["date"],
            "open": rand(last.get("open"), div),
            "high": rand(last.get("high"), div),
            "low": rand(last.get("low"), div),
            "close": round(close / div, 2),
            "chg_oc": pct(close, opn),
            "chg_1d": pct(adj, prev),
            "chg_1w": pct(adj, back(series, 7)),
            "chg_1m": pct(adj, back(series, 30)),
            "chg_3m": pct(adj, back(series, 91)),
            "chg_ytd": pct(adj, ytd_base(series)),
            "chg_1y": pct(adj, back(series, 365)),
            "volume": vol,
            "value_traded": round(vol * close / div),
        })
        for r in series:
            if r["date"] >= year_ago:
                chart.append((r["date"], code, round(float(r["close"]) / div, 2)))

    out.sort(key=lambda r: r["code"])
    with open(LATEST, "w") as f:
        json.dump({
            "meta": {
                "as_of": as_of,
                "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "instruments": len(out),
                "api_calls": calls,
                "failed": failed[:50],
                "source": "EODHD end-of-day, JSE",
            },
            "rows": out,
        }, f, separators=(",", ":"))

    chart.sort()
    with open(CLOSES, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "code", "close"])
        w.writerows(chart)

    print(f"as_of {as_of}: {len(out)} instruments, {calls} API calls, {len(failed)} failures")
    for line in failed[:20]:
        print("  failed", line)


if __name__ == "__main__":
    main()
