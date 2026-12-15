## Background

The AI build-out is paid for largely by five companies. Microsoft, Alphabet, Amazon, Meta, and Oracle buy the accelerators, networking, and data-center capacity that the compute, photonics, and power baskets on this site sell. Their capital spending is therefore the revenue line behind much of the AI infrastructure trade, and its growth rate and its share of their cash flow are early signals of how long the build-out can continue.

## Method

- **Source.** The SEC's XBRL company-facts API, which returns every value each company has reported for a given accounting concept in its 10-Q and 10-K filings.
- **Capital spending.** Cash paid for property and equipment (us-gaap PaymentsToAcquirePropertyPlantAndEquipment, or the closest concept a company reports). This excludes assets acquired under finance leases, which some of these companies use heavily, so it understates total investment.
- **Quarterly values.** Cash-flow statements in 10-Q filings report year-to-date totals. Quarterly values come from differencing consecutive year-to-date figures that share a fiscal-year start; a reported three-month value is used directly when one exists.
- **Calendar quarters.** Fiscal quarters are mapped to the calendar quarter in which they end. Microsoft's fiscal year ends in June and Oracle's in May, so their quarters align to calendar quarters only by end date.
- **Intensity.** Trailing four-quarter capital spending divided by trailing four-quarter operating cash flow.
- **Market link.** Correlation of year-over-year growth in combined trailing capital spending with the same quarter's and the next quarter's return on the AI compute, photonics, and nuclear and power baskets.

## Data

SEC EDGAR XBRL company facts (data.sec.gov), updated as companies file. The latest quarter appears about four to six weeks after it ends.

## Limitations

- **Cash capex is not AI capex.** The figures include all property and equipment, not only AI data centers.
- **Few observations.** The capex-to-returns correlations rest on a few dozen quarters and overlapping trailing sums; read them as descriptive.
- **Reporting differences.** Companies tag concepts differently and restate prior periods; the latest filed value is used for each period.

## References

- U.S. Securities and Exchange Commission. EDGAR Application Programming Interfaces (XBRL company facts).
