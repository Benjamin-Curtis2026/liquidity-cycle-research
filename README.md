# Liquidity Cycle Research

Weekly research on Federal Reserve liquidity, interest rates, and the crypto and AI-infrastructure trades, by Benjamin Curtis.

**Live site: [benjamin-curtis2026.github.io/liquidity-cycle-research](https://benjamin-curtis2026.github.io/liquidity-cycle-research/)**

Every Monday, GitHub Actions downloads fresh data, reruns all fifteen studies, and republishes an interactive site. Each study answers a stated question with a verdict (Supported, Mixed, or Not supported) computed from the data by a published rule, so results update as new data arrives.

## Forecasts

[Sector calls](https://benjamin-curtis2026.github.io/liquidity-cycle-research/forecasts.html): each month, two methods rank the S&P 500 sectors for the next 13 weeks.

- **Model:** relative momentum plus each sector's sensitivity to current moves in rates, credit, oil, and Fed liquidity.
- **History:** the ten months since 1955 most like today, and how each sector did afterward.

The first scheduled or manual build of each month locks the calls in [`history/forecasts.csv`](history), and later builds grade them against the S&P 500. The commit history shows when each call was made. [Methodology](research/15-sector-calls.md)

[Housing outlook](https://benjamin-curtis2026.github.io/liquidity-cycle-research/housing.html): each quarter, a forecast of yearly home-price growth in San Antonio, Austin, and Dallas, and a likely range for the 30-year mortgage rate. Forecasts lock in the same ledger and are graded when the official figures come out. [Methodology](research/17-housing-outlook.md)

## Research

| Study | Question | Methods |
|:---|:---|:---|
| [Net liquidity and risk assets](research/01-net-liquidity-and-risk-assets.md) | Does Fed net liquidity (total assets − TGA − ON RRP) lead Bitcoin and the Nasdaq-100? | Lead-lag correlation on non-overlapping blocks, Bonferroni correction |
| [Global central-bank liquidity](research/11-global-liquidity.md) | Do the Fed, ECB, and Bank of Japan balance sheets in dollars lead Bitcoin better than U.S. liquidity alone? | Currency decomposition, monthly lead-lag tests |
| [Liquidity regime and trend](research/03-liquidity-regime-and-trend.md) | Does holding risk assets only when liquidity or the trend is supportive improve risk-adjusted returns? | Rules-based backtest with costs and T-bill cash yield, sub-period Sharpe, Welch's t-test |
| [Fed policy monitor and FOMC event study](research/05-fed-policy-monitor.md) | Where does policy stand, and how do assets move on decision days? | Policy dashboard, decision-day event study by hike, cut, or hold |
| [Rate expectations, policy rules, and recession risk](research/06-rate-expectations-and-macro.md) | What rate path are markets pricing, and how high is recession risk? | Probability distributions from Kalshi and Polymarket contracts, Taylor rules, yield-curve probit, Sahm rule |
| [Moving-average retracements](research/02-weekly-moving-average-retracements.md) | Do pullbacks to the 50, 100, and 200-week averages beat a random week? | Event study, random-entry permutation test, level maps with confluence scoring |
| [Buying fear](research/08-buying-fear.md) | Does buying in fear or extreme fear pay for Bitcoin and U.S. stocks? | Regime-conditional returns, entry-event study, sentiment-based dollar-cost averaging, four-factor equity sentiment composite |
| [Seasonality](research/14-seasonality.md) | Do "Sell in May" and Bitcoin's strong Octobers survive significance testing? | Month-of-year t-tests with Bonferroni correction, paired Halloween test, permutation test |
| [Sector momentum](research/16-sector-momentum.md) | Does buying the past year's leading sectors still work? | Seven signals tested on 1927–2005, one holdout check on 2006 onward, Newey-West errors, random-pick benchmark |
| [The AI infrastructure trade](research/04-ai-infrastructure-trade.md) | Which layers of the AI build-out are leading? | Equal-weight baskets, relative strength, beta, ETF cross-check |
| [Hyperscaler capital spending](research/10-ai-capex.md) | How fast is AI capital spending growing, and does it line up with the AI baskets? | SEC XBRL filings, quarterly values derived from year-to-date facts, capex intensity |
| [Bitcoin in a 60/40 portfolio](research/09-btc-portfolio.md) | Does a small Bitcoin allocation improve a 60/40 portfolio's risk-adjusted return? | Weekly simulation with drifting weights and rebalancing, risk contribution, sub-period stability |
| [Cross-asset risk and financial conditions](research/07-cross-asset-risk.md) | How tight are financial conditions, and how stable are cross-asset correlations? | Percentile and z-score monitors, realized volatility, drawdowns, correlation matrix |
| [Bitcoin's halving cycle](research/12-halving-cycles.md) | Has Bitcoin followed a repeatable path after each halving? | Paths indexed to each halving, cycle statistics, path correlation |
| [Digital gold or tech stock?](research/13-btc-factors.md) | Does Bitcoin trade more like the Nasdaq-100 or like gold? | Standardized multiple regression on four factors, rolling betas and correlations |

## Tools

- **Asset explorer:** weekly candles (TradingView Lightweight Charts) with the 50, 100, and 200-week averages, the nearest support levels, and every past retest, for 19 assets.
- **Fed path explorer:** the market-implied probability distribution for the policy rate at each upcoming FOMC meeting.
- **Dollar-cost averaging calculator:** buying every week compared with buying only when sentiment is below a chosen threshold.
- **Portfolio builder:** any Bitcoin weight, stock and bond split, rebalancing frequency, and start year.

## How it works

```
FRED, Yahoo Finance, Kalshi, Polymarket, Alternative.me, SEC EDGAR, French Data Library
        →  src/ (analysis)  →  src/studies/ (one builder per study)  →  run_all.py
        →  site/ (HTML pages, JSON chart specs, CSV downloads)  →  GitHub Pages
```

1. `src/data.py` downloads FRED series through the official API and adjusted daily prices, caching each so a failed download falls back to the last good copy.
2. Analysis modules compute liquidity (`liquidity.py`, `globalliq.py`), trend structure and retests (`technicals.py`), backtests and portfolios (`backtest.py`, `portfolio.py`), rate expectations and macro models (`expectations.py`, `fed.py`), sentiment (`sentiment.py`), sector momentum (`momentum.py`), cycles, factors, seasonality, and capital spending.
3. Each builder in `src/studies/` turns results into a verdict, headline statistics, chart specifications, and tables. If one study's data source fails, that study shows as unavailable and the rest of the site still publishes.
4. `src/web/` renders the pages. Charts are JSON specs drawn in the browser by Apache ECharts (`web/site.js`), with hover values, time ranges, rebasing, and CSV export.
5. `.github/workflows/weekly-update.yml` runs the tests and the build every Monday and on every push, saves a weekly snapshot to `history/weekly.csv` (which powers "What changed this week" and keeps the schedule active), and publishes to GitHub Pages.

## Repository layout

```
liquidity-cycle-research/
├── research/               Methodology for each study, and the About page
├── src/
│   ├── config.py           Universe, data series, and every study parameter
│   ├── data.py             FRED and Yahoo Finance download with cache fallback
│   ├── studies/            One builder per study: verdict, statistics, charts, tables
│   ├── web/                Chart specifications, page model, HTML rendering
│   ├── explorer.py         Data files for the browser tools
│   ├── sectors.py          Sector model, historical matching, and backtests
│   ├── forecasts.py        Call ledger: locks calls and grades them when due
│   ├── housing.py          Home-price and mortgage-rate forecasts, ranges, and tests
│   ├── snapshot.py         Weekly history and "What changed this week"
│   └── ...                 Analysis modules (liquidity, technicals, portfolio, capex, ...)
├── web/                    Stylesheet, chart and tool scripts, vendored chart libraries
├── history/                Weekly readings and the forecast ledger, saved by the scheduled build
├── reference/              FOMC decision dates
├── tests/                  Unit tests and an end-to-end build on synthetic data
└── run_all.py              Builds the site
```

## Run locally

Requires Python 3.10 or later.

```bash
pip install -r requirements.txt
pytest -q                          # offline tests on synthetic data
export FRED_API_KEY=your_key_here  # free key from fred.stlouisfed.org
python run_all.py                  # downloads data and writes the site to ./site
python -m http.server -d site      # then open http://localhost:8000
```

The tools load JSON files, so open the site through a local server rather than directly from disk.

## Configuration

Tickers, baskets, and every parameter (moving-average windows, retracement band, liquidity window, costs, Bitcoin weights, rebalancing frequencies, halving dates, companies for the capex study) live in [`src/config.py`](src/config.py).

## Data

- Federal Reserve Bank of St. Louis, FRED: 46 series covering the Fed balance sheet, ECB and Bank of Japan assets, exchange rates, policy rates, Treasury yields, inflation, labor, GDP, credit spreads, volatility, financial conditions, the dollar, oil, metro home prices (FHFA), and mortgage rates (Freddie Mac).
- Yahoo Finance via `yfinance`: split- and dividend-adjusted daily prices.
- Kalshi and Polymarket public market-data APIs: Fed rate and decision contracts.
- Alternative.me: Crypto Fear & Greed Index.
- Kenneth R. French Data Library: monthly industry and market returns since 1926.
- SEC EDGAR XBRL company facts: capital spending and operating cash flow.
- Board of Governors of the Federal Reserve System: FOMC meeting calendars.

## Disclaimer

For research and education only. Nothing here is investment advice or a recommendation to buy or sell any security. Data may contain errors or later revisions.

## License

Code is released under the [MIT License](LICENSE). Vendored chart libraries in `web/vendor/` are Apache 2.0 licensed; their license files are included.
