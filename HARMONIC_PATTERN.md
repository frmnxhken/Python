Fibonacci Retracement and Harmonic Patterns: Specification for Trading Agents

I'm assuming "agents" means an automated or AI trading agent that must apply these methods with fixed rules. Everything below is written to be unambiguous and machine-checkable, because the main problem with both methods is that humans apply them subjectively.

Part 1: Fibonacci Retracement
1.1 Definitions

For a swing from point S (start) to point E (end):

range = |E - S|
Retracement level (price pulls back against the move): level(r) = E - direction × range × r
direction = +1 for an up-swing, -1 for a down-swing
Extension level (price continues past E): level(x) = S + direction × range × x

Standard retracement ratios: 0.236, 0.382, 0.500, 0.618, 0.786
Standard extension ratios: 1.0, 1.272, 1.618, 2.0, 2.618

Note that 0.500 is not a true Fibonacci number, but it is universally included.

1.2 Swing detection

The agent must define a swing objectively. Two common methods:

Fractal / pivot method: a swing high is a bar whose high is the highest among n bars on each side (typically n = 2 to 5). Larger n gives fewer but more significant swings.
ZigZag / ATR method: a swing is confirmed only when price reverses by at least k × ATR(14) (typically k = 2 to 3). This adapts to volatility, which matters a lot for gold.

Important: a swing is only known after confirmation. The agent must only use swings confirmed before the current bar, otherwise backtests will be invalid (lookahead bias).

1.3 Trading logic (retracement strategy)

Preconditions

Define the trend using a higher-timeframe filter (e.g. price above EMA 200 on H4 = uptrend, or a higher-high/higher-low structure).
Only take retracement longs in an uptrend and shorts in a downtrend.

Entry zone

The "golden zone" is between 0.500 and 0.618 (some use 0.382 to 0.786).
Price must enter the zone, then a trigger fires.

Entry triggers (require at least one)

Bullish or bearish engulfing candle, or pin bar, closing in or leaving the zone
RSI divergence at the zone
Lower-timeframe break of structure back in the trend direction

Stop loss

Beyond the 0.786 or 1.0 level, or beyond the swing origin, plus a buffer of 0.5 × ATR

Take profit

TP1: the previous swing extreme (the 0.0 level)
TP2: 1.272 extension
TP3: 1.618 extension
Move the stop to break-even after TP1, and take partial profits

Invalidation

A candle closes beyond 0.786 (or 1.0): cancel the setup
The setup is older than N bars without a trigger: cancel it
Part 2: Harmonic Patterns
2.1 Point labeling

Five alternating swing points X, A, B, C, D, where D is the most recent and the pattern completes at D. The legs are:

XA = |A - X|
AB = |B - A|, BC = |C - B|, CD = |D - C|, XD = |D - X|
2.2 Ratio calculations
AB_XA = AB / XA (B retracement of XA)
BC_AB = BC / AB (C retracement of AB)
CD_BC = CD / BC (D extension of BC)
AD_XA = |D - A| / XA (D retracement/extension of XA)
2.3 Pattern rule table
Pattern AB/XA BC/AB CD/BC AD/XA
Gartley 0.618 0.382–0.886 1.13–1.618 0.786
Bat 0.382–0.500 0.382–0.886 1.618–2.618 0.886
Alt. Bat 0.382 0.382–0.886 2.0–3.618 1.13
Butterfly 0.786 0.382–0.886 1.618–2.24 1.27–1.618
Crab 0.382–0.618 0.382–0.886 2.24–3.618 1.618
Deep Crab 0.886 0.382–0.886 2.0–3.618 1.618
Cypher 0.382–0.618 1.13–1.414 (of XA) n/a 0.786 (of XC)
ABCD n/a 0.382–0.886 CD ≈ AB n/a

The Cypher measures C against XA and D against XC, so it needs separate calculation logic.

2.4 Validation rules
Geometry: swings must alternate (high-low-high-low-high for bearish, or the inverse for bullish), with correct price order. For example, in a bullish Gartley, B must stay above X and C must not exceed A.
Tolerance: compare each measured ratio to the target within a band (suggest ±3% to 5%, or ±0.03 absolute). Tighter gives fewer but cleaner patterns.
Score (optional): score = 1 − mean(|measured − target| / target). Only trade patterns above a threshold (e.g. 0.90).
Time symmetry (optional): legs should be of broadly similar duration. Reject patterns where one leg spans most of the structure.
Minimum size: reject patterns where XA < 2 × ATR, because small patterns are mostly noise.
2.5 PRZ (Potential Reversal Zone)

Compute D from each leg projection:

D from XA retracement or extension (per the table)
D from BC extension (e.g. 1.618 BC)
D from AB = CD

PRZ = [min(projections), max(projections)]. A narrow PRZ means strong confluence and a higher-quality setup. A wide PRZ (more than about 1.5 × ATR) means lower quality.

2.6 Trading logic (harmonic strategy)

Two ways to detect

Pre-completion (anticipatory): once X, A, B, C are confirmed, project the PRZ and place alerts or pending orders. This has better entries but higher failure risk.
Post-completion (reactive): wait until D is formed and confirmed by a pivot. This is safer but gives a worse entry.

Entry

Do not enter blindly at D. Require a trigger inside the PRZ: reversal candle, divergence, or a lower-timeframe structure break.

Stop loss

Beyond X for retracement patterns (Gartley, Bat), or beyond D plus 1 × ATR for extension patterns (Crab, Butterfly). A pattern that pushes past X is generally invalid.

Take profit

TP1: 0.382 retracement of A→D
TP2: 0.618 retracement of A→D
TP3: point A
Require a minimum reward-to-risk (e.g. ≥ 1.5) before taking the trade.

Invalidation

Price closes beyond the PRZ or beyond X before a trigger: cancel
Pattern older than N bars: cancel
Part 3: How the Two Methods Fit Together
Aspect Fibonacci retracement Harmonic patterns
Swings used 1 4 legs (5 points)
Frequency Frequent Rare
Rule strictness Loose (choose a level) Strict (all ratios must match)
Subjectivity Medium (which swing?) High (which 5 swings?)
Main use Pullback entries in a trend Reversal entries at exhaustion
Stop placement Beyond 0.786 or origin Beyond X or D

Combined confluence score (recommended for the agent)

Add points for each condition that is true, and trade only above a threshold:

Harmonic pattern valid within tolerance (+2)
PRZ is narrow (+1)
PRZ overlaps a 0.5 or 0.618 retracement of the larger trend swing (+2)
PRZ overlaps horizontal support/resistance or a prior swing level (+1)
Higher-timeframe trend agrees with the trade direction (+1)
Divergence or reversal candle trigger present (+2)
No high-impact news in the next N minutes (+1, or a hard block)
Part 4: Agent Architecture
Data feed → Swing detector → Pattern/level calculator
→ Confluence scorer → Filters (trend, news, spread, session)
→ Risk manager → Order execution → Trade manager (BE, partials, trailing)
→ Logger / performance tracker

Risk management rules (hard-coded, not overridable by the signal logic)

Risk 0.5% to 1% of equity per trade
Daily loss limit (e.g. 3%) and max drawdown kill-switch
Max concurrent trades, and no stacking in the same direction without limit
Position size = risk amount / (stop distance × value per point)
Skip trades when spread or volatility is abnormal

Instrument notes for gold (XAUUSD)

Use ATR-based buffers, since a fixed pip stop is unreliable on gold
Avoid entries around high-impact news (NFP, FOMC, CPI), because spreads widen and patterns break
Session matters: London and New York overlaps give the cleanest moves
Part 5: Pitfalls the Agent Must Handle
Lookahead and repainting: use only confirmed swings. This is the biggest source of fake backtest results.
Overfitting tolerances: don't tune ratio tolerances until the backtest looks perfect. Use walk-forward testing and out-of-sample data.
Pattern ambiguity: the same swings can fit several patterns. Define a priority order or pick the highest-scoring one.
Low sample size: harmonic patterns are rare, so results from 20 trades are statistically meaningless. Gather hundreds of samples across instruments and timeframes.
Costs: include spread, slippage, and commission in every backtest.
No proven standalone edge: treat both methods as zone-finding tools whose edge comes from confluence, risk management, and filtering. Measure the real expectancy (win rate × average win − loss rate × average loss) before going live, and start on a demo account.
