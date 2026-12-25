## Background

Many Bitcoin investors believe in a four-year cycle: about three years up, about one year down, then again. Some trace it to the halving, when the reward for creating new Bitcoin is cut in half. Others point to global liquidity or simple crowd behavior. Critics say there have been too few cycles to tell a pattern from a coincidence, and that a schedule everyone knows about should stop working.

## Method

- **Starting point.** March 30, 2013, the first day all bitcoin together closed above $1 billion. Any cutoff from $200 million to $13 billion gives the same tops. The full history since 2010 is tested as well.
- **Tops.** A top is a record high that stood for at least a year. Any cutoff from about eight months to a year picks out the same tops.
- **Lows.** The low is the lowest daily close between a top and the next record high. Until Bitcoin sets a new record, the latest low is marked "so far."
- **Timing only.** The rule never looks at how big a move was. Gains have shrunk every cycle, and they should as Bitcoin gets bigger, so size isn't used as evidence either way.
- **Test against luck.** Bitcoin's own daily moves are shuffled in 90-day chunks into 20,000 random price histories, and the same rule finds the tops in each. In the main version, the shuffled histories follow Bitcoin's long-run path of slowing growth and calmer swings.

## How the verdict is set

**Supported** if the gaps between tops are more even than 95% of random histories both since 2013 and over the full history since 2010. **Mixed** if that's true since 2013 but not over the full history. **Not supported** otherwise.

## Data

Daily closing prices in U.S. dollars, because the earliest data only has closes. Prices during the day go a little further: on December 5, 2026, Bitcoin traded below $41,000 but closed near $43,000. Bitcoin was created in January 2009, but the first exchange prices in this data are from July 18, 2010, so the full history starts there. Prices before September 17, 2014 are from Coin Metrics (community data, CC BY-NC 4.0), and prices after that are from Yahoo Finance. Different sources can put a top or low a few days apart. The November 2022 low, for example, falls on November 9 in one and November 21 in the other.

Halving dates: November 28, 2012; July 9, 2016; May 11, 2020; April 20, 2024.

## Limitations

- **Very few cycles.** There are only four tops since 2013, so three gaps. One unusual cycle could change the answer.
- **The start date is a choice.** I chose it after seeing that the 2011 cycle was much shorter than the others. The reason is market size, but another researcher could fairly keep 2011 in, which is why both results are shown.
- **Early prices are rough.** Until late 2012, one exchange, Mt. Gox, handled about 80% to 90% of all trading (Saggese and others, 2021).
- **A changing market.** Spot Bitcoin ETFs and large institutions now own a lot of Bitcoin, so the next cycle may not look like the last.
- **Tops are confirmed late.** By definition, a top isn't known until a year after it happens.

## Correction

Before December 25, 2026, this study measured each cycle from halving to halving and counted the March 2024 high as the top of the 2020 cycle. That high was the start of the next cycle's climb. The mistake produced a "Not supported" result, and this version replaces it.

## References

- Coin Metrics. [Community network data](https://github.com/coinmetrics/data).
- Nakamoto, S. (2008). Bitcoin: A peer-to-peer electronic cash system.
- Pagan, A. R., and Sossounov, K. A. (2003). A simple framework for analysing bull and bear markets. *Journal of Applied Econometrics*, 18(1), 23–46.
- Saggese, P., Belmonte, A., Dimitri, N., Facchini, A., and Böhme, R. (2021). [Who are the arbitrageurs? Empirical evidence from Bitcoin traders in the Mt. Gox exchange platform](https://arxiv.org/abs/2109.10958). arXiv:2109.10958.
