"""Build the standalone web version of the JSE dashboard.

Usage (from the repository root):  python3 dashboard/build_site.py <site_dir>

dashboard/page.html is the page used on claude.ai. It calls a small `dash` API
(dash.data, dash.draw, dash.calc, dash.colors) and styling variables that
claude.ai supplies. This script wraps the same page with a stand-in for that API
and those variables, so it runs as an ordinary web page. The data files are
expected in <site_dir>/data/<dataset>.json (build_all.sh writes them).
"""
import json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
site = sys.argv[1]
os.makedirs(site, exist_ok=True)
page = open(os.path.join(here, "page.html"), encoding="utf-8").read()

# CSV data files from the nightly job become JSON files the page can load:
# data/fx_daily.csv (units per 1 USD) and data/commodities.csv (date, code, close).
import csv
for name in ("fx_daily", "commodities"):
    src_csv = os.path.join(os.path.dirname(here), "data", name + ".csv")
    if not os.path.exists(src_csv):
        print(f"no data/{name}.csv yet; its card will say the data is not available")
        continue
    os.makedirs(os.path.join(site, "data"), exist_ok=True)
    with open(src_csv, newline="") as f:
        out_rows = [{k: (v if k in ("date", "code") else (float(v) if v else None)) for k, v in r.items()} for r in csv.DictReader(f)]
    json.dump({"rows": out_rows}, open(os.path.join(site, "data", name + ".json"), "w"), separators=(",", ":"))
    print(f"{name}.json: {len(out_rows)} rows")

as_of = ""
day = os.path.join(site, "data", "jse_day.json")
if os.path.exists(day):
    rows = json.load(open(day)).get("rows", [])
    as_of = rows[0].get("date", "") if rows else ""

HEAD = r"""<!DOCTYPE html>
<html lang="en-ZA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>JSE heatmap, charts, currencies and commodities</title>
<script src="https://cdn.jsdelivr.net/npm/d3@7"></script>
<style>
  :root {
    color-scheme: light dark;
    --font-anthropic-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    --color-fg: #1f1e1d; --color-fg-muted: #6b6a66; --color-bg: #f6f5f1; --color-panel: #ffffff;
    --color-border-line: #e3e1da; --color-ok: #2e8b3a; --color-bad: #c0392b; --color-warn: #c98a12;
    --cds-text-secondary: #6b6a66;
    --cds-font-size-caption: 12px; --cds-font-size-body: 14px; --cds-font-size-heading: 18px; --cds-font-size-title: 26px;
    --cds-font-weight-medium: 600;
    --cds-gap-xs: 4px; --cds-gap-sm: 8px; --cds-gap-md: 12px; --cds-gap-lg: 20px; --cds-gap-xl: 32px;
    --cds-pad-xs: 4px; --cds-pad-sm: 6px; --cds-pad-md: 10px; --cds-pad-lg: 16px; --cds-pad-xl: 28px;
    --cds-radius: 8px;
    --cds-chart-muted: #c9c7bf; --cds-chart-grid: #ecebe6; --cds-chart-axis: #d6d4cc; --cds-chart-reference: #9a988f;
    --cds-chart-status-critical: #d6336c;
    --cds-surface-popover: #ffffff; --cds-border: #dedcd4; --cds-shadow-popover: 0 4px 16px rgba(0,0,0,.12);
    --c0: #2f6fd6; --c1: #d9822b; --c2: #7b5cc4; --c3: #1f9e89;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --color-fg: #ecebe6; --color-fg-muted: #a5a39b; --color-bg: #1b1b1a; --color-panel: #252524;
      --color-border-line: #3a3936; --color-ok: #4caf5c; --color-bad: #e05a4a;
      --cds-text-secondary: #a5a39b;
      --cds-chart-muted: #4a4945; --cds-chart-grid: #333230; --cds-chart-axis: #4a4945; --cds-chart-reference: #8a8880;
      --cds-surface-popover: #2e2e2c; --cds-border: #45443f; --cds-shadow-popover: 0 4px 16px rgba(0,0,0,.5);
      --c0: #6ea2f0; --c1: #f0a35a; --c2: #a68be6; --c3: #4cc3ae;
    }
  }
  html, body { margin: 0; background: var(--color-bg); color: var(--color-fg); font-family: var(--font-anthropic-sans); font-size: var(--cds-font-size-body); }
  #dash-root { max-width: 1200px; margin: 0 auto; padding: 24px 20px 40px; }
  .site-title { font-size: var(--cds-font-size-title); font-weight: 400; margin: 0 0 var(--cds-gap-md); }
  .site-foot { margin-top: var(--cds-gap-xl); font-size: var(--cds-font-size-caption); color: var(--cds-text-secondary); }
  .dash-select { font: inherit; font-size: var(--cds-font-size-caption); color: var(--color-fg); background-color: var(--color-panel);
    border: 1px solid var(--color-border-line); border-radius: 6px; padding: 5px 8px; }
  .dash-skeleton { position: relative; }
  .dash-skeleton::after { content: ""; position: absolute; inset: 0; border-radius: 6px; background: var(--cds-chart-grid); }
  b.dash-skeleton::after, span.dash-skeleton::after, p.dash-skeleton::after { inset: 15% 0; }
</style>
</head>
<body>
<div id="dash-root">
<h1 class="site-title">JSE heatmap, charts, currencies and commodities</h1>
<script>
/* Stand-in for the claude.ai dashboard API, so the same page runs as a plain web page. */
(function () {
  const files = {}, calcs = {}, draws = {}, calcCache = {};
  const listeners = [];
  const redrawAll = () => {
    for (const fn of listeners) { try { fn(); } catch (e) { console.error(e); } }
    for (const name of Object.keys(draws)) runDraw(name);
  };
  function load(id) {
    if (files[id]) return files[id];
    const st = files[id] = { status: 'loading', data: [] };
    fetch('data/' + id + '.json', { cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error(r.status + ' ' + r.statusText); return r.json(); })
      .then((j) => { st.status = 'ok'; st.data = Array.isArray(j) ? j : (j.rows || j.data || []); })
      .catch((e) => { st.status = 'error'; st.message = String(e); console.error('data/' + id + '.json', e); })
      .finally(redrawAll);
    return st;
  }
  function data(id) {
    if (calcs[id]) {
      const c = calcs[id];
      const ins = c.inputs.map((i) => data(i));
      if (ins.some((s) => s.status === 'error')) return { status: 'error', data: null };
      if (ins.some((s) => s.status !== 'ok')) return { status: 'loading', data: null };
      const key = ins.map((s) => s.data);
      const hit = calcCache[id];
      if (hit && hit.key.length === key.length && hit.key.every((k, i) => k === key[i])) return hit.result;
      let result;
      try { result = { status: 'ok', data: c.fn(...ins.map((s) => s.data)) }; }
      catch (e) { console.error('calc ' + id, e); result = { status: 'error', data: null }; }
      calcCache[id] = { key, result };
      return result;
    }
    const st = load(id);
    return { status: st.status, data: st.data, message: st.message };
  }
  function runDraw(name) {
    const d = draws[name];
    if (!d) return;
    document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => {
      if (el.closest('[hidden]')) return;
      try { d(el); } catch (e) { console.error('draw ' + name, e); }
    });
  }
  window.dash = {
    data,
    calc: (id, spec) => { calcs[id] = spec; },
    draw: (name, fn) => {
      if (fn) { draws[name] = fn; queueMicrotask(() => runDraw(name)); }
      else runDraw(name);
    },
    onData: (fn) => { listeners.push(fn); fn(); },
    colors: ['var(--c0)', 'var(--c1)', 'var(--c2)', 'var(--c3)'],
    params: () => ({}), setParams: () => {}, setLink: () => {},
  };
  let t;
  window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(redrawAll, 150); });
  // Hidden parts are skipped while hidden, so redraw when something is shown.
  // Only sections that hold drawings count; tooltips toggling themselves are ignored.
  new MutationObserver((muts) => {
    const relevant = muts.some((m) => m.target.nodeType === 1 &&
      (m.target.matches('[data-draw]') || m.target.querySelector('[data-draw]')));
    if (relevant) { clearTimeout(t); t = setTimeout(redrawAll, 30); }
  }).observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ['hidden'] });
})();
</script>
"""

FOOT = """
<p class="site-foot">Prices: EODHD end-of-day, JSE, collected nightly by the jce_prices GitHub job{asof}. Sectors: ICB industries from Listcorp; ETF types from the JSE ETF list. Gold, platinum and the copper fund from EODHD; crude oil and monthly copper from FRED. Not investment advice.</p>
</div>
</body>
</html>
"""

out = HEAD + page + FOOT.format(asof=(", prices as of " + as_of) if as_of else "")
open(os.path.join(site, "index.html"), "w", encoding="utf-8").write(out)
open(os.path.join(site, ".nojekyll"), "w").write("")
print("wrote", os.path.join(site, "index.html"), len(out), "chars; as of", as_of or "unknown")
