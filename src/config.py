"""Universe, data series, and study parameters.

Everything the site covers is defined here. Edit tickers or parameters in this file and
the next build (local or GitHub Actions) picks them up.
"""

AUTHOR = "Benjamin Curtis"
SITE_TITLE = "Liquidity Cycle Research"
SITE_DESCRIPTION = (
    "Weekly research on Federal Reserve liquidity, interest rates, crypto, and the AI trade, plus "
    "monthly sector calls with a public track record. Rebuilt every Monday from public data."
)
REPO = "Benjamin-Curtis2026/liquidity-cycle-research"
SITE_URL = "https://benjamin-curtis2026.github.io/liquidity-cycle-research/"

START_DATE = "2010-01-01"
# Series that need a longer history than START_DATE (recession model covers three recessions)
SERIES_START = {"T10Y3M": "2000-01-01", "USREC": "2000-01-01"}

# ---------------------------------------------------------------------------
# FRED series (downloaded without an API key from fredgraph.csv)
# ---------------------------------------------------------------------------
FRED_SERIES = {
    "WALCL": "Federal Reserve total assets, Wednesday level",
    "WTREGEN": "Treasury General Account, week ending Wednesday",
    "RRPONTSYD": "Overnight reverse repurchase agreements, daily",
    "M2SL": "M2 money stock, monthly, seasonally adjusted",
    "DFEDTARU": "Federal funds target range, upper bound",
    "DFEDTARL": "Federal funds target range, lower bound",
    "DFF": "Effective federal funds rate",
    "DTB3": "3-month Treasury bill, secondary market",
    "DGS2": "2-year Treasury, constant maturity",
    "DGS10": "10-year Treasury, constant maturity",
    "T10Y2Y": "10-year minus 2-year Treasury spread",
    "DFII10": "10-year TIPS real yield",
    # Macro: inflation, labor, growth, recession signals
    "CPIAUCSL": "Consumer price index, all items",
    "CPILFESL": "Consumer price index, less food and energy",
    "PCEPILFE": "Core PCE price index",
    "UNRATE": "Unemployment rate",
    "PAYEMS": "Nonfarm payrolls",
    "SAHMREALTIME": "Real-time Sahm rule recession indicator",
    "GDPC1": "Real GDP",
    "GDPPOT": "Real potential GDP (CBO)",
    "T10Y3M": "10-year minus 3-month Treasury spread",
    "T10YIE": "10-year breakeven inflation",
    "T5YIFR": "5-year, 5-year forward inflation expectation",
    "USREC": "NBER recession indicator",
    # Financial conditions
    "VIXCLS": "CBOE VIX",
    "BAMLH0A0HYM2": "ICE BofA US high yield option-adjusted spread",
    "BAMLC0A0CM": "ICE BofA US corporate (investment grade) option-adjusted spread",
    "NFCI": "Chicago Fed National Financial Conditions Index",
    "DTWEXBGS": "Broad trade-weighted U.S. dollar index",
    "DCOILWTICO": "WTI crude oil spot price",
    # Global central-bank balance sheets and exchange rates
    "ECBASSETSW": "ECB total assets, millions of euros, weekly",
    "JPNASSETS": "Bank of Japan total assets, 100 millions of yen, monthly",
    "DEXUSEU": "U.S. dollars per euro",
    "DEXJPUS": "Japanese yen per U.S. dollar",
    "CBBTCUSD": "Coinbase bitcoin price (fallback source)",
    "CBETHUSD": "Coinbase ether price (fallback source)",
}

# Used only if Yahoo Finance and the local cache both fail.
FRED_PRICE_FALLBACK = {"BTC-USD": "CBBTCUSD", "ETH-USD": "CBETHUSD"}

# ---------------------------------------------------------------------------
# Market universe
# ---------------------------------------------------------------------------
CRYPTO = {"BTC-USD", "ETH-USD", "SOL-USD"}

# Assets used for the moving-average, level-map, and regime studies.
CORE_ASSETS = {
    "BTC-USD": "Bitcoin",
    "ETH-USD": "Ether",
    "SPY": "S&P 500 (SPY)",
    "QQQ": "Nasdaq-100 (QQQ)",
    "SMH": "Semiconductors (SMH)",
    "IGV": "Software (IGV)",
    "URA": "Uranium and nuclear (URA)",
}

# Equal-weight thematic baskets. Membership reflects 2026 relevance, which builds
# hindsight into historical basket returns; the themes report discusses this bias.
THEMES = {
    "AI compute": ["NVDA", "AVGO", "AMD", "TSM", "MU", "ASML"],
    "Software": ["MSFT", "ORCL", "NOW", "CRM", "PLTR", "ADBE"],
    "Photonics and optical networking": ["COHR", "LITE", "CIEN", "FN", "AAOI", "GLW", "MRVL"],
    "Nuclear and power": ["CCJ", "CEG", "VST", "BWXT", "LEU", "OKLO", "SMR"],
    "Crypto": ["BTC-USD", "ETH-USD", "SOL-USD"],
}
THEME_ETFS = {
    "AI compute": "SMH",
    "Software": "IGV",
    "Nuclear and power": "URA",
}
BENCHMARK = "QQQ"
FOMC_TICKERS = ["BTC-USD", "QQQ", "SPY", "TLT"]
RISK_ASSETS = {
    "BTC-USD": "Bitcoin", "ETH-USD": "Ether", "SPY": "S&P 500", "QQQ": "Nasdaq-100",
    "SMH": "Semis", "IGV": "Software", "URA": "Uranium", "TLT": "Long Treasuries", "GLD": "Gold",
}
REGIME_TEST_ASSETS = ["BTC-USD", "QQQ", "SMH"]
PORTFOLIO_ASSETS = {"stocks": "SPY", "bonds": "AGG", "bitcoin": "BTC-USD"}
EXPLORER_ASSETS = {**{t: n for t, n in {
    "BTC-USD": "Bitcoin", "ETH-USD": "Ether", "SOL-USD": "Solana", "SPY": "S&P 500 (SPY)",
    "QQQ": "Nasdaq-100 (QQQ)", "SMH": "Semiconductors (SMH)", "IGV": "Software (IGV)",
    "URA": "Uranium and nuclear (URA)", "GLD": "Gold (GLD)", "TLT": "Long Treasuries (TLT)",
    "NVDA": "Nvidia", "MSFT": "Microsoft", "TSM": "TSMC", "AVGO": "Broadcom", "CCJ": "Cameco",
    "CEG": "Constellation Energy", "COHR": "Coherent", "LITE": "Lumentum", "PLTR": "Palantir",
}.items()}}
DCA_ASSETS = ["BTC-USD", "ETH-USD", "SPY", "QQQ"]
# Longer daily histories used only by the seasonality study
LONG_HISTORY = {"SPY": "1993-01-01", "QQQ": "1999-03-01"}
LEAD_LAG_ASSETS = ["BTC-USD", "QQQ", "SPY", "SMH"]

# ---------------------------------------------------------------------------
# Study parameters
# ---------------------------------------------------------------------------
MA_WINDOWS = (50, 100, 200)          # weekly simple moving averages
RETRACE_BAND = 0.03                  # weekly low within 3% of the MA counts as a test
RETRACE_PRIOR_EXTENSION = 0.10       # price must have closed >= 10% above the MA ...
RETRACE_LOOKBACK = 26                # ... at some point in the prior 26 weeks
RETRACE_COOLDOWN = 13                # weeks before another test of the same MA is counted
FORWARD_HORIZONS = (4, 13, 26, 52)   # weeks
PERMUTATION_DRAWS = 5000

LIQUIDITY_WINDOW = 13                # weeks, for the liquidity impulse / regime
LEAD_LAG_BLOCK = 4                   # weeks per non-overlapping block
LEAD_LAG_MAX_BLOCKS = 6              # test leads of 0..24 weeks

TREND_MA = 50                        # weekly SMA used by the trend filter
COST_BPS = 10                        # one-way cost per position change, basis points

# Policy-rule and recession-model parameters
# Each Taylor-type rule: (neutral real rate r*, inflation-gap weight, output-gap weight)
TAYLOR_RULES = {
    "Taylor (1993)": (2.0, 0.5, 0.5),
    "Taylor with r* = 1%": (1.0, 0.5, 0.5),
    "Balanced approach (r* = 1%)": (1.0, 0.5, 1.0),
}
INFLATION_TARGET = 2.0
# Probit on the monthly-average 10-year minus 3-month spread, 12 months ahead
# (Estrella and Trubin specification used in the New York Fed's published model)
RECESSION_PROBIT = (-0.5333, -0.6330)
CONDITIONS_LOOKBACK_YEARS = 5

# Bitcoin in a portfolio
BTC_WEIGHTS = (0.0, 0.01, 0.025, 0.05, 0.10)
REBALANCE = {"Monthly": 4, "Quarterly": 13, "Annually": 52, "Never": 0}

# Bitcoin halvings (block-reward cuts); the 2012 halving predates the price data used here
HALVINGS = ["2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20"]
NEXT_HALVING_ESTIMATE = "2028-04-15"

# Hyperscaler capital spending from SEC XBRL company facts
SEC_COMPANIES = {
    "Microsoft": "0000789019", "Alphabet": "0001652044", "Amazon": "0001018724",
    "Meta": "0001326801", "Oracle": "0001341439",
}
SEC_CAPEX_CONCEPTS = [
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsToAcquireProductiveAssets",
    "PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets",
]
SEC_OCF_CONCEPT = "NetCashProvidedByUsedInOperatingActivities"
SEC_USER_AGENT = "Liquidity Cycle Research (github.com/Benjamin-Curtis2026/liquidity-cycle-research)"

# ---------------------------------------------------------------------------
# Sector calls (forecasts page)
# ---------------------------------------------------------------------------
SECTORS = {
    "XLK": "Technology", "XLF": "Financials", "XLE": "Energy", "XLV": "Health care",
    "XLY": "Consumer discretionary", "XLP": "Consumer staples", "XLI": "Industrials",
    "XLB": "Materials", "XLU": "Utilities", "XLRE": "Real estate", "XLC": "Communication services",
}
SECTOR_BENCH = "SPY"
SECTOR_START = "1998-12-01"          # Select Sector SPDR funds launched in December 1998
SECTOR_HORIZON = 13                  # weeks; every call is graded 13 weeks after its data date
SECTOR_TOP_N = 3                     # top 3 Overweight, bottom 3 Underweight, the rest Neutral
SECTOR_BACKTEST_START = "2006-01-01"
CALLS_START = "2027-01-01"           # no call is locked before this date; the first set is January 2027
MODEL_MOMENTUM = (26, 4)             # relative return from 26 weeks ago to 4 weeks ago
MODEL_MIN_TRAIN = 156                # weeks of history before a sector's macro fit is used
ANALOG_K = 10                        # closest historical months used by the History column
ANALOG_SPACING = 6                   # months between any two matches (distinct episodes)
ANALOG_EXCLUDE = 24                  # ignore the most recent 24 months when searching
ANALOG_HORIZON = 3                   # months of forward returns per match
ANALOG_LONG_BACKTEST_START = "1975-01"
# Kenneth French 12-industry portfolios standing in for each sector before the funds existed
FRENCH_INDUSTRIES = "12_Industry_Portfolios"
FRENCH_FACTORS = "F-F_Research_Data_Factors"
FRENCH_MAP = {
    "XLK": ["BusEq"], "XLF": ["Money"], "XLE": ["Enrgy"], "XLV": ["Hlth"], "XLY": ["Durbl", "Shops"],
    "XLP": ["NoDur"], "XLI": ["Manuf"], "XLB": ["Chems"], "XLU": ["Utils"], "XLC": ["Telcm"],
}
# FRED series for the sector work and how far back each is needed
SECTOR_FRED = {
    "DGS10": "2002-06-01", "BAA10Y": "2002-06-01", "DCOILWTICO": "2002-06-01",
    "WALCL": "2002-12-01", "WTREGEN": "2002-12-01", "RRPONTSYD": "2002-12-01",
    "GS10": "1950-01-01", "TB3MS": "1950-01-01", "FEDFUNDS": "1950-01-01", "BAA": "1950-01-01",
    "CPIAUCSL": "1950-01-01", "UNRATE": "1950-01-01", "WTISPLC": "1950-01-01",
}

# ---------------------------------------------------------------------------
# Housing outlook (forecasts page)
# ---------------------------------------------------------------------------
# FHFA all-transactions house price indexes (quarterly, not seasonally adjusted)
HOUSING_METROS = {
    "SAT": ("San Antonio", "ATNHPIUS41700Q"),
    "AUS": ("Austin", "ATNHPIUS12420Q"),
    "DAL": ("Dallas", "ATNHPIUS19124Q"),
}
HOUSING_RATE = "MORTGAGE30US"        # Freddie Mac 30-year fixed average, weekly since 1971
HOUSING_TREASURY = "DGS10"
HOUSING_HORIZON = 2                  # quarters past the last published index: the quarter now starting
HOUSING_TEST_START = "1990Q1"        # first quarter forecast in testing
HOUSING_SPLIT = "2006Q1"             # methods are chosen on earlier quarters and scored once on later ones
HOUSING_RANGE = 0.80                 # share of past misses the likely range is built to hold
HOUSING_FLAT = 0.01                  # yearly growth within 1 point of zero is called Flat
RATE_WINDOW = 520                    # weeks of past 13-week moves behind the mortgage-rate range

LEVEL_CONFLUENCE_TOL = 0.025         # levels within 2.5% of each other are "confluent"
VOLUME_PROFILE_DAYS = 730            # calendar-day lookback for the volume profile
FIB_LOOKBACK_WEEKS = 104


def all_tickers():
    tickers = (list(CORE_ASSETS) + [BENCHMARK] + FOMC_TICKERS + list(THEME_ETFS.values())
               + list(RISK_ASSETS) + list(PORTFOLIO_ASSETS.values()) + list(EXPLORER_ASSETS))
    for members in THEMES.values():
        tickers += members
    seen, ordered = set(), []
    for t in tickers:
        if t not in seen:
            seen.add(t)
            ordered.append(t)
    return ordered
