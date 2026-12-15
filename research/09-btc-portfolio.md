## Background

Financial advisers increasingly field the question of whether a client's portfolio should hold any Bitcoin. The case for a small allocation rests on diversification: an asset with high expected return and low correlation to stocks and bonds can raise a portfolio's return per unit of risk even if it is very volatile on its own (Markowitz, 1952). The case against is that Bitcoin's volatility is extreme, its drawdowns have exceeded 75%, and its correlation with equities has risen since 2020, which weakens the diversification argument.

## Method

- **Portfolio.** A 60/40 mix of the S&P 500 (SPY) and the U.S. aggregate bond market (AGG), with Bitcoin weights of 0%, 1%, 2.5%, 5%, and 10% taken proportionally from the stock and bond sleeves.
- **Simulation.** Weekly Friday-to-Friday returns. Holdings drift with prices and are reset to target weights monthly (every 4 weeks), quarterly (13), annually (52), or never.
- **Measures.** Compound annual growth rate, annualized volatility, Sharpe ratio in excess of the 3-month T-bill rate, maximum drawdown, Calmar ratio (return divided by maximum drawdown), and worst calendar year.
- **Risk contribution.** Each sleeve's share of portfolio variance at the target weights: w<sub>i</sub>(Σw)<sub>i</sub> / w′Σw, using the full-sample covariance of weekly returns.
- **Stability.** Sharpe ratios for 5% Bitcoin and 0% Bitcoin in each half of the sample, plus a rolling three-year Sharpe ratio.

## How the verdict is set

**Supported** if a 5% allocation, rebalanced quarterly, raises the Sharpe ratio over the full sample and in both halves. **Mixed** if it raises the full-sample Sharpe ratio but not in both halves. **Not supported** otherwise.

## Data

Adjusted daily prices from Yahoo Finance for SPY, AGG, and BTC-USD, sampled at the Friday close. The sample begins when Bitcoin's Yahoo Finance history begins, in September 2014.

## Limitations

- **One extraordinary asset.** Bitcoin rose more than a hundredfold over the sample. Any allocation to an asset with that history looks good in hindsight; the result says little about the next decade.
- **Short history.** About a decade of weekly data covers only two or three Bitcoin cycles.
- **No costs or taxes.** Rebalancing a volatile sleeve generates trading costs and realized gains that would lower after-tax results.
- **Risk is understated by volatility.** Weekly volatility misses the tail risk of custody, regulatory, and exchange failures.

## References

- Markowitz, H. (1952). Portfolio selection. *Journal of Finance*, 7(1), 77–91.
- Sharpe, W. F. (1966). Mutual fund performance. *Journal of Business*, 39(1), 119–138.
