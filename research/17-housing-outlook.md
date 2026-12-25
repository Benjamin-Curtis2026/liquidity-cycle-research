## How the home-price forecast works

The forecast is that yearly home-price growth stays where it is. If prices in a city rose 3% over the past year, the forecast for two quarters later is also 3%. Case and Shiller (1989) showed that home prices tend to keep moving in the same direction from one year to the next, and later work such as Titman, Wang, and Yang (2014) found the same pattern across metro areas.

Prices come from the Federal Housing Finance Agency's all-transactions index for each metro area, which tracks repeat sales and refinancings of the same homes. The figure for a quarter is published about two months after it ends. A forecast made in January therefore uses prices through September and looks ahead to January through March.

A forecast of 1% or more is labeled Rising, -1% or less is Falling, and anything between is Flat.

## How the likely ranges are set

The range is the forecast plus or minus a typical miss: the size that 80% of past misses stayed within. For home prices, those are the method's own misses in that city since 1990. For the mortgage rate, they are the 13-week moves of the last ten years. The range is the same width in both directions, because nothing tested could say reliably which way a miss would go.

## How the methods were chosen

Three simple guesses were compared: the past year's pace continues, prices stay flat, and growth returns to its long-run average. Six fitted models were tested too. They let growth fade toward normal, allow for turning points, and add the change in mortgage rates, each fitted city by city and for all three cities together.

Methods were compared only on forecasts for 1990 to 2005, then scored on 2006 onward. The simplest guess, that the past year's pace continues, had the smallest average miss in both periods. The fitted models use only outcomes that had already been published at each date.

Five rules were tested for the direction of mortgage rates: the last three months' move repeating, and models fitted to the recent trend, the gap over the 10-year Treasury yield, the latest Treasury move, and all three together. Before 2006, none did meaningfully better than assuming no change, so there is no direction call.

## Grading and the track record

Forecasts lock on the first scheduled or manual build of each quarter, starting in January 2027, and are saved to `history/forecasts.csv`. Home prices are graded on the first official figure for the quarter. A forecast is Closer if it missed by less than the guess that prices stay flat, and it is also marked in or out of its range. The mortgage rate is graded 13 weeks later on whether it stayed inside the range.

## Limitations

- Half of each year's growth has already happened when a forecast is made, so it can look more accurate than it is.
- The index covers homes with conforming mortgages bought or backed by Fannie Mae and Freddie Mac. It leaves out cash sales and most luxury homes.
- The index is revised as new sales come in. The test uses today's revised figures, not the ones first published.
- A forecast that the current pace continues will always miss turning points.
- Dallas means the Dallas-Plano-Irving area and does not include Fort Worth. San Antonio includes New Braunfels, and Austin includes Round Rock and Georgetown.
- Smaller markets such as Kerr County are left out because their index is published only once a year.

## Sources

House price indexes from the Federal Housing Finance Agency and the 30-year mortgage rate from Freddie Mac, both through [FRED](https://fred.stlouisfed.org). Case, K. and Shiller, R. (1989), "The Efficiency of the Market for Single-Family Homes", *American Economic Review* 79(1). Titman, S., Wang, K. and Yang, J. (2014), "The Dynamics of Housing Prices", NBER Working Paper 20418.
