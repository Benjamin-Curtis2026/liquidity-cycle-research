I'm Benjamin Curtis, a biochemistry major at The University of Texas at Austin, class of 2028. I built this site to test, with data, the market ideas I follow most closely: how Federal Reserve liquidity moves risk assets, what markets expect from the Fed, whether pullbacks to major weekly moving averages or fearful sentiment are worth buying, how Bitcoin fits in a portfolio, and which layers of the AI build-out are leading. Each quarter I also publish a forecast for Texas home prices and mortgage rates, and I keep score of it in public.

### Approach

My training in the lab sciences shapes how I approach markets. Each study states its question and its test before the results are known, measures every result against a baseline the way an experiment is measured against a control, and reports its limitations alongside its findings. Every verdict on the site is computed from the data by a stated rule each week, so a result can change from Supported to Mixed as new data arrives, and the rule for each is listed in the study's methodology.

The work draws on statistical inference (permutation tests, multiple-comparison corrections, non-overlapping samples, and regression), event studies and backtests with transaction costs and a cash yield, portfolio simulation with rebalancing, probability distributions extracted from prediction-market prices, policy-rule and recession models, and data from the Fed's balance sheet, the Treasury and credit markets, and company filings with the SEC.

### Why finance

I'm pursuing a Master of Science in Finance to build the formal foundation in asset pricing, fixed income, and econometrics behind questions like these, with the goal of a career in financial analysis and advising, where explaining what the data says matters as much as finding it. Next on this project: walk-forward testing of the regime rules, monetary-policy surprises measured from fed funds futures, the People's Bank of China in the global liquidity measure, and valuation data for the AI infrastructure baskets.

### Data

Federal Reserve Bank of St. Louis (FRED) for balance-sheet, rate, yield, inflation, labor, and credit series; Yahoo Finance for adjusted daily prices; Coin Metrics for Bitcoin prices before September 2014; Kalshi and Polymarket for rate-decision contracts; Alternative.me for the Crypto Fear & Greed Index; SEC EDGAR for company capital spending; the Kenneth R. French Data Library for industry returns since 1926; the Federal Reserve Board for FOMC dates.

### Tools

Python (pandas, NumPy, SciPy) for the analysis, with interactive charts drawn in the browser by Apache ECharts and TradingView Lightweight Charts. GitHub Actions rebuilds and republishes the site every Monday, and each build saves a snapshot of the week's readings to the repository. I used AI-assisted coding tools in development; the research questions are mine.
