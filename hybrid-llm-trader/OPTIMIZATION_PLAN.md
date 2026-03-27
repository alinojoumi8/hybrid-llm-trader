# Implementation Plan: Sentiment Fix + Auto-Optimizer

## Task 1: Fix Sentiment Entry Logic

### Problem
- Current sentiment strategy fires on minor pullbacks/rallies
- 323 trades in 30 days = overtrading
- -3.30% return despite 49.8% win rate

### Solution: Multi-Confirmation Sentiment Entry
```
Entry Requirements (ALL must be true):
1. Price action shows extreme (≥2 fear/greed signals)
2. Volume confirms (spike above average)
3. Momentum divergence (price ↓ but momentum stabilizing)
4. Minimum hold time filter (don't reverse too quickly)
```

### Implementation Steps
1. Add volume confirmation check
2. Add momentum divergence detection
3. Add minimum bars since last trade filter
4. Require 3+ fear/greed signals (was 2)

## Task 3: Strategy Parameter Optimizer

### Goal
Auto-tune strategy parameters using grid search or genetic algorithm

### Implementation
1. Define parameter ranges for each strategy
2. Create optimization engine (grid search)
3. Run backtests across parameter combinations
4. Select best parameters based on Sharpe ratio
5. Save optimized config

### Parameters to Optimize
- Smart Money: RSI thresholds, momentum threshold, consensus threshold
- Sentiment: Fear/greed thresholds, exit percentages, min hold time
- Macro: Move threshold, trend follow period
- Technical: MA periods, buffer percentages

## Execution Order
1. Fix sentiment entry logic first
2. Then build optimizer
3. Run optimizer on all strategies
4. Generate final comparison report

## Expected Outcomes
- Sentiment: Fewer trades, better quality, positive return
- All strategies: Optimized parameters for max Sharpe
- Final leaderboard with tuned strategies
