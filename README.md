# Tactical Asset Allocation Strategy Library

A backtest library of 587 tactical asset allocation strategy files (1,980 modes, Nov 24, 2026), each implemented
as an `Algo` subclass in the style of `algo.py`, run over shared price history and
ranked by risk-adjusted return.

**For AI agents:** See `docs/AGENT_PROCEDURES.md` for the complete procedural guide —
conventions, file standards, bug fix workflow, testing, and everything else you need
to work productively on this repo.

## HAA strategy family

The HAA implementations are catalogued in [the HAA family index](docs/specs/haa_family_index.md), including core HAA modes, leveraged execution overlays, RSST, Gated Triplet, and research-only variants. The index distinguishes canonical rules from proxy reconstructions and rejected experiments, and records the no-lookahead / real-history validation conventions.

## Layout

| Path | Contents |
|---|---|
| `strategy_*.py` | The strategy library — one file per strategy family |
| `algo.py`, `result.py` | `Algo` base class and `AlgoResult` container |
| `data/ensure_cache.py` | Cache registry: filename → builder script (see below) |
| `universe8.py` | Ticker universes and PIT membership helpers |
| `lazy_portfolios.py`, `strategy_lazy.py` | Static lazy-portfolio definitions (158 portfolios) and registry runner |
| `run_all_strategies.py` | Full-library runner — every strategy, every mode |
| `tools/generate_dashboard.py` | Builds the HTML dashboard from runner outputs |
| `data/` | Price caches, runner outputs (`final_summary_report.csv`, equity curves) |
| `docs/` | `PAPER_ALGORITHM_MAP.md` — paper→algorithm map with results-vs-source |
| `docs/literature/` | Per-source notes and reference material for the implementations |
| `docs/AGENT_PROCEDURES.md` | **Procedural guide for AI agents working on this repo** |
| `tests/` | Test suite (see below) |
| `research/` | One-off analysis scripts and validation harnesses |

## Quick start

**Python 3.12+ required** (see `requirements.txt`).

<details>
<summary>Installing Python 3.12+</summary>

```bash
# Ubuntu/Debian
sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt update && sudo apt install python3.12 python3.12-venv
# macOS
brew install python@3.12
# Any OS (via pyenv)
pyenv install 3.12 && pyenv local 3.12
```
</details>

```bash
# Clone (shallow clone is enough to build):
git clone --depth 1 https://github.com/maulinb/taa-strategy-library-public.git
cd taa-strategy-library-public

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt   # ~10-20 min; includes torch/xgboost (CPU)
pip install -r requirements-dev.txt  # ruff, pytest (for §7.6 pre-push checks)
python run_all_strategies.py   # full run: hours for 1,980 modes (2026-11-24; verify with tools/count_modes.py and update this number when it changes)
python run_all_strategies.py --strategy strategy_gem4  # single strategy: builds only its caches
python run_all_strategies.py --speed-run  # speed run: skips tax-lot stats (alias --no-taxes); omit for official baselines/reports (AGENT_PROCEDURES §6.6)
python run_all_strategies.py --no-plots  # skip dashboard PNGs (same as SKIP_PLOTS=1; results identical, ~1 s/mode faster); plots are on by default (AGENT_PROCEDURES §6.6a-b)
python tools/generate_dashboard.py   # rebuilds the HTML dashboard
```

**What to expect:** first run builds data caches from the network (Yahoo/FMP/FRED) — allow 1GB+ disk and be patient with rate limits; a single `--strategy` run typically takes minutes. If something stalls, see `docs/AGENT_PROCEDURES.md` §6 (testing) and §8 (data rules).

**Note:** `data/test_fixtures/multi_asset_daily_2020_2023.csv` covers only 9 ETFs (AGG BIL EFA GLD IEF IWM QQQ SHY SPY). Most strategies need real data — use `ensure_cache()` or `--strategy` to build it.

Or one-click: `./run.sh` (Mac/Linux) or `run.bat` (Windows).

Fresh runs build data caches from the `data/ensure_cache.py` registry
(Yahoo Finance, FRED, French data library, etc.). If the network is
unavailable, builders fail loudly — the runner never silently substitutes
stale or partial data.

## Data-cache convention

Regenerable data caches are LINKED, not just documented.
`data/ensure_cache.py` holds a one-line registry: cache filename → builder
script. A strategy calls `ensure_cache("x.csv")` at import; if the file is
missing/empty/unreadable the builder runs once (with a printed notice).
Caches with no builder script fail loudly naming the manual step — never
silently degrade.

## Fail-loudly policy

The runner records every strategy it could not execute, classified as
`legit` (helper module, no `Algo` subclass) or `unexpected` (import crash,
construction failure, runtime error, missing data, ...). Any `unexpected`
omission prints a `RUN COMPLETENESS` banner and exits non-zero **before**
`--rebuild-site`, so partial results are never published. A partial or
skip-heavy run does not count — fix the root cause and re-run.

`data/<run>_omitted.csv` lists every omission with its reason and
classification.

## Strategy conventions

- **Registry + Algo**: each strategy defines a module-level `*REGISTRY` dict
  (mode → config) and an `Algo` subclass with a `from_registry(mode)`
  classmethod. Ticker roles are per-algorithm, read from the registry config.
- **PIT membership**: stock-picking strategies use point-in-time index
  membership (`data/investable_universe.py`) — algos only trade what's
  actually in the index at each date.
- **Month-end signals** apply to the next period (no lookahead), unless the
  published strategy is explicitly daily.
- **No zero-filling through warmup**: strategies must not emit weights for
  periods without sufficient data.
- **Docstrings**: every strategy file carries the 7-section documentation
  standard (see `CONTRIBUTING.md`). Stale docs are worse than no docs.
- Sharpe here is `CAGR / volatility` with no risk-free subtraction (0% cash),
  unless a file states otherwise.

## Test suite

```bash
python tests/test_smoke.py        # every strategy imports + constructs
python tests/test_import_gate.py  # full-deps import check, no network
python tests/test_tier2_smoke.py  # builder registry validation
python tests/test_registry.py     # cache registry resolves
python tests/test_docs.py         # 7-section docstring coverage
```

CI (`.github/workflows/ci.yml`) runs syntax, secret-scan, dependency audit,
tier-2, import gate, unit tests, and smoke tests on every push. The weekly
full-library run (`.github/workflows/scheduled.yml`) executes all modes.

## Omitted from the full run

`data/<run>_omitted.csv` lists strategies the runner could not execute and
why, with `kind=legit|unexpected`. Legitimate omits are helper modules with
no `Algo` subclass. Every unexpected omit fails the run (see Fail-loudly
policy above). See `docs/PAPER_ALGORITHM_MAP.md` for per-strategy validation
against published numbers.


## API keys (environment variables)

No credentials are stored in this repository. Supply your own:

| Variable | Used by | Notes |
|---|---|---|
| `FMP_API_KEY` | none of the bundled code reads it for fetching | Not needed to run: all caches (including FMP-derived ones) are bundled in `data/`. Only relevant if you write your own refresh code: `export FMP_API_KEY=your_key`. |

## Running offline (default)

All data needed to run is bundled in `data/`. The code defaults to `TAA_OFFLINE=1`: no network access and no cache rebuilds.
Set `TAA_OFFLINE=0` to allow downloads.
