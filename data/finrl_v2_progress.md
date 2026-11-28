# FinRL v2 follow-up — progress note (Oct 11, 2026)

Re-dispatch after a runtime restart killed the previous attempt mid-batch-2a.

## What the previous attempt completed
- **sweepA** (hard folds 2020+2022, seed 11) — turnover-penalty ladder + dSharpe:
  | config | CAGR | Sharpe | MaxDD | TO/yr |
  |---|---|---|---|---|
  | cool_to0 (pen 0) | 5.95% | 0.49 | −25.3% | 3.7x |
  | cool_to2 (pen 2) | 6.47% | 0.53 | −24.5% | 3.6x |
  | cool_to5 (pen 5) | 6.95% | 0.58 | −24.2% | 3.5x |
  | **cool_todd (pen 2 + dd-pen 0.2)** | **9.28%** | **0.69** | **−20.3%** | 3.7x |
  | cool_dsh (dSharpe reward) | 5.87% | 0.50 | −27.0% | 3.6x |
  → winner: cool_todd. dSharpe reward shaping HURT vs raw return + penalties.
- **finalB seed 11** folds 2019–2026 trained. BUT the completion script re-ran
  folds 2021–2026 with --tag finalB and main() overwrites the stitched parquet
  per run, so `finrl_phase2v2_finalB_cool_todd_s11.parquet` only had 2021–2026
  (the 7.61%/0.70 numbers in the old log are 2021–2026-only, diluted by 2 cash
  years in backtest_weights). FIXED: re-stitched over all 8 folds from the
  ablation rollout (byte-identical weights on common weeks). TRUE s11:
  **11.04% CAGR / 0.89 Sharpe / −20.23% MaxDD / 9.2x TO/yr** (2019–2026, 2bps net).
- **Gate ablation v1** (baseline models, test-time only): off 13.68%/0.80,
  g99_halve 13.17%/0.85, g90_halve 11.91%/0.86, g90_cool 11.34%/0.81.
- **Gate ablation v2** (cool_todd s11 models, test-time only, NEW):
  ref_cool 11.04%/0.89/engaged 16% | off 13.21%/0.90/0% |
  vix_cool 7.02%/0.63/engaged 23% | dd_cool 2.81%/0.33/engaged 49% (over-fires).
  Train/test mismatch caveat — directional only.

## Code changes (this round; all under data/, untracked files)
- `data/finrl_portfolio_env.py`: + `turbulence_mode="vix_cool"` (weekly-VIX
  series + cooldown hysteresis), `"dd_cool"` (portfolio-dd > dd_trigger →
  defensive `turbulence_cooldown` weeks), `reward_mode="dsortino"`
  (differential Sortino, downside 2nd moment; NaN-safe denom).
- `data/train_finrl_phase2_v2.py`: + CONFIGS vix_todd / dd_todd / dsor_todd
  (+ gate_series plumbing, weekly VIX loader), fixed test-rollout to use the
  per-config series (was unconditionally recomputing Mahalanobis — would have
  broken vix/dd configs), model zips now include config name
  (phase2v2_<tag>_<cfg>_s<seed>_<Y>.zip — fixes silent overwrite across
  configs sharing a tag), + CountEnv gate-engagement logging per fold.
- `data/eval_gate_ablation_v2.py`, `data/analyze_finrl_final.py` (final
  verdict script), `data/run_finrl_v2_remaining.sh` (queue driver).

## In flight (background proc_caa37067134a, ~10h total, started ~20:25 PDT Oct 10)
1. Batch 2a: cool_todd s42 folds 2019–2026 (old module code — old model names)
2. Batch 2b: cool_todd s123 folds 2019–2026 (new code — config in model names)
3. sweepB: orig / cool_todd5 / off_todd on 2020,2022 s11
   (previous driver had invalid config name "todd5" — fixed to cool_todd5)
4. sweepC: vix_todd / dd_todd / dsor_todd on 2020,2022 s11 (retrained WITH gates)

## When the queue finishes
Run `~/workspace/finrl_venv/bin/python data/analyze_finrl_final.py` → writes
`data/finrl_phase2v2_finalB_metrics.csv`, prints success-bar verdict:
Sharpe > mom_top3 (0.72) AND > haa_simple (0.54) per seed, MaxDD within 5pp
of 60/40 (−20.8% → ≥ −25.8%), net of 2bps costs.

## Success-bar status (known so far)
- s11 cool_todd PASSES alone (0.89 Sharpe, −20.2% MaxDD). Seeds 42/123 pending.
- If mean Sharpe clears 0.72 with tight spread → genuine positive.
  Otherwise → documented negative.

## Completion (Oct 11, ~07:15 PDT)
- s123 fold 2026 trained; full 8-fold stitch via new `--skip_train` flag
  (rollout-only from existing zips — no retraining; added to
  train_finrl_phase2_v2.py, uncommitted).
- sweepB + sweepC complete. Final analysis run:
  `data/finrl_phase2v2_finalB_metrics.csv` written.
- Verdict: OVERALL FAIL — s123 fails MaxDD bar (−27.94% vs ≥−25.76%).
  Mean Sharpe 0.87±0.10 clears 0.72 on all seeds; binding constraint is
  drawdown on one seed. off_todd (gate off + penalties) best on hard folds
  (0.80); retrained VIX/dd gates hurt (over-engage 68%/45%).
