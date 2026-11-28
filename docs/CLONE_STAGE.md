# Clone-Stage Verification Log

**Purpose:** record of the from-scratch new-start verification (Oct 16, 2026).
A fresh agent clones the repo, follows `docs/AGENT_PROCEDURES.md` (§6.4b, §6.5, §7.6),
runs `tools/ci_local.sh`, and reports friction. Each recommended change is logged
with its disposition so we converge instead of looping.

**Method:** interactive — the clone reports each issue as found; the fix is applied
to the repo; the clone verifies the fix from a new-start perspective before moving on.

---

## Recommendations

| # | Clone's recommendation | Disposition | Commit |
|---|---|---|---|
| 2 | §6.5 setup: pip fails with "No space left on device" because /tmp is a 512MB tmpfs and pip unpacks torch/xgboost wheels there. Add `mkdir -p ~/.tmp-pip && TMPDIR=~/.tmp-pip` to the setup block. | **Accepted** (+ also fixed the same block's `python3.11` binary, which doesn't exist on this box, and corrected "do not use 3.12" — 3.12 works, verified; matches `ci_local.sh`). | pending |
| 1 | _(Original agent completed before its Issue #1 report arrived; replacement agent respawned to continue verification.)_ | — | — |
