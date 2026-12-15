"""Nightly JSE price collector for EODHD.

Keeps data/history.csv (every share and ETF, daily open, high, low, close and
volume) and writes data/latest.json (one row per instrument with returns) and
data/closes_1y.csv (last year of closes in rand, for charts).

Also writes data/fx_daily.csv: about two years of daily closing exchange rates
for USD, EUR, GBP, ZAR, JPY and CNH, each as units per 1 US dollar, so any
cross rate is one division. A currency failure never stops the share prices.

And writes data/commodities.csv (date, code, close) for about two years:
  GOLD, PLATINUM  spot, USD per troy ounce, daily      (EODHD XAUUSD/XPTUSD.FOREX)
  CPER            United States Copper Index Fund, USD per unit, daily (EODHD)
  BRENT, WTI      crude oil spot, USD per barrel, daily (FRED, usually ~1 week behind)
  COPPER          copper, USD per tonne, monthly average (FRED PCOPPUSDM, IMF)
A series that fails keeps its rows from the previous file.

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
BACKFILL_DAYS = int(os.environ.get("BACKFILL_DAYS", "800"))
FORCE_BACKFILL = os.environ.get("FORCE_BACKFILL", "false").lower() == "true"
KEEP_TYPES = {"Common Stock", "ETF"}
STALE_DAYS = 10

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
HISTORY = os.path.join(DATA, "history.csv")
LATEST = os.path.join(DATA, "latest.json")
CLOSES = os.path.join(DATA, "closes_1y.csv")
FX = os.path.join(DATA, "fx_daily.csv")
FX_DAYS = int(os.environ.get("FX_DAYS", "800"))
# Currency -> (EODHD pair, True if the pair is quoted as USD per unit of it).
FX_PAIRS = {
    "EUR": ("EURUSD", True),
    "GBP": ("GBPUSD", True),
    "ZAR": ("USDZAR", False),
    "JPY": ("USDJPY", False),
    "CNH": ("USDCNH", False),
}
FX_REQUIRED = {"EUR", "GBP", "ZAR"}
COMMODITIES = os.path.join(DATA, "commodities.csv")
# Code -> EODHD ticker (daily end-of-day closes).
CMD_EODHD = {"GOLD": "XAUUSD.FOREX", "PLATINUM": "XPTUSD.FOREX", "CPER": "CPER.US"}
# Code -> FRED series id (public CSV download, no key needed).
CMD_FRED = {"BRENT": "DCOILBRENTEU", "WTI": "DCOILWTICO", "COPPER": "PCOPPUSDM"}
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


def fetch_fx(today):
    """Write data/fx_daily.csv: date plus units of each currency per 1 USD.

    Only weekdays on which every fetched currency has a close are kept. A
    currency whose download fails is left out with a warning, unless it is
    one of FX_REQUIRED, in which case the old file is kept unchanged.
    """
    start = (today - dt.timedelta(days=FX_DAYS)).isoformat()
    per_usd = {}
    for ccy, (pair, usd_per_unit) in FX_PAIRS.items():
        try:
            recs = get(f"eod/{pair}.FOREX", **{"from": start, "order": "a"}) or []
        except Exception as e:  # noqa: BLE001
            print(f"FX {pair} failed: {e}", flush=True)
            continue
        series = {}
        for rec in recs:
            close = num(rec.get("close"))
            d = rec.get("date")
            if not d or close is None or close <= 0:
                continue
            if dt.date.fromisoformat(d).weekday() >= 5:
                continue
            series[d] = 1.0 / close if usd_per_unit else close
        if series:
            per_usd[ccy] = series
        else:
            print(f"FX {pair} returned no rows", flush=True)

    missing = FX_REQUIRED - set(per_usd)
    if missing:
        print(f"FX not written, missing {sorted(missing)}", flush=True)
        return
    ccys = [c for c in FX_PAIRS if c in per_usd]
    dates = sorted(set.intersection(*(set(s) for s in per_usd.values())))
    with open(FX, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "USD"] + ccys)
        for d in dates:
            w.writerow([d, 1] + [f"{per_usd[c][d]:.6g}" for c in ccys])
    print(f"FX: {len(dates)} days to {dates[-1] if dates else '-'} for USD, {', '.join(ccys)}", flush=True)


def fred_series(series_id, start):
    """{date: value} from FRED's public CSV download. Missing days ('.') are skipped."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={start}"
    req = urllib.request.Request(url, headers={"User-Agent": "jce_prices GitHub job"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8")
            break
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))
    out = {}
    for row in list(csv.reader(text.splitlines()))[1:]:
        if len(row) >= 2 and num(row[1]) is not None and row[0] >= start:
            out[row[0]] = num(row[1])
    return out


def fetch_commodities(today):
    """Write data/commodities.csv: date, code, close (USD)."""
    start = (today - dt.timedelta(days=FX_DAYS)).isoformat()
    got = {}
    for code, ticker in CMD_EODHD.items():
        try:
            series = {}
            for rec in get(f"eod/{ticker}", **{"from": start, "order": "a"}) or []:
                close, d = num(rec.get("close")), rec.get("date")
                if d and close and close > 0 and dt.date.fromisoformat(d).weekday() < 5:
                    series[d] = close
            if series:
                got[code] = series
            else:
                print(f"Commodity {code} ({ticker}) returned no rows", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"Commodity {code} ({ticker}) failed: {e}", flush=True)
    for code, sid in CMD_FRED.items():
        try:
            series = fred_series(sid, start)
            if series:
                got[code] = series
            else:
                print(f"Commodity {code} (FRED {sid}) returned no rows", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"Commodity {code} (FRED {sid}) failed: {e}", flush=True)

    # Keep the previous rows of any series that failed this time.
    fresh = set(got)
    if os.path.exists(COMMODITIES):
        with open(COMMODITIES, newline="") as f:
            for r in csv.DictReader(f):
                if r["code"] not in fresh and num(r["close"]):
                    got.setdefault(r["code"], {})[r["date"]] = num(r["close"])
    if not got:
        print("Commodities not written: nothing downloaded", flush=True)
        return
    rows = sorted((d, c, v) for c, s in got.items() for d, v in s.items())
    with open(COMMODITIES, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "code", "close"])
        for d, c, v in rows:
            w.writerow([d, c, f"{v:.6g}"])
    print("Commodities: " + ", ".join(f"{c} to {max(s)}" for c, s in sorted(got.items())), flush=True)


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
    # as_of is the latest COMPLETE trading day. EODHD fills in a day's JSE closes
    # over the evening, so a run before it has finished sees only a handful of
    # counters for today. A day counts as complete once it has at least half as
    # many counters as a normal recent day; rows for a later, partial day stay in
    # history.csv (the next run's download replaces them) but are left out of
    # latest.json and closes_1y.csv.
    per_day = {}
    for d, _ in rows:
        per_day[d] = per_day.get(d, 0) + 1
    all_dates = sorted(per_day)
    recent = sorted(per_day[d] for d in all_dates[-11:-1]) or [0]
    typical = recent[len(recent) // 2]
    complete = [d for d in all_dates if per_day[d] >= typical * 0.5]
    as_of = complete[-1] if complete else (all_dates[-1] if all_dates else None)
    if all_dates and as_of != all_dates[-1]:
        print(f"Latest day {all_dates[-1]} has only {per_day[all_dates[-1]]} counters "
              f"(typical {typical}); reporting as of {as_of}", flush=True)
    for code in by_code:
        by_code[code] = [r for r in by_code[code] if r["date"] <= as_of]
    by_code = {c: s for c, s in by_code.items() if s}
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

    try:
        fetch_fx(today)
    except Exception as e:  # noqa: BLE001
        print(f"FX step failed: {e}", flush=True)

    try:
        fetch_commodities(today)
    except Exception as e:  # noqa: BLE001
        print(f"Commodities step failed: {e}", flush=True)


if __name__ == "__main__":
    main()
