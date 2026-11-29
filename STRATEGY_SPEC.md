# STRATEGY_SPEC.md - Supply & Demand Strategy Architecture

## EXPLICIT_RULES (Must Follow)

### Timeframe Configuration
- Supported timeframe models must be CONFIGURABLE, NOT hardcoded
- Day trading models: M15 HTF -> M1 entry, H1 HTF -> M5 entry, H4 HTF -> M15 entry
- Swing trading models: Daily HTF -> H1 entry, Weekly HTF -> H4 entry
- Initial model: Higher HTF H4, refinement H1, entry M15
- Timeframe mappings must be loaded from configuration, not embedded in detection logic

### Market Structure
- Directional context determined from: swing highs, swing lows, higher highs, higher lows, lower highs, lower lows
- Use recent volatility to determine meaningful swings
- Consolidation detection must be configurable (thresholds not hardcoded)

### Zone Structure (Every detected zone must contain)
- Zone: id, symbol, timeframe, direction, pattern_type (PV/CP)
- Proximal: boundary closest to current price
- Distal: boundary furthest from current price
- Correctly handle orientation for both supply and demand
- base_start, base_end, base_candles, base_candle_count
- departure_start, departure_end, departure_strength, departure_classification
- freshness: number of times price has returned to/tested the zone
- previous_test_count: total historical tests
- created_timestamp, invalidated_timestamp, status

### Zone Freshness / Testing
- Track fresh zone (first test), second test, multiple tests
- Do NOT assume repeated tests automatically make a zone invalid
- Expose test count as feature for quality engine and backtester
- Detect whether a newly formed PV zone appears to be a reaction from a previously existing zone
- Expose: reaction_from_previous_zone=true/false

### Zone Quality Engine
- Create SEPARATE ZoneQualityEngine module
- Do NOT hardcode profitability assumptions
- Initially expose raw features:
  - PV/CP classification
  - Base candle count
  - Single candle base
  - Doji base
  - Departure strength
  - Explosive departure
  - HTF trend alignment
  - Freshness
  - Previous test count
  - Distance to opposing zone
- Return: raw_features, quality classification score
- All weights MUST be configurable (will determine optimal weights through backtesting)

### Trade Management
- If first trade wins: stop trading for the day
- If first trade loses: allow one additional setup after a configurable cooldown period
- Do NOT force trades: if conditions are not aligned, return NO TRADE
- Avoid trading around major economic news
- News filter should be implemented as a separate module/interface, NOT hardcoded into zone detector
- Do NOT babysit/manual alter trades after entry in strategy simulation
- Let configured trade management rules execute

### Instruments
- Initial watchlist: XAUUSD, GBPUSD, EURJPY
- Architecture must allow additional Forex pairs
- Must NOT assume same volatility/pip thresholds across instruments
- Use instrument-normalized calculations: ATR, percentage movement, price distance

### Backtesting (Extremely Important)
- Log EVERY decision
- For every detected setup record:
  - timestamp, symbol, timeframe, HTF trend
  - zone type (PV/CP), base candle count
  - departure classification, zone quality
  - freshness, previous tests
  - FVG present/absent
  - Order Block present/absent
  - entry, SL, TP
  - outcome, R multiple
  - maximum adverse excursion (MAE)
  - maximum favorable excursion (MFE)
- Backtester must allow comparison:
  - PV vs CP
  - 1 candle vs 2-4 candle bases
  - A+ vs decent departures
  - with-trend vs counter-trend
  - fresh vs previously tested zones
  - OB confluence vs no OB
  - FVG confluence vs no FVG
- Do NOT optimize on same dataset used for evaluation
- Prepare architecture for: in-sample, out-of-sample, walk-forward testing

### Architecture Separation (Critical Design Principle)
Separate these distinct responsibility layers:
- MARKET DATA
- MARKET STRUCTURE
- SUPPLY/DEMAND DETECTION
- ZONE QUALITY
- FVG / ORDER BLOCK
- ENTRY CONFIRMATION
- RISK ENGINE (ALREADY EXISTS - risk_controls.py)
- TRADE MANAGEMENT
- BACKTESTING
- BROKER EXECUTION
- No module should secretly perform responsibility of another module

### SAFETY RULES (MUST Follow)
- LIVE TRADING MUST REMAIN DISABLED
- Do NOT: place real MT5 orders, enable TRADING_ENABLED, modify MAX_DAILY_LOSS, bypass risk_controls.py, allow LLM to directly submit orders
- OpenClaw is the ORCHESTRATOR
- Python is the deterministic strategy/risk engine
- eventual architecture: OpenClaw ↓ Python Trading API ↓ Strategy Engine ↓ Risk Engine ↓ Signal ↓ DEMO/PAPER Broker

---

## ENGINEERING_ASSUMPTIONS (Assumed for Implementation)

1. **MT5 Read-Only Access**: The existing MT5 client (client.py) provides read-only market data only - NO order execution. This is a safety boundary.

2. **DEMO Mode Persistence**: TRADING_MODE will remain "DEMO" and TRADING_ENABLED will remain false throughout this implementation. All strategy output will be simulated signals only.

3. **Risk Engine Integration**: The existing risk_controls.py module (check_trading_enabled, validate_trade_size) will be used for all trade validation. No new risk logic will bypass these controls.

4. **Configuration via Environment/Files**: Timeframe mappings, zone thresholds, and quality weights will be configurable via .env or JSON config files, NOT hardcoded.

5. **Fractal Zone Methodology**: The "fractal" zone identification approach means the same zone-detection logic applies across timeframes - only the data timeframe changes, not the detection algorithm.

6. **PV vs CP Distinction**: 
   - PV (Peak/Valley): Zones formed at fractal peaks/valleys
   - CP (Continuation Pattern): Zones formed within ongoing trend structure
   - Both must be detectable with the same underlying logic

7. **Proximal/Distal Orientation**: 
   - For DEMAND zones: proximal is BELOW current price (entry closer), distal is ABOVE (entry farther)
   - For SUPPLY zones: proximal is ABOVE current price (entry closer), distal is BELOW (entry farther)
   - This must be handled correctly regardless of zone direction

8. **Departure Classification**: Departure strength categorization (weak, normal, strong, explosive) based on distance from base relative to recent volatility (ATR-based, configurable).

9. **Backtest Data Completeness**: Every setup must log enough data to reconstruct the trade for R-multiple analysis, MAE/MFE tracking, and zone comparison.

10. **News Filter Interface**: Will implement a NewsFilter interface/contract that can be swapped/mocked, not a hardcoded news API within the zone detector.

---

## UNDEFINED_RULES (Do NOT implement by guessing - mark as TODO/FIXME)

### [UNDEFINED_RULE] Zone validity threshold
- What constitutes a "valid" zone vs invalid zone?
- How many minimum base candles required?
- What departure strength threshold triggers a trade?
- **DO NOT guess** - these must be determined through backtesting and configured via parameters

### [UNDEFINED_RULE] Quality score weights
- Numerical weights for the Zone Quality Engine score formula
- Which features are most predictive?
- How to combine raw features into a single score?
- **DO NOT invent** - will determine through backtesting experimentation

### [UNDEFINED_RULE] Cooldown period duration
- After a losing trade, how long must cooldown be?
- Is cooldown in minutes, bars, or time-based?
- **DO NOT assume** - configure and test empirically

### [UNDEFINED_RULE] Economic news filtering
- Which news events to filter?
- How to detect news windows?
- What's the exclusion zone around news events?
- **DO NOT hardcode** - implement as separate modular interface

### [UNDEFINED_RULE] Maximum adverse/favorable excursion thresholds
- What MAE/MFE values indicate poor vs good trade quality?
- How to normalize across instruments?
- **DO NOT guess** - backtest and configure

### [UNDEFINED_RULE] FVG priority vs S/D zone priority
- When both FVG and S/D zone exist, which takes precedence?
- Confluence scoring between different zone types?
- **DO NOT assume** - configure and test

### [UNDEFINED_RULE] Order Block detection criteria
- What distinguishes a valid OB from market noise?
- Should OBs be integrated into the S/D zone system or separate?
- **DO NOT invent** - define through backtesting

### [UNDEFINED_RULE] HTF trend alignment computation
- How to determine "with-trend" vs "counter-trend"?
- What HTF constitutes the trend (D1? W1?)?
- **DO NOT assume** - make configurable

### [UNDEFINED_RULE] Instrument normalizaton base
- ATR period length for normalization?
- Percentage movement lookback window?
- **DO NOT assume** - configure per-instrument

---

## SUMMARY LAYER LAYER

```
Strategy Architecture v1.0
├── Market Data Layer (MT5 read-only client)
├── Market Structure Layer (swing highs/lows, trend detection)
├── S/D Detection Layer (PV/CP zones with fractal logic)
├── Zone Quality Engine (raw features, configurable weights)
├── FVG/Order Block Layer (separate module, configurable)
├── Entry Confirmation Layer (trend alignment, confluence)
├── Risk Engine (existing - risk_controls.py, MUST NOT bypass)
├── Trade Management Layer (cooldown, day-stop, news filter)
├── Backtesting Layer (complete audit trail)
├── Broker Execution Layer (DEMO/PAPER only, no real MT5 orders)
└── Orchestration Layer (OpenClaw session management)
```