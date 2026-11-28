#!/bin/bash
# FinRL v2 completion driver: runs remaining folds sequentially in priority order.
# Batch 1: finalB seed 11 remaining folds (2021-2026) with cool_todd
# Batch 2: finalB seeds 42, 123 all folds (2019-2026) with cool_todd
# Batch 3: sweepB gate/config comparison on hard folds (2020, 2022): orig, todd5, off_todd
PY=~/workspace/finrl_venv/bin/python
cd ~/workspace/taa-repo/data || exit 1
echo "=== Batch 1: cool_todd s11 folds 2021-2026 ==="
$PY train_finrl_phase2_v2.py --configs cool_todd --folds 2021,2022,2023,2024,2025,2026 --seeds 11 --tag finalB
echo "=== Batch 2a: cool_todd s42 folds 2019-2026 ==="
$PY train_finrl_phase2_v2.py --configs cool_todd --folds 2019,2020,2021,2022,2023,2024,2025,2026 --seeds 42 --tag finalB
echo "=== Batch 2b: cool_todd s123 folds 2019-2026 ==="
$PY train_finrl_phase2_v2.py --configs cool_todd --folds 2019,2020,2021,2022,2023,2024,2025,2026 --seeds 123 --tag finalB
echo "=== Batch 3: sweepB orig/todd5/off_todd on 2020,2022 s11 ==="
$PY train_finrl_phase2_v2.py --configs orig,todd5,off_todd --folds 2020,2022 --seeds 11 --tag sweepB
echo "=== ALL DONE ==="
