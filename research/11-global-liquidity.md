## Background

The U.S. net liquidity measure tracks only the Federal Reserve. Bitcoin and other global risk assets trade against dollar liquidity worldwide, and the European Central Bank and the Bank of Japan together hold balance sheets comparable in size to the Fed's. A weaker dollar also raises the dollar value of their balance sheets, so currency moves change "global liquidity" even when no central bank acts.

## Method

- **Global liquidity.** Month-end total assets of the Fed, the ECB (converted at the month-end dollar-euro rate), and the Bank of Japan (converted at the month-end yen-dollar rate), in billions of U.S. dollars.
- **Currency effect.** A constant-exchange-rate version holds both exchange rates at their latest values, so changes reflect balance sheets only. The 12-month change is split into a balance-sheet part and a currency part.
- **Lead-lag test.** Monthly log changes in each liquidity measure are correlated with Bitcoin's monthly log return zero to six months later. Monthly changes do not overlap, so ordinary p-values are approximately valid.
- **Comparison.** The same test is run for global liquidity in dollars, global liquidity at constant exchange rates, U.S. net liquidity, and Fed assets alone, to see whether the global measure adds anything.

## How the verdict is set

**Supported** if a positive correlation at a lead of one month or more survives a Bonferroni correction across all measures and leads. **Mixed** if some correlation clears p < 0.05 on its own. **Not supported** otherwise.

## Data

| Series | Source |
|:---|:---|
| WALCL | Fed total assets, FRED |
| ECBASSETSW | ECB total assets, FRED |
| JPNASSETS | Bank of Japan total assets, FRED |
| DEXUSEU, DEXJPUS | Exchange rates, FRED |
| BTC-USD | Yahoo Finance |

## Limitations

- **Three central banks.** The People's Bank of China, the Bank of England, and others are excluded; commercial-bank credit and the Treasury's cash balance abroad are not measured.
- **Monthly data.** The Bank of Japan reports monthly and with a lag, so the latest month may carry the previous month's value.
- **Few independent cycles.** Most of the variation comes from the 2020 expansion and the 2022 to 2024 contraction.

## References

- Howell, M. (2020). *Capital Wars: The Rise of Global Liquidity*. Palgrave Macmillan.
- Board of Governors of the Federal Reserve System; European Central Bank; Bank of Japan. Balance-sheet releases via FRED.
