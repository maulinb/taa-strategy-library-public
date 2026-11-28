# Short-Term Moving Average Distance — source record

- **Paper page:** https://rpc.cfainstitute.org/research/financial-analysts-journal/2025/short-term-moving-average-distance
- **DOI:** 10.1080/0015198X.2025.2533099
- **Authors:** Kuan-Cheng Ko, Yanzhi Wang, Nien-Tzu Yang
- **Journal:** Financial Analysts Journal 81(4), Q4 2025; online 2025-08-06
- **Captured:** 2026-10-19
- **Access:** PAYWALLED — CFA Institute premium-member content. Full text NOT read.
- **Freely-available summary:** https://the-wealth-expedition.beehiiv.com/p/when-a-stock-jumps-or-plummets-do-you-buy-sell-or-hold (captured 2026-10-19)

## What the abstract claims (verbatim, public)

- New predictor: "short-term moving-average distance (SMAD)" = "the distance
  between the end-of-month price and past-10-day moving average".
- Motivated by recency bias and the belief-adjustment model.
- "Investors tend to overreact to the information embedded in SMAD when
  extreme short-term prices are more salient, leading to a negative return
  predictability. Our empirical results confirm this prediction."
- Salience theory confirmed as the explanation of the SMAD premium.
- "SMAD is effective in predicting the return premia of the mispricing
  anomalies."

## What the practitioner summary adds (not the paper; assumptions labeled)

- SMAD = end-of-month close / 10-day moving average (ratio).
- Contextualized against the stock's own past-year SMAD values: "If today's
  end-of-month SMAD is outside its typical range... it has often preceded a
  short-term reversal."
- High SMAD (price way above average) often preceded POOR near-future
  performance (negative predictability / contrarian sign).

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_smad.py
  - smad_ls: contrarian deciles (long low-SMAD / short high-SMAD), 0.5/0.5
    gross, monthly, S&P 500 PIT
  - smad_longonly: low-SMAD decile long only
  - Sort key = percentile of month-end SMAD within the stock's own
    trailing-12-month month-end SMAD distribution (labeled assumptions
    A1-A4 in the file docstring — the abstract does not pin down the
    contextualization or the portfolio construction)
- Validation: run_validation() — (a) sign test on the low-minus-high
  spread; (b) INCREMENTALITY TEST vs strategy_streversal.py monthly_ls
  (regress SMAD spread on streversal spread; REJECT if no incremental
  alpha). No published numbers to validate against (abstract gives none).

## Why the literature folder entry exists with no PDF of the paper

FAJ is paywalled; paper-page.pdf is a labeled text capture of the public
abstract page + capture note, per the web-literature convention for
paywalled sources. If the full text is ever obtained, the A1-A4
assumptions must be re-checked against it (especially whether the sort
is on contextualized vs raw SMAD).
