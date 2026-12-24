## How the calls work

Two methods rank the S&P 500 sectors using the Select Sector SPDR funds. The top three are Overweight, the bottom three Underweight, and the rest Neutral. The page shows a fresh reading every week, but only the first scheduled or manual build of each month goes on the record. Monthly calls limit how much the 13-week outcomes overlap; weekly calls would count nearly the same bet over and over.

## The model

The score averages two standardized parts:

- **Momentum:** the sector's return minus the S&P 500's, from 26 weeks ago to 4 weeks ago. Industry momentum is documented by Moskowitz and Grinblatt (1999).
- **Macro fit:** a regression of each sector's 13-week relative return on 13-week changes in the 10-year Treasury yield, the Baa credit spread, oil, and Fed net liquidity, multiplied by the current changes. It assumes recent macro trends continue, which they often do not.

The regression is re-estimated each week on data since 2003 that was available at the time. A sector needs 156 weeks of data before its macro fit counts; until then its score is momentum alone.

## History: matching today to the past

Each month since 1955 is described by nine readings: the 6-month changes in the fed funds rate and the 10-year yield, the yield curve, the credit spread, inflation, the 12-month changes in unemployment and oil, and the stock market's trend and volatility. Each reading is put on a common scale, and the ten closest months are selected. The last 24 months are skipped, and matches must be at least six months apart so one episode cannot fill the list. CPI and unemployment are lagged one month to reflect publication delays.

The forecast for each sector is its average return relative to the market over the three months after those ten matches. Because the sector funds only began in 1998, Kenneth French's 12 industry portfolios stand in for them: business equipment for technology, telephone and television for communication services, the average of durables and retail for consumer discretionary, and so on. Real estate has no equivalent, so it gets no History call.

## Grading and the track record

A call is graded 13 weeks after its data date on total return against SPY. Overweight wins if the sector beat SPY; Underweight wins if it lagged. Neutral calls are not graded. Calls are written to `history/forecasts.csv` and committed to the repository by the build, so the commit history shows when each was made, and a graded row is never changed.

The ledger counts each sector call separately. Calls made in the same month share the same market, and calls in neighboring months overlap, so the record holds less independent evidence than the number of calls suggests.

## Limitations

- Ten matches is a small sample, and the average can be driven by one episode.
- Industry definitions have changed since the 1950s, so the stand-ins are approximate, especially for communication services.
- The backtest uses today's revised economic data rather than the figures first published.
- The rules were written with knowledge of past markets. Only the live record is a true test.

## Sources

Sector fund prices from Yahoo Finance; economic data from FRED; industry returns from the [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html). Moskowitz, T. and Grinblatt, M. (1999), "Do Industries Explain Momentum?", *Journal of Finance* 54(4).
