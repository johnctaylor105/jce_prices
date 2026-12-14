# JSE heatmap and candlestick dashboard

Backup of the code behind the "JSE heatmap" dashboard on claude.ai
(https://claude.ai/artifact/UXBYDujrffbKD83YKzCFsD), saved 14 December 2026.

The dashboard shows:

- a heatmap of JSE shares or ETFs, grouped by sector or ETF type, sized by rand value traded and coloured by price change, for a day, 1 week, 1 month, 3 months, 6 months, 1 year or 2 years
- a daily candlestick chart for any counter, with 50 and 200-day averages, 20-day average volume and optional Bollinger bands
- an I-MR (individuals and moving range) control chart of each counter's daily returns

## What is in this folder

| Path | What it is |
|---|---|
| `page.html` | The dashboard page (HTML, CSS and JavaScript). |
| `scripts/build_heatmap.py` | Builds `jse_day.json`: one row per counter that traded on the latest day. |
| `scripts/build_periods.py` | Builds `jse_1w.json` to `jse_2y.json`: change and value traded over each trailing period. |
| `scripts/build_ohlc_groups.py` | Builds `ohlc_<group>.json`: daily open, high, low, close and volume for every counter, one file per sector or ETF group. |
| `scripts/sectors_icb.py` | ICB industry for each code, transcribed from Listcorp's JSE sector pages. |
| `scripts/sectors.py` | Final sector for each code: ICB, with property split out of Financials and hand placements for counters Listcorp does not list. |
| `scripts/etf_categories.py` | ETF category for each code, from the JSE ETF list (ETF_List_v.101_0.xlsx). |
| `build_all.sh` | Runs all three build scripts. |
| `build_site.py` | Wraps `page.html` into a standalone web page (`index.html`) for GitHub Pages. |

## Rebuilding the data

From the repository root, after the nightly job has updated `data/`:

```
bash dashboard/build_all.sh
```

This writes 18 JSON files to `dashboard/out/`. Only the Python 3 standard library is needed. Prices in `data/history.csv` are in cents; the scripts divide every price by 100 to give rand.

To show new data on the dashboard, each file is uploaded to the dashboard and its dataset pointed at the new file. That step runs on claude.ai, not in this repo.

## Dataset names the page expects

| Dataset | File |
|---|---|
| `jse_day` | `jse_day.json` |
| `jse_1w`, `jse_1m`, `jse_3m`, `jse_6m`, `jse_1y`, `jse_2y` | `jse_1w.json` and so on |
| `ohlc_bm`, `ohlc_cg`, `ohlc_cs`, `ohlc_fin`, `ohlc_hc`, `ohlc_ind`, `ohlc_og`, `ohlc_prop`, `ohlc_tech`, `ohlc_tel`, `ohlc_etf` | `ohlc_<group>.json` |

## Two ways to view it

`page.html` is the one source for both versions. Change it here and in the claude.ai dashboard together.

1. **On claude.ai:** the dashboard at https://claude.ai/artifact/UXBYDujrffbKD83YKzCFsD. There `page.html` runs inside a Claude "Data" dashboard, which supplies the `dash` and `d3` objects and the styling variables.
2. **As a public web page on GitHub Pages:** `build_site.py` wraps `page.html` with a small stand-in for those `dash` functions and styles, loads d3 from jsDelivr, and writes `index.html`. The `JSE prices` workflow runs `build_all.sh` and `build_site.py` after each nightly fetch and publishes the result to GitHub Pages, so the web version updates itself. The built site is not committed to the repository.

To build the web version yourself:

```
bash dashboard/build_all.sh _site/data
python3 dashboard/build_site.py _site
cd _site && python3 -m http.server 8000   # then open http://localhost:8000
```

Opening `page.html` on its own in a browser shows nothing; use the built `index.html`.
