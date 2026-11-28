# Repository Health Check — October 14, 2026

## Step 1: Open Commits Sweep

### Uncommitted Changes
- **3 deleted files** at repo root (staged as ` D`):
  - `Liu_Paper_MomentumStrategies.pdf` → moved to docs/literature/
  - `ijfs-06-00015.pdf` → moved to docs/literature/
  - `ssrn-4955388.pdf` → moved to docs/literature/
  - **Action needed:** `git add -A` to stage the deletions + `git commit`

- **42 untracked data files** NOT covered by .gitignore:
  - `data/bulla_ms_phigh_*.parquet` (2 files)
  - `data/earnrev_revision.parquet`
  - `data/equity_curves.*.parquet` (19 batch/diag files)
  - `data/fcfaristocrats_pit.parquet`, `data/fundamentals_ttm_pit.parquet`
  - `data/french_*.parquet` (3 files)
  - **Assessment:** These are regenerable caches/intermediate outputs. The .gitignore
    covers `data/equity_curves.parquet` but not the `.batchN` variants. Recommend
    adding `data/equity_curves.*.parquet`, `data/bulla_*.parquet`,
    `data/earnrev_*.parquet`, `data/fcfaristocrats_*.parquet`,
    `data/fundamentals_ttm_*.parquet` to .gitignore.

- **Untracked docs/literature/ PDFs** (should be committed):
  - 13 files from Oct 14 user uploads + paper builder
  - 18 files in docs/literature/priority/ (article extractions)
  - **Action needed:** `git add docs/literature/` + commit

- **Untracked research/ files** (should be committed):
  - Multiple research/*.md and *.csv from Oct 12-14 work
  - **Action needed:** Review and commit

### Unpushed Commits
- None. `git log origin/main..HEAD` is empty — all commits are pushed.

### Branch State
- Multiple feature branches exist (audit-lookahead-20261013, gh-hunt-*, etc.)
- These appear to be merged or abandoned. No action needed unless cleanup desired.

---

## Step 2: Literature Cross-Reference

Full report: [research/literature_crossref_20261014.md](research/literature_crossref_20261014.md)

- **143 PDFs** in docs/literature/ (125 root + 18 priority/)
- **940 rows** in paper_algorithm_map.csv (682 unique titles)
- **60 strategy files** have no paper map entry (list in crossref report)
- **5 papers** confirmed missing from user hunt list:
  1. Elm Market Navigator (White & Haghani 2025)
  2. Vrba "Improving on Buy and Hold" (2010 original)
  3. Newfound Diversified GEM (Hoffstein 2019)
  4. Tresidder Optimum3 (real rules)
  5. Virag momentum balancing

---

## Step 3: Algorithm Review

Scanned all 513 strategy_*.py files.

### Missing MODE_REGISTRY (16 files)
strategy_aca.py, strategy_carlsonadapt6040.py, strategy_carlsonvanguard.py,
strategy_daa3.py, strategy_dga.py, strategy_faa2.py, strategy_gpm.py,
strategy_gpmv.py, strategy_gtt.py, strategy_ivy.py (+ 6 more)

**Note:** Some may be intentional (base classes, utilities). Needs manual review.

### Missing Docstring Sections (4 files)
- strategy_lethalcombo.py: missing MAINTENANCE NOTE
- strategy_tco.py: missing MAINTENANCE NOTE
- strategy_tlh_stock.py: missing DRAWDOWN ANATOMY, WHERE TO FIND RESULTS, MAINTENANCE NOTE
- strategy_vixbackreentry.py: missing WHERE TO FIND RESULTS, MAINTENANCE NOTE

### pd.DataFrame(0.0) Patterns (426 files)
**IMPORTANT NUANCE:** The zero-allocation bug (fixed Oct 14 in 20 files) was specific
to allocation DataFrames (`B`) in `_compute_monthly_weights` that get forward-filled.
The 426 files with `pd.DataFrame(0.0)` include many legitimate uses:
- Signal matrices (correct to init at 0)
- Return accumulators
- Intermediate calculations

**Do NOT blindly convert all 426.** Each needs individual review to determine if it's
an allocation DataFrame subject to the ffill pattern. The 20 already fixed were the
confirmed cases from the Oct 9 audit.

### Syntax Errors
- **0**. All 513 files parse cleanly.

### Import Errors
- **0** in clean-clone test (see Step 4).

---

## Step 4: Clean Repo Flow Test

- Cloned repo to /tmp/taa-clean-test (removed after test due to /tmp space)
- **513/513 strategy files import without errors**
- Tested 10 files (5 random + 5 key strategies): all passed
- **Result: PASS**

---

## Recommended Actions (for parent agent / user approval)

1. **Commit open changes:**
   - `git add -A` (stages PDF moves + new literature PDFs + research files)
   - `git commit -m "Add Oct 14 literature PDFs and research reports"`

2. **Update .gitignore** (needs user approval per git policy):
   - Add `data/equity_curves.*.parquet`
   - Add `data/bulla_*.parquet`
   - Add `data/earnrev_*.parquet`
   - Add `data/fcfaristocrats_*.parquet`
   - Add `data/fundamentals_ttm_*.parquet`

3. **Paper map gaps:** Add 60 missing strategy files to paper_algorithm_map.csv,
   prioritizing the 8 OLPS files that have validated results.

4. **Docstring fixes:** Add missing sections to 4 files (minor).

5. **MODE_REGISTRY:** Review 16 files missing the registry (may be intentional).

6. **DO NOT** mass-convert pd.DataFrame(0.0) → np.nan. The 20 confirmed cases are
   fixed. Others need case-by-case review.
