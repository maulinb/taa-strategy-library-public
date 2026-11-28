# Test-only shim: route yfinance.download through Yahoo's public chart API
# (yfinance's crumb endpoint is 429-limited on this box). Same data, same shape.
import time

try:
    import pandas as pd
    import requests
    import yfinance as yf
except Exception:
    yf = None


def _one(t, start, end, auto_adjust):
    p1 = int(pd.Timestamp(start or "1900-01-01").timestamp()) if start else 0
    p2 = int(pd.Timestamp(end).timestamp()) if end else int(time.time())
    for k in range(4):
        try:
            r = requests.get(
                f"https://query1.finance.yahoo.com/v8/finance/chart/{t}",
                params={"period1": max(p1, -2208988800), "period2": p2, "interval": "1d", "events": "div,split"},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=30,
            )
            if r.status_code == 429:
                time.sleep(5 * (k + 1))
                continue
            j = r.json()["chart"]["result"][0]
            break
        except Exception:
            time.sleep(2)
            j = None
    if not j or "timestamp" not in j:
        return None
    q = j["indicators"]["quote"][0]
    idx = pd.to_datetime(j["timestamp"], unit="s").normalize()
    df = pd.DataFrame({k2.capitalize(): q.get(k2) for k2 in ("open", "high", "low", "close", "volume")}, index=idx)
    adj = j["indicators"].get("adjclose", [{}])[0].get("adjclose")
    df["Adj Close"] = adj if adj else df["Close"]
    df = df.dropna(subset=["Close"])
    df = df[~df.index.duplicated(keep="last")]
    if auto_adjust:
        f = df["Adj Close"] / df["Close"]
        for c in ("Open", "High", "Low"):
            df[c] = df[c] * f
        df["Close"] = df["Adj Close"]
        df = df.drop(columns="Adj Close")
    df.index.name = "Date"
    return df


def download(tickers, start=None, end=None, auto_adjust=True, progress=False, period=None, **kw):
    if isinstance(tickers, str):
        tickers = tickers.replace(",", " ").split()
    if period and not start:
        start = pd.Timestamp.today() - pd.Timedelta(days={"5d": 7, "1mo": 31, "1y": 366}.get(period, 36500))
    fr = {t: _one(t, start, end, auto_adjust) for t in tickers}
    fr = {t: d for t, d in fr.items() if d is not None and len(d)}
    if not fr:
        return pd.DataFrame()
    out = pd.concat(fr, axis=1).swaplevel(0, 1, axis=1).sort_index(axis=1)
    if kw.get("group_by") == "ticker":
        out = out.swaplevel(0, 1, axis=1).sort_index(axis=1)
    return out


if yf is not None:
    yf.download = download
