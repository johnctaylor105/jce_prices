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

## Important

`page.html` is not a standalone web page. It runs inside a Claude "Data" dashboard, which supplies the `dash` and `d3` objects and the styling variables it uses. Opened directly in a browser it will show nothing. It is kept here so the dashboard can be rebuilt or restored.
