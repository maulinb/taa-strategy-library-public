#!/bin/bash
# FinRL v2 remaining queue (re-dispatch after runtime restart killed batch 2a).
# NOTE (Oct 11): the earlier "finalB s11" weights parquet only contained folds
# 2021-2026 because the completion script re-ran those folds with --tag finalB
# and main() overwrites the stitched parquet per run. The 2019/2020 fold
# models still existed, so s11 was re-stitched over all 8 folds from
# eval_gate_ablation_v2.py's ref_cool rollout (verified byte-identical weights
# on common weeks vs the original rollout). True full-window cool_todd s11:
# 11.04% CAGR / 0.89 Sharpe / -20.23% MaxDD / 9.2x TO/yr.
#
# Batch 2a/2b: cool_todd multi-seed full folds (2019-2026)
# Batch 3 (sweepB): orig / cool_todd5 / off_todd on hard folds 2020,2022
#   (fixes the previous driver's invalid config name "todd5")
# Batch 4 (sweepC): vix_todd / dd_todd / dsor_todd on hard folds 2020,2022
#   (retrained WITH the new gates / Sortino reward -- train/test consistent)
PY=~/workspace/finrl_venv/bin/python
cd ~/workspace/taa-repo/data || exit 1
LOG=finrl_v2_remaining.log
echo "=== Batch 2a: cool_todd s42 folds 2019-2026 ===" | tee -a $LOG
$PY train_finrl_phase2_v2.py --configs cool_todd --folds 2019,2020,2021,2022,2023,2024,2025,2026 --seeds 42 --tag finalB 2>&1 | tee -a $LOG
echo "=== Batch 2b: cool_todd s123 folds 2019-2026 ===" | tee -a $LOG
$PY train_finrl_phase2_v2.py --configs cool_todd --folds 2019,2020,2021,2022,2023,2024,2025,2026 --seeds 123 --tag finalB 2>&1 | tee -a $LOG
echo "=== Batch 3 (sweepB): orig,cool_todd5,off_todd on 2020,2022 s11 ===" | tee -a $LOG
$PY train_finrl_phase2_v2.py --configs orig,cool_todd5,off_todd --folds 2020,2022 --seeds 11 --tag sweepB 2>&1 | tee -a $LOG
echo "=== Batch 4 (sweepC): vix_todd,dd_todd,dsor_todd on 2020,2022 s11 ===" | tee -a $LOG
$PY train_finrl_phase2_v2.py --configs vix_todd,dd_todd,dsor_todd --folds 2020,2022 --seeds 11 --tag sweepC 2>&1 | tee -a $LOG
echo "=== ALL DONE ===" | tee -a $LOG
