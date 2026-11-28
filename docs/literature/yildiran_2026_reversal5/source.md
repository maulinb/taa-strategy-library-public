# Source — Reversal5 (Yildiran, 28 October 2026)

- **Note:** https://cenk-yildiran.com/writing/post-5/ (read 2026-11-08).
- **PDF:** SSRN 7636019 downloaded Nov 11, 2026 via live browser (signed out, no payment) — yildiran-2026-reversal5.pdf, 64 pages, Working Paper October 2026. Duplicate check: not a parameter variant of strategy_streversal.py. The trend filter, ATR stop, and cash ledger are a different engine.
- **Paper:** Cenk Ufuk Yildiran, SSRN 7636019.
- **Universe in the note:** a frozen 399-name reconstructed mid-cap list, not point-in-time S&P 400 membership. The list is a separate CSV, not printed in the article, and it is not in this repo. Yahoo OHLCV, auto_adjust=False, 2021-09-13 to 2026-09-10. MDY is the benchmark. First signal 2022-07-29.
- **Rule:** last ISO-week session. Eligible if close>=10, 20-day dollar ADV>=5e6, close above a rising 200-day SMA, 5-day return negative, ATR14/close<=10%. Bottom decile of 5-day return minus MDY. Next open, 5bp slippage, at most two names, ATR stop clipped to 4-8%, 5% trail armed at +7.5%, five-session time exit, $5,000 account, $2,500 per name, $125 planned risk, whole shares, $1 commission.
- **Published final +7.5% ledger:** 368 trades, total return +70.5363%, CAGR 11.2874%, max DD -18.1064%, profit factor 1.2543, ending equity $8,526.81. No Sharpe is reported. 2025 year-reset -11.3003%. Common window +6.2405% versus raw MDY +15.6469%. The note says the confirmation period was inspected before the 7.5% trigger was chosen.
- **This repo has no S&P 400 PIT file.** The build is an S&P 500 PIT adaptation of the ledger, labeled as such.
