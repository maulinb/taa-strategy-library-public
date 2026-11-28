## What this PR does

<!-- One paragraph: what changes and why it matters. -->

## Linked issues

<!-- e.g. Fixes #42. Every PR must link at least one issue. -->

## Fix provenance

<!-- Where this fix came from and why it is the right fix. All fields required for bot-authored PRs. -->

- **Source branch/commit:** <!-- e.g. fix-exit1 @ 4fa15fd, or "original work on this branch" -->
- **Pulled from:** <!-- If this brings in someone else's fix: who wrote it, where (branch/PR/commit), and why we agree with it. If original work: "original". -->
- **Why this fix:** <!-- Root cause in one or two sentences. Link the paper section if it's a paper-vs-code dispute. -->
- **Why not the alternatives:** <!-- What else was considered and rejected, briefly. -->

## Test evidence

<!-- What was run to prove this works. Paste the key numbers. -->

- [ ] `python3 -m compileall` / import gate passes
- [ ] Strategy runs to completion: `python3 run_all_strategies.py --strategy <name>`
- [ ] Before/after numbers: <!-- CAGR, Sharpe, start date before → after -->

## Result-change disclosure

<!-- Did any backtest numbers change? If yes: which strategies, by how much, and why the change is correct. Result-changing PRs need explicit review — do not merge on your own. -->

- [ ] No backtest results changed
- [ ] Results changed (details above) — needs review

## Pre-merge checklist

- [ ] §7.6 pre-push checks done (git diff --check, conflict-marker grep, Ruff, syntax, import gate)
- [ ] No deletions without Maulin's explicit approval (§7.2)
- [ ] Only intended paths staged (no `git add -A`)
- [ ] Docstrings updated if logic/thresholds/universe/rebalance/data changed
- [ ] CI is green on this PR
