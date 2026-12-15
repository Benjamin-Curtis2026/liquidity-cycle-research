## Background

Bitcoin is often described as "digital gold," a store of value that should hold up when inflation, currency debasement, or financial stress hurt other assets. In practice it has often traded like a high-beta technology stock, falling with the Nasdaq when real yields rise and liquidity tightens. Which description fits changes how it belongs in a portfolio: a hedge or a growth asset.

## Method

- **Factors.** Weekly (Friday) log returns on the Nasdaq-100 (QQQ) and gold (GLD), the log change in the Fed's broad trade-weighted dollar index, and the change in the 10-year TIPS real yield.
- **Correlations.** Rolling 26-week correlations of Bitcoin's weekly return with the Nasdaq-100 and with gold.
- **Regression.** A multiple regression of Bitcoin's weekly return on all four factors, with every variable standardized so the coefficients are comparable: a beta of 0.5 means a one-standard-deviation move in the factor goes with a half-standard-deviation move in Bitcoin. Estimated over the full sample, each half, and a rolling 52-week window.

## How the label is set

**Trades like tech** if Bitcoin's 52-week correlation with the Nasdaq-100 exceeds its correlation with gold by more than 0.10; **Trades like gold** in the reverse case; **Neither clearly** otherwise.

## Data

Yahoo Finance for BTC-USD, QQQ, and GLD; FRED for DTWEXBGS (broad dollar) and DFII10 (10-year TIPS yield).

## Limitations

- **Low explanatory power.** Weekly Bitcoin returns are mostly idiosyncratic; the factors typically explain a minority of the variance.
- **Ordinary standard errors.** Weekly returns show volatility clustering, so the reported t-statistics are somewhat overstated.
- **Correlation regimes shift.** Rolling estimates on 26 or 52 weeks are noisy and react to single episodes.

## References

- Liu, Y., and Tsyvinski, A. (2021). Risks and returns of cryptocurrency. *Review of Financial Studies*, 34(6), 2689–2727.
- Baur, D. G., and Hoang, L. T. (2021). A crypto safe haven against Bitcoin. *Finance Research Letters*, 38, 101431.
