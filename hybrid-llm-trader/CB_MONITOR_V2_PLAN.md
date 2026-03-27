# Implementation Plan: Central Bank Monitor v2

## Task 1: Add More Central Banks (RBA, BoC, SNB)

### New Banks to Add:
1. **RBA** (Reserve Bank of Australia)
   - Schedule: First Tuesday of month (except Jan)
   - Time: 14:30 AEDT
   - Pairs: AUDUSD, AUDJPY, AUDNZD

2. **BoC** (Bank of Canada)
   - Schedule: 8 meetings/year (Wednesdays)
   - Time: 10:00 EST
   - Pairs: USDCAD, CADJPY, EURCAD

3. **SNB** (Swiss National Bank)
   - Schedule: Quarterly (Mar, Jun, Sep, Dec)
   - Time: 08:30 CET
   - Pairs: USDCHF, EURCHF, CHFJPY

## Task 2: Pre-Event Countdown Timer

### Alerts:
- **24 hours before**: Initial warning
- **1 hour before**: Final warning + position reduction advice
- **15 minutes before**: Last chance to exit
- **At event**: Signal generation ready

### Implementation:
- Cron job running every 15 minutes
- Check time until next event
- Send alerts at thresholds

## Task 3: Trading System Integration

### Auto-Position Sizing:
```
Before Central Bank Event:
├── Reduce position size by 50%
├── Widen stops by 2x
├── Set max risk per trade to 1% (from 2%)
└── Flag: High Volatility Mode

During Event:
├── Pause new entries (5-15 min)
├── Trail stops on open positions
└── Monitor for signal generation

After Event:
├── Resume normal position sizing
├── Generate trading signal
└── Update risk parameters
```

### Integration Points:
1. Hook into paper trading engine
2. Modify risk manager for CB events
3. Auto-adjust portfolio exposure

## Execution Order:
1. Add RBA, BoC, SNB to calendar
2. Build countdown alert system
3. Integrate with trading engine
4. Test all components
5. Deploy cron jobs

## Expected Outcomes:
- 7 central banks monitored (FOMC, ECB, BoE, BoJ, RBA, BoC, SNB)
- Pre-event warnings at 24h, 1h, 15min
- Auto risk management during events
- Seamless trading integration
