# Trading basics PipPilot uses

## How a candle works
Each candle is one time period (1 hour, 4 hours, 1 day...). It records four prices: **open, high, low, close**.
- **Body** = open to close. Green/bullish = closed higher than it opened (buyers won). Red/bearish = closed lower (sellers won).
- **Wicks** = the thin lines. The upper wick is how high price went before sellers pushed it back; the lower wick is how low it went before buyers pushed it back.
- **Big body, small wicks** = strong conviction. **Tiny body** = indecision (doji). **Long wick** = rejection of that price.

### Patterns PipPilot detects
| Pattern | Meaning |
|---|---|
| Hammer / bullish pin bar | Long lower wick: sellers pushed down, buyers rejected it. Bullish after a fall |
| Shooting star / bearish pin bar | Long upper wick: buyers rejected. Bearish after a rise |
| Bullish / bearish engulfing | A candle whose body swallows the previous one: momentum shift |
| Morning / evening star | Three-candle turn: big move, pause, big move the other way |
| Harami | Small candle inside the previous big one: the move is losing steam |
| Tweezer top / bottom | Two candles stopping at the same high/low |
| Three white soldiers / black crows | Three strong candles in a row: sustained push |
| Inside bar | Range inside the previous candle: coiling before a breakout |
| Doji, marubozu | Indecision / no-wick conviction candle |
A pattern alone is weak. PipPilot uses them only together with trend and levels.

## Timeframes
- **15m**: noisy, more trades, higher costs. **1h**: the daily working timeframe. **4h**: trend direction. **1d**: big picture.
- Rule of thumb: decide direction on a higher timeframe (4h), time the entry on a lower one (1h).
- FundingPips prohibits HFT/tick scalping, so PipPilot targets 15m-1D ideas held for hours to days.

## Entry, stop loss, take profit
- **Entry**: where you open. **Stop loss (SL)**: the price where your idea is proven wrong; you exit with a small, planned loss.
  PipPilot places it using ATR (average candle range) so it adapts to volatility.
- **Take profit (TP)**: where you bank the gain. TP1/TP2/TP3 = 1x/2x/3x your risk.
- **R** = the amount you risk. A trade that makes twice your risk is +2R; a stopped-out trade is -1R.
- **Win rate vs reward:risk**: at 1:2, you break even with only ~34% winners (before costs). At 1:1 you need 50%+.

## Profit and loss maths
- **Pip**: 0.0001 on most pairs (0.01 on JPY pairs, 0.1 for gold in PipPilot's convention).
- **Lot size** = money you risk / (stop distance in pips x value of 1 pip per lot).
  Example: risk $50, stop 20 pips, EURUSD pip value $10 per lot -> 50 / (20 x 10) = 0.25 lots.
- **P&L** = pips gained x pip value x lots. Stop hit: -20 pips x $10 x 0.25 = -$50. TP2 (40 pips): +$100.
- **Costs**: spread and slippage eat into every trade; PipPilot's backtests subtract an estimate.

## Prop-firm limits (FundingPips style)
- **Daily loss limit**: your equity must not fall more than X% below the day's starting balance/equity (including open trades).
- **Max loss**: equity must not fall below start balance minus Y% (static) - or, on trailing accounts, below a floor that follows your highest equity
  and locks once you are far enough ahead. Breach = account over.
- PipPilot stops at 40% of your daily limit (or 2%) and risks at most half of the room left, so a bad day cannot end the challenge.

## Why news matters
Central-bank decisions, inflation, jobs data and wars move prices in seconds. Spreads widen and stops can slip. PipPilot lists high-impact events,
blocks entries around them, and shows which countries' headlines link most strongly to the market you trade (e.g. for the Nifty: US Fed and FII flows,
China, and crude-oil producers like Saudi Arabia, the UAE and Russia).

## Scenario thinking ("what if price rises?")
For every trade the brief spells out: what if price runs to TP3, stalls after TP1, chops sideways, hits the stop, or gaps on a news shock -
with the exact dollar result and what you would do. Decide your reaction BEFORE you enter.
