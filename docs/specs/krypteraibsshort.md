# Algorithm Strat: Kryptera IBS Short FXI — "The Short That Almost Broke Me" (krypteraibsshort)

Source: Kryptera, Medium, 2026-10-23, "The Short That Almost Broke Me".
Literature: `docs/literature/web/kryptera-ibsshort-fxi/` (source.md + retrieved lead text; NO full-page PDF — Medium member-only).
Build: `research/sandbox/sandbox_strategy_krypteraibsshort.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict MIXED — all three published claims confirm (lost to B&H on CAGR, tied on Sharpe, strategy MaxDD −53.25% vs published "54%"), but the system spends 45% of days short with borrow costs unmodeled. Promotion NOT recommended as a standalone strategy.

## Data

- `data/scoutd_oct2026_daily.parquet` via `ensure_cache` (FXI daily adjusted OHLC 2004-10-08–2026-10-27, yfinance).

## Signals (daily; signal at close t, execution at next open — NOT month-end)

- Internal Bar Strength (IBS) = (close − low) / (high − low) on daily adjusted prices.
- Entry: IBS > 0.90 (short at next open).
- Cover: at the open after the first close with IBS ≤ 0.25.
- Single position; signals ignored while short.
- Costs: 3bp per fill (fees + slippage; author's house convention, labeled). Borrow costs NOT modeled (labeled D2).
- Threshold sensitivity modes: 0.80 and 0.95 (same 0.25 cover).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Cover |
|---|---|---|
| `kryptera_ibsshort_090` | Short FXI at IBS > 0.90 | Open after first close with IBS ≤ 0.25 |
| `kryptera_ibsshort_080` | Short FXI at IBS > 0.80 | Same |
| `kryptera_ibsshort_095` | Short FXI at IBS > 0.95 | Same |

## Portfolio construction

- −100% FXI while short, cash otherwise. One position at a time.

## Validation (2026-10-27, FXI 2004-10-08–2026-10-27, daily, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Trades / Win / Avg trade / Avg hold / PF / Invested |
|---|---|---|
| kryptera_ibsshort_090 | 4.24% / 0.321 / −53.25% | 498 / 55.0% / +0.23% / 5.1d / 1.23 / 45.4% |
| kryptera_ibsshort_080 | −0.65% / 0.077 / −67.58% | 707 / 53.5% / +0.03% / 5.2d / 1.03 / 66.2% |
| kryptera_ibsshort_095 | 2.76% / 0.264 / −46.16% | 308 / 55.2% / +0.24% / 5.1d / 1.25 / 28.2% |
| B&H FXI (same window) | 4.96% / 0.311 / −72.68% | — / — / — / — / — / 100% |

Published: "lost to buy & hold, tied on Sharpe, survived a 54% drawdown" (subtitle only — no table retrievable). Ours: CAGR 4.24% < B&H 4.96% (lost ✓); Sharpe 0.321 vs B&H 0.311 (tied ✓); strategy MaxDD −53.25% vs published "54%" (match within 0.75pp ✓ — the 54% figure is the strategy's own worst drawdown). The near-exact MaxDD match corroborates the next-open execution reading. Threshold sweep: 0.90 is the best CAGR and near-best Sharpe of the sweep — the author's pick is not cherry-picked upward; 0.80 is ruinous (−0.65%). Worst drawdown is a 2.4-year bleed through the 2005–2007 FXI bull run (peak 2005-05-25 → trough 2007-10-17 → recovered 2008-10-02). Distinct from sandbox_strategy_ibsmeanrev.py (long-side QQQ IBS mean reversion) and sandbox_strategy_krypteradip.py (long-side SPY dip-buy).
