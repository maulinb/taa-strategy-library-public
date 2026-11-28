"""Pull all regime dashboard data via Yahoo Finance. Cached to parquet."""

import os

import yfinance as yf

OUT = os.path.expanduser("~/workspace/regime-dashboard/data")
os.makedirs(OUT, exist_ok=True)

TICKERS = {
    "^GSPC": "sp500",
    "^VIX": "vix",
    "^VXV": "vxv3m",  # CBOE 3-month vol index (term structure)
    "SPY": "spy",
    "HYG": "hyg",
    "LQD": "lqd",
    "TLT": "tlt",
    "IEF": "ief",
    "GLD": "gld",
    "XLE": "xle",
    "XLF": "xlf",
    "XLK": "xlk",
    "XLU": "xlu",
    "XLV": "xlv",
    "XLI": "xli",
    "XLP": "xlp",
    "XLY": "xly",
    "XLB": "xlb",
    "XLRE": "xlre",
    "XLC": "xlc",
}
SECTORS = ["xle", "xlf", "xlk", "xlu", "xlv", "xli", "xlp", "xly", "xlb", "xlre", "xlc"]


def pull():
    for tk, name in TICKERS.items():
        path = f"{OUT}/{name}.parquet"
        if os.path.exists(path):
            print(f"cached: {name}")
            continue
        print(f"pulling {tk} ...", flush=True)
        try:
            df = yf.download(tk, start="1995-01-01", end="2026-10-12", progress=False, auto_adjust=False)
            if df is None or df.empty:
                print(f"  EMPTY: {tk}")
                continue
            df.columns = [c[0].lower() if isinstance(c, tuple) else str(c).lower() for c in df.columns]
            keep = [c for c in ["open", "high", "low", "close", "adj close", "volume"] if c in df.columns]
            df = df[keep]
            df.to_parquet(path)
            print(f"  saved {name}: {len(df)} rows {df.index[0].date()}->{df.index[-1].date()}")
        except Exception as e:
            print(f"  FAIL {tk}: {e}")


if __name__ == "__main__":
    pull()
