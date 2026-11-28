# Implementation Spec — RP3 Capped (Beyond Passive exposure cap on OUR RP3)

**File:** `research/sandbox/sandbox_strategy_rp3capped.py` (class `RP3Capped`, subclass of root `RP3TrendTilted`)
**Source:** Beyond Passive (2026-10-24), "Long Volatility Is the Wrong Hedge for a Risk-Parity Portfolio" — https://beyondpassive.substack.com/p/long-volatility-is-the-wrong-hedge
**Replication status:** CAP EXPERIMENT ON OUR RP3 — not a replication of the author's claim. The author's base portfolio (the "poor man's trend" portfolio) follows five rules that are image-only in the article, and its 8% vol target levers it (exposure >1x capital on 35% of days since 2004, up to 2.27x). Our root rp3 has no vol-targeting layer and is unlevered (weights sum to ≤1.0, remainder in BIL), so it does not match the author's base and the author's 14.3% → 12.4% drawdown claim cannot be replicated from it. Root `strategy_riskparitytf.py` matches even less (different universe, no vol targeting, unlevered).
**Spec scope:** the `RP3Capped` class and its 2 registry modes (`rp3capped_riskadj`, `rp3capped_smaband`), each mirroring one root rp3 mode with the exposure cap added.

## 1. Modes

| Mode | Base mode | Trend signal (`trend`) | Signal definition |
|---|---|---|---|
| `rp3capped_riskadj` | `rp3_riskadj` | `riskadj` | z = 12-month total return / annualized trailing-12m vol, clipped to [−1, +1] |
| `rp3capped_smaband` | `rp3_smaband` | `smaband` | +1 if price > 10m SMA × (1+band); −1 if price < 10m SMA × (1−band); else NaN (neutral → whole month skipped, NOT half weight — inherited rp3 behaviour) |

Per-mode parameters (defaults; overridable at construction):

| Parameter | Default | Meaning |
|---|---|---|
| `vol_lookback_d` | 60 | Trailing daily-vol window (trading days) for the inverse-vol RP core (inherited rp3 assumption A1) |
| `mom_lookback_m` | 12 | 12-month return window for the `riskadj` signal |
| `sma_lookback_m` | 10 | 10-month SMA window for the `smaband` signal |
| `sma_band` | 0.03 | ±3% band around the 10m SMA (inherited rp3 assumption A3) |
| `target_vol` | 0.08 | Vol target the caps scale with (see §5) |

## 2. Universe (exact tickers and roles)

Identical to root rp3, declared once in root `_TICKERS` and referenced by both modes via `"tickers"`; Algo logic reads tickers from `self.config["tickers"]`, never from literals:

| Role | Ticker |
|---|---|
| `equity` | SPY (risk-parity core) |
| `bond_long` | TLT (risk-parity core) |
| `gold` | GLD (risk-parity core) |
| `cash` | BIL (T-bill cash; de-tilted remainder + cap-freed weight) |

Full traded universe = the 4 tickers above.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (dividend-/split-adjusted; Yahoo `auto_adjust=True`), declared via `DATA_SOURCES` (`"yahoo": [BIL, GLD, SPY, TLT]`).
- **Signal calendar:** month-ends are the last row present in the panel per month; signals computed at month-end apply to the following month (no lookahead) — inherited from root rp3 (`run_daily_direct` shifts monthly weights by one day).
- **Warmup:** months with any NaN RP weight or signal emit no weights (inherited). Note the `smaband` quirk inherited from rp3: a month is skipped unless ALL THREE assets are outside their SMA bands, so only 84 active months vs 222 for `riskadj` over the same run window.

## 4. Core computation (inherited from root rp3, unchanged)

1. Risk-parity weights: inverse trailing-60d daily vol, normalized to sum 1 across SPY/TLT/GLD.
2. Trend signal per asset in [−1, +1] (per §1).
3. Tilted weight = rp_weight × (0.5 + 0.5 × signal); de-tilted remainder parked in BIL.

## 5. The exposure cap (the only new logic)

Article (readable text): "at the 8% target, never more than 1.5 times capital in total and never more than 0.7 in one ETF", scaled with the target vol ("At 6% that is 1.12 times, at 10% 1.88 times"). Implemented as:

```
total_cap   = 1.5 * (target_vol / 0.08)
per_etf_cap = 0.7 * (target_vol / 0.08)
```

Applied per month, after the rp3 tilt, in this order:

1. **Per-ETF clip:** each core weight clipped at `per_etf_cap`.
2. **Total cap:** if the clipped core sum exceeds `total_cap`, scale all three core weights down proportionally to `total_cap`.
3. **Cash:** BIL = max(0, 1 − core sum). Freed weight goes to BIL, never to the other ETFs.

**Interpretation note (the crux):** our rp3 has NO vol target, so `target_vol` is not a property of the base — it is a parameter of the cap. The literal reading used here sets `target_vol = 0.08` (the author's stated target), giving caps 1.5x / 0.7x. Sensitivity: rp3's realised portfolio vol is 7.18% (riskadj) / 8.05% (smaband); scaling the caps to realised vol gives 1.35x/0.63x and 1.51x/0.70x — still never binding, because the measured max single-ETF weight is 0.5566 and max total is 1.0000. The finding is robust to the interpretation.

## 6. Measured result (smoke test, yfinance through 2026-10-27)

| Mode | Months | Max total | Max single | Total-cap binds | Per-ETF-cap binds | Uncapped (root rp3) | Capped |
|---|---|---|---|---|---|---|---|
| `rp3capped_riskadj` | 222 | 1.0000 | 0.5566 (Nov 2008, TLT) | 0 | 0 | 7.31% / 1.02 / −12.51% | identical |
| `rp3capped_smaband` | 84 | 1.0000 | 0.5566 | 0 | 0 | 7.52% / 0.93 / −14.28% | identical |

(CAGR / Sharpe / MaxDD; windows 2008-06-02 → 2026-10-27 riskadj, 2008-03-03 → 2026-10-27 smaband.) The capped equity curve is numerically identical to the uncapped root rp3 curve on the same data — verified in the smoke test (`equity identical to uncapped: True`), not asserted.

**Verdict: honest NEGATIVE as a cap experiment.** The cap is a no-op on our rp3: an unlevered base never reaches 1.5x total or 0.7x in one ETF. The author's cap only matters on a levered vol-targeted base, which we do not have in text form (the base's five rules are image-only). Revisit only if the base rule set is published in text. A cap alone is not a standalone strategy; no promotion, no paper-map change.

## 7. Validation / reproduction

```bash
cd ~/workspace/taa-repo
python3 research/sandbox/sandbox_strategy_rp3capped.py
```

Imports `RP3TrendTilted` from root `strategy_rp3.py` (repo root added to `sys.path` in-file). Runs both modes capped vs uncapped on the same yfinance panel and prints bind counts plus before/after CAGR/Sharpe/MaxDD. Expected output: 0 binds in both modes, capped numbers identical to uncapped.

## 8. Literature

- `docs/literature/web/beyond-passive-long-vol/source.md` — full source note (what the readable text says vs what is image-only, published numbers, cap rule).
- `docs/literature/web/beyond-passive-long-vol/page.md` — full readable article text as fetched 2026-10-27 (the five-rules chart and all figures are embedded images, not text; image URLs recorded in `source.md`).
- Full-page PDF: NOT obtainable in this session — headless Chromium (`/opt/meta-chromium/chrome --headless --print-to-pdf`) crashes in the sandbox (dbus errors, exit 2, no file produced). Capture via the live browser if a PDF is wanted.
