## Background

Momentum is the tendency of recent winners to keep winning. Moskowitz and Grinblatt (1999) showed that it holds for whole industries, not just single stocks, and Faber (2010) turned it into a simple rule for rotating among sectors. Moskowitz and Grinblatt's data ended in 1995, three years before sector funds made it easy to trade a whole sector at once. The question here is whether the pattern has held up since.

## Method

- **Data.** Monthly returns for Kenneth French's 12 industry portfolios since 1926, combined into ten of today's sectors (real estate has no long-run equivalent). The market is his value-weighted U.S. stock return.
- **Signal.** Each month-end, sectors are ranked by their total return over the past 12 months.
- **Calls.** The top three are expected to beat the market over the next three months and the bottom three to trail it. A call is right if that happens.
- **Real funds.** The same rule is run on the Select Sector SPDR funds from 2006, ranked on 52-week returns and graded against SPY after 13 weeks.

## Choosing the rule fairly

Seven signals were tested: 12-month momentum, the same skipping the latest month, a blend of five look-backs, 6-month momentum, 1-month momentum, long-term reversal, and low volatility. The choice was made on 1927 to 2005 alone, by how well each signal ranked the sectors. Only then was the winner checked on 2006 onward. The split date is also where the site's sector-fund tests begin.

## A more complicated model that did no better

I also built two fuller methods for the real sector funds and graded them the same way, on calls made monthly from January 2006 to September 2026.

- **Momentum plus the economy.** This ranked sectors on momentum and on how each had reacted to moves in the 10-year yield, credit spreads, oil, and Fed net liquidity. It was right on 744 of 1,494 calls, or 49.8%.
- **Similar months from the past.** This found the ten months since 1955 that looked most like the present and picked the sectors that did best afterward. It was right on 681 of 1,360 calls, or 50.1%.

Neither beat random picks, so both were retired in December 2026, before any live call was made. These are their final results and no longer update. The [code](https://github.com/Benjamin-Curtis2026/liquidity-cycle-research/blob/02e73f7/src/sectors.py) is kept in the project's history.

## How the verdict is set

**Still works** if the average edge since 2006 is positive with p < 0.05. **Faded** if it passed that test before 2006 but not since. **Not supported** if it passed in neither. P-values use Newey-West standard errors, because calls are made monthly but held for three months. The random range holds 95% of scores from giving the same number of calls to random sectors.

## Why it might have faded

This study can't tell which of these is right:

- **It became known.** McLean and Pontiff (2016) find that anomaly returns are about 58% lower after the research is published.
- **It became easy.** Sector funds launched in 1998 let anyone trade a whole sector cheaply.
- **Luck.** Twenty years is a short window. The strategy also had weak stretches before 2006, including the years around 1940.

## Limitations

- No trading costs or taxes, which would make every result worse.
- French's industries are not identical to today's sectors, especially communication services.
- The years since 2006 include sharp reversals in 2009 and 2020, when momentum tends to do badly.
- The industry data is revised from time to time, so past figures can shift slightly.

## References

- Faber, M. (2010). Relative strength strategies for investing. Cambria Investment Management working paper.
- French, K. R. [Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html), Tuck School of Business at Dartmouth.
- McLean, R. D., and Pontiff, J. (2016). Does academic research destroy stock return predictability? *Journal of Finance*, 71(1), 5–32.
- Moskowitz, T. J., and Grinblatt, M. (1999). Do industries explain momentum? *Journal of Finance*, 54(4), 1249–1290.
