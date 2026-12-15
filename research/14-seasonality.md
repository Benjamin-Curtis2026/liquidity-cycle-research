## Background

Calendar patterns are among the oldest market anomalies. "Sell in May and go away" holds that stocks earn most of their return from November through April; Bouman and Jacobsen (2002) found this "Halloween effect" in 36 of 37 countries. Crypto traders speak of "Uptober," Bitcoin's run of strong Octobers. The challenge is that with twelve months to choose from, some month will always look unusual by chance, so any test has to correct for multiple comparisons.

## Method

- **Monthly returns.** Month-end closes; the current, incomplete month is excluded. The S&P 500 uses SPY from 1993 (total return, dividends reinvested); Bitcoin uses BTC-USD from late 2014.
- **Month by month.** For each calendar month: average, median, share of positive years, and Welch's t-test against all other months. With twelve tests per asset, the Bonferroni threshold is p < 0.0042.
- **Sell in May.** Each year's November-to-April return is paired with the following May-to-October return and compared with a paired t-test.
- **Uptober.** Bitcoin's average October return is compared with 5,000 random draws of the same number of months from its full history.

## How the verdict is set

**Mixed** if any month is significant after the correction, or if the S&P 500's Sell in May gap has p < 0.05. **Not supported** otherwise.

## Limitations

- **Few years.** Each Bitcoin month has about a dozen observations; a single extreme year dominates the average.
- **Published anomalies fade.** McLean and Pontiff (2016) find that anomaly returns are about 58% lower after the research is published.
- **No costs or taxes.** Switching between stocks and cash twice a year adds costs that a small seasonal edge may not cover.

## References

- Bouman, S., and Jacobsen, B. (2002). The Halloween indicator, "Sell in May and go away": Another puzzle. *American Economic Review*, 92(5), 1618–1635.
- McLean, R. D., and Pontiff, J. (2016). Does academic research destroy stock return predictability? *Journal of Finance*, 71(1), 5–32.
