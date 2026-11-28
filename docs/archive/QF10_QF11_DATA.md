# QF-10 and QF-11: Investigation Data

## QF-10: kmeansregime optimizer matmul failure

**File:** `strategy_kmeansregime.py`, function `_max_sharpe` (~line 258-283)

**Error:** `matmul: Input operand 1 does not have enough dimensions (has 0, but gufunc wants 2)`

**Root cause:** In the caller (~line 348-350):
```python
sc = np.cov(sub.values, rowvar=False)
```

When `sub` has only 1 asset column (or 1 row), `np.cov` returns a 0-d or 1-d
array instead of 2-d. Then in `neg_sharpe`:
```python
vol = float(np.sqrt(w @ cov @ w))
```
fails because `cov` isn't 2-dimensional.

**Suggested fix (from ticket):**
Ensure inputs are at least 1-d/2-d before matmul:
```python
mu = np.atleast_1d(mu)
cov = np.atleast_2d(cov)
```
at the top of `_max_sharpe`. Add a unit test for single-asset window.

**Failure frequency:** 6 times per run (per ticket).

---

## QF-11: profitability / qvm missing fundamentals builder

**File:** `data/fundamentals_pit_annual.csv` (2.1 MB, built 2026-10-11)

**Schema:**
```
symbol,stmt,date,fiscalYear,period,grossProfit,longTermDebt,netIncome,
operatingCashFlow,revenue,totalAssets,totalCurrentAssets,
totalCurrentLiabilities,totalDebt,totalStockholdersEquity,
weightedAverageShsOut,researchAndDevelopmentExpenses
```

**Source:** FMP annual financial statements with PIT `acceptedDate`.
Related builder: `data/pull_fundamentals_pit.py` builds the QUARTERLY
version (`fundamentals_pit_q.csv`). No builder exists for the ANNUAL version.

**Consumers:**
- `strategy_profitability.py` (~line 100-140): reads annual file directly
- `strategy_qvm.py`: reads annual file directly

**Impact:** All 3 profitability modes report CAGR=0.00%, Sharpe=0.00 and
still count as PASS (they hold cash when the screen selects nothing).

**Suggested fix (from ticket):**
1. Write `data/build_fundamentals_pit_annual.py` — adapt from
   `pull_fundamentals_pit.py` but request annual statements from FMP
   (or aggregate quarterly → annual).
2. Register in `data/ensure_cache.py` BUILDERS:
   ```python
   "fundamentals_pit_annual.csv": "build_fundamentals_pit_annual.py",
   ```
3. Route both consumers through `ensure_cache("fundamentals_pit_annual.csv")`.
4. Make the strategy raise when the panel is missing/empty instead of
   returning zero weights.

**Note:** FMP credentials required (via FMP credentials). The quarterly
builder uses `--index sp500 --limit 60` pattern; annual builder should
follow the same.
