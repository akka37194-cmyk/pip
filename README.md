# PipPilot - AI trading co-pilot for a FundingPips challenge

PipPilot reads charts, tests a big library of strategies, scans world news linked to the market you trade, applies your
FundingPips limits, and gives you a daily brief with entry, stop loss, take profits, lot size and "what if...?" scenarios.
A "Shark Tank" panel (Claude, acting as a 15-year macro + risk + company/accounts expert) grills every trade idea, then a
red-team pass tries to break it.

**It does NOT place trades.** FundingPips' help centre allows third-party EAs only as trade/risk managers; any other EA or bot is
not allowed. PipPilot gives you an exact order ticket and you place it yourself. Rules change, so confirm on your dashboard and
ask FundingPips support whether AI-assisted analysis is fine for your account type.

## Quick start
```
pip install -r requirements.txt
python tracker.py init --firm fp_2step_std_p1 --balance 10000     # your real account
python research.py --tfs 1h 4h                                      # builds the strategy book (1-2 min)
python daily.py                                                     # writes reports/latest.html
python app.py                                                       # or use the local app (opens your browser)
```
Or just run `start.sh` (Mac/Linux) / `start.bat` (Windows). Test offline anytime: `python daily.py --demo`.

For the Claude AI panel and chat: `export ANTHROPIC_API_KEY=sk-ant-...` (Windows: `setx ANTHROPIC_API_KEY ...`), then `python daily.py --ai`.
Add `--research` to let Claude use web search for fresh facts, `--notes "my own view"` to feed your opinion.

## What each part does
| File | Job |
|---|---|
| `strategies_lib.py` | 21 strategy families (EMA cross/pullback, RSI, Bollinger, Donchian, MACD, SuperTrend, stochastic, Keltner, candle patterns, inside bar, Asian-range break, ADX, z-score, momentum, Heikin-Ashi, Ichimoku, Fibonacci, liquidity sweep) with parameter grids |
| `research.py` | Backtests every variant x exit setting (ATR stop, reward:risk, hold time). `--full` tests ~24k variants per market (over 500k across 6 markets x 4 timeframes). Keeps only strategies profitable on data they were NOT tuned on |
| `candles.py` | How candles work: anatomy + 17 patterns, plain-English read of the latest candle |
| `countries.py` / `news.py` | 151 countries; for each market, a link weight and the reason (e.g. for Nifty: US Fed/FII flows, China, Saudi/UAE/Russia crude...). Pulls Google News headlines, tags themes, ranks which countries matter now |
| `planner.py` | Merges trend-pullback setup + strategy votes + candles + news into a 0-100 confluence score (each part shown) and a TAKE / WAIT / SKIP verdict |
| `risk.py` / `tracker.py` | FundingPips limits (static or trailing), 0.5% risk per trade cut automatically near limits, daily progress tracking |
| `shark_tank.py` | The AI panel: questions, answers, scenarios, red-team; offline rule-based fallback |
| `daily.py` / `report.py` | The daily brief (HTML, light/dark, mobile friendly) |
| `app.py` | Local dashboard: run, read, log trades, chat with the AI; password-protected phone mode |
| `android/` | Android app shell (WebView) + `.github/workflows/build-apk.yml` that builds the APK on GitHub |

Read `LEARN.md` for how candles, timeframes, stop loss, take profit and P&L work.

## Daily routine (updates every day)
Schedule `python daily.py --ai` each morning (and `python research.py` weekly).
- Mac/Linux: `crontab -e` -> `30 7 * * 1-5 cd /path/to/pippilot && python3 daily.py --ai`
- Windows: Task Scheduler -> Create Basic Task -> Daily -> Action: `python daily.py --ai`, "Start in": the PipPilot folder.
After each trade: `python tracker.py log --symbol EURUSD --pnl -48.5` (or use the app) so the daily/max-loss meters stay exact.

## Use it on your phone
**A. Phone mode (browser).** On the computer that runs PipPilot, double-click `start_phone.bat` (Windows) or run `./start_phone.sh` (Mac/Linux).
Choose a password. It prints an address like `http://192.168.1.5:5055`. On your phone (same Wi-Fi) open it in Chrome, log in
(username `pippilot`, your password), then menu -> **Add to Home screen**. On Windows, allow Python through the firewall for *Private* networks.
Away from home? Use a VPN such as Tailscale on both devices - do NOT port-forward PipPilot to the internet.

**B. Android app (APK) built by GitHub.**
1. Create a GitHub repo and push this folder (`git remote add origin <url>` then `git push -u origin main`).
2. On GitHub open the **Actions** tab -> **Build Android APK** -> it runs automatically on push (or click *Run workflow*). Takes ~5 minutes.
3. Open the finished run -> **Artifacts** -> download `PipPilot-apk` -> unzip -> `app-debug.apk`.
4. Copy it to your phone and install (allow "Install unknown apps" for your file manager/browser).
5. Open the app, enter the address from phone mode and your password. Menu -> *Change server* edits them later.
The APK is only a window onto PipPilot running on your computer, so keep that computer on. The Android project is in `android/`
and has not been test-built by its author - if the GitHub build fails, open the failed step and send the error to Claude.

## Set your rules (important)
`config.py` has FundingPips presets compiled from public pages (Nov 2026). They change often. Check profit target, daily loss,
max loss (static vs trailing), minimum days, news and weekend rules on YOUR dashboard and edit the preset. Set
`PLATFORM_UTC_OFFSET_H` to your platform's server time (daily loss resets at its midnight). Verify `SPECS` in `risk.py` (pip values)
against your broker's contract specs.

## Honest limits
- "500,000 strategies" = ~21 families x parameter grids x exit settings x markets x timeframes. With that many variants, some look
  great by luck. PipPilot's out-of-sample filter reduces this but cannot remove it. Always demo-trade a strategy before risking a challenge fee.
- Backtests assume costs/slippage from rough spread estimates and that stop is hit first when stop and target share a candle.
- Yahoo data is delayed; news comes from public RSS feeds; the economic calendar is an unofficial feed. Any of them can fail -
  the brief says so and tells you to check manually.
- Nothing here predicts the future or guarantees passing a challenge. Analysis support, not financial advice.

## Push to GitHub
```
git remote add origin https://github.com/<you>/pippilot.git
git push -u origin main
```
`state.json`, reports and API keys are in `.gitignore`. Never commit your API key.
