"""Constants. Every threshold used by the analysis is here, set before results were looked at."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"            # re-fetchable API responses (git-ignored)
WEEKENDS = DATA / "weekends"  # one small JSON per weekend, kept forever (the API forgets old hourly candles)
SNAPSHOTS = DATA / "snapshots"  # own mark / oracle / open-interest snapshots (the API has no history of these)
SITE = ROOT / "site"
SITE_DATA = SITE / "data"

REPO = "PrafullJ0shi/hip3-weekend-board"
SITE_URL = "https://prafullj0shi.github.io/hip3-weekend-board/"

TZ = "America/New_York"

# Weekend windows, in New York time. "stop" is the last moment the deployer's external
# stock price is live on Friday; "resume" is the first moment it is live again.
# Source for xyz / para / io: each deployer's published documentation, as summarised by
# perpys.com/markets/weekend. Other dexes are checked from data (see METHOD.md section 3) and
# left out until their session is known.
# (stop_weekday, stop_hhmm, resume_weekday, resume_hhmm); weekday: Mon=0 .. Sun=6
WINDOWS = {
    "xyz":  {"stop": (4, "20:00"), "resume": (6, "20:05"), "doc": "trade.xyz: Fri 8:00 PM to Sun 8:05 PM ET"},
    "para": {"stop": (4, "20:00"), "resume": (6, "20:00"), "doc": "Paragon: Fri 8:00 PM to Sun 8:00 PM ET"},
    "io":   {"stop": (4, "16:00"), "resume": (0, "09:30"), "doc": "Entropy: Fri 4:00 PM to Mon 9:30 AM ET"},
}

STOCK_CATEGORIES = {"stocks", "stock"}
MIN_OI_USD = 1_000_000.0       # a market enters a weekend table only with this much open interest at the Friday reading
FIRST_CANDLE_PAGE = 5000       # the API keeps only the most recent 5000 candles per interval

# Test design (fixed before the results were read)
TRAIN_MIN_WEEKENDS = 8         # expanding window: first forecast is made after this many weekends
BOOTSTRAP_N = 5000
BOOTSTRAP_SEED = 20261208
CI_LEVEL = 0.95

# Herd
HERD_MIN_WALLETS = 3           # a market-weekend needs this many cohort wallets trading it to get a herd reading
