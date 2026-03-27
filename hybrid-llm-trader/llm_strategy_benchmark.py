"""
LLM Strategy Adapter for StockBench Evaluator
Connects the Hybrid LLM Trader agents to the backtester
"""
import asyncio
import sys
sys.path.insert(0, '.')

from stockbench_evaluator import StockBenchEvaluator
from engine.decision_engine import DecisionEngine
from data import get_cot_provider, get_sentiment_provider, get_market_data_provider


class LLMTradingStrategy:
    """
    Wraps the Hybrid LLM Trader for StockBench evaluation
    
    This allows us to test our LLM-powered strategies against historical data
    like StockBench does for academic LLM trading research
    """
    
    def __init__(self, strategy_type: str = 'smart_money'):
        self.strategy_type = strategy_type
        self.decision_engine = DecisionEngine()
        
        # Register agents based on strategy type
        self._setup_agents()
    
    def _setup_agents(self):
        """Configure agents for the selected strategy"""
        if self.strategy_type == 'smart_money':
            from agents.market_analyst import MarketAnalystAgent
            from agents.sentiment_analyst import SentimentAnalystAgent
            from agents.risk_manager import RiskManagerAgent
            
            self.decision_engine.register_agent(MarketAnalystAgent())
            self.decision_engine.register_agent(SentimentAnalystAgent())
            self.decision_engine.register_agent(RiskManagerAgent())
            
        elif self.strategy_type == 'sentiment':
            from agents.sentiment_analyst import SentimentAnalystAgent
            from agents.risk_manager import RiskManagerAgent
            
            self.decision_engine.register_agent(SentimentAnalystAgent())
            self.decision_engine.register_agent(RiskManagerAgent())
            
        elif self.strategy_type == 'technical':
            from agents.market_analyst import MarketAnalystAgent
            from agents.risk_manager import RiskManagerAgent
            
            self.decision_engine.register_agent(MarketAnalystAgent())
            self.decision_engine.register_agent(RiskManagerAgent())
    
    async def generate_signal(self, row: dict, history: list) -> str:
        """
        Generate trading signal for a bar of data
        
        Args:
            row: Current OHLCV bar
            history: Previous bars (for context)
        
        Returns:
            'buy', 'sell', or 'hold'
        """
        symbol = row.get('symbol', 'BTCUSD')
        
        # Get multi-agent decision
        decision = await self.decision_engine.make_decision(
            symbol=symbol,
            current_price=row['close'],
            strategy=self.strategy_type
        )
        
        return decision.action  # 'buy', 'sell', or 'hold'


class MockLLMStrategy:
    """
    Mock LLM strategy for testing without full agent setup
    Uses simple rules that approximate LLM behavior
    """
    
    def __init__(self, strategy_type: str = 'smart_money'):
        self.strategy_type = strategy_type
        self.cot_provider = get_cot_provider()
        self.sentiment_provider = get_sentiment_provider()
        self.market_provider = get_market_data_provider()
        # Track position and entry price for exit rules
        self.position = None
        self.entry_price = 0
        self.highest_price = 0
        self.lowest_price = float('inf')
    
    async def generate_signal(self, row: dict, history: list) -> str:
        """Generate signal based on strategy type"""
        
        current_price = row['close']
        
        # Update tracking for trailing stops
        if self.position:
            self.highest_price = max(self.highest_price, current_price)
            self.lowest_price = min(self.lowest_price, current_price)
        
        # Check exit rules first (if in position)
        if self.position == 'long':
            exit_signal = self._check_long_exit(current_price)
            if exit_signal:
                self.position = None
                return exit_signal
        elif self.position == 'short':
            exit_signal = self._check_short_exit(current_price)
            if exit_signal:
                self.position = None
                return exit_signal
        
        # Generate entry signal
        signal = 'hold'
        if self.strategy_type == 'smart_money':
            signal = self._smart_money_signal_v2(row, history)
        elif self.strategy_type == 'sentiment':
            signal = self._sentiment_signal_v3(row, history)
        elif self.strategy_type == 'technical':
            signal = self._technical_signal(row, history)
        elif self.strategy_type == 'macro_event':
            signal = self._macro_signal(row, history)
        elif self.strategy_type == 'best_of_all':
            signal = self._best_of_all_signal(row, history)
        else:
            import random
            signal = random.choice(['buy', 'sell', 'hold'])
        
        # Update position tracking on entry
        if signal == 'buy' and self.position != 'long':
            self.position = 'long'
            self.entry_price = current_price
            self.highest_price = current_price
            self.lowest_price = current_price
        elif signal == 'sell' and self.position != 'short':
            self.position = 'short'
            self.entry_price = current_price
            self.highest_price = current_price
            self.lowest_price = current_price
        
        return signal
    
    def _check_long_exit(self, current_price: float) -> str:
        """Check if we should exit long position"""
        # Standard exits: -2% stop, +4% target (2:1 R:R)
        if current_price < self.entry_price * 0.98:
            return 'sell'  # Stop loss
        if current_price > self.entry_price * 1.04:
            return 'sell'  # Take profit
        # Trailing stop: 2% from high (only when in profit)
        if current_price < self.highest_price * 0.98 and current_price > self.entry_price * 1.02:
            return 'sell'  # Trailing stop
        return None
    
    def _check_short_exit(self, current_price: float) -> str:
        """Check if we should exit short position"""
        if current_price > self.entry_price * 1.02:
            return 'buy'  # Stop loss
        if current_price < self.entry_price * 0.96:
            return 'buy'  # Take profit
        # Trailing stop: 2% from low
        if current_price > self.lowest_price * 1.02 and current_price < self.entry_price * 0.98:
            return 'buy'  # Trailing stop
        return None
    
    def _smart_money_signal_v2(self, row: dict, history: list) -> str:
        """
        Smart Money Following Strategy v2 - More Frequent Trading
        Lower thresholds to generate more signals
        """
        if len(history) < 5:
            return 'hold'
        
        signals = []
        
        # Get COT signal
        cot = self.cot_provider.get_signal_for_symbol(row.get('symbol', 'BTCUSD'))
        if cot:
            if cot.signal_type == 'bullish':
                signals.append(('buy', cot.strength))
            elif cot.signal_type == 'bearish':
                signals.append(('sell', cot.strength))
        
        # Get sentiment signal - LOWER THRESHOLD for more trades
        sent = self.sentiment_provider.get_signal_for_symbol(row.get('symbol', 'BTCUSD'))
        if sent:
            # Use sentiment even if not extreme (lower threshold)
            if sent.signal_type in ['contrarian_bullish', 'bullish']:
                signals.append(('buy', sent.strength * 0.7))
            elif sent.signal_type in ['contrarian_bearish', 'bearish']:
                signals.append(('sell', sent.strength * 0.7))
        
        # Technical analysis - LOWER THRESHOLDS
        if len(history) >= 10:
            recent = [h['close'] for h in history[-10:]]
            
            # RSI-like (faster calculation)
            gains = sum(1 for i in range(1, len(recent)) if recent[i] > recent[i-1])
            rsi_like = (gains / 9) * 100
            
            # LOWER thresholds: 40/60 instead of 30/70
            if rsi_like < 40:
                signals.append(('buy', 0.5 + (40 - rsi_like) / 100))
            elif rsi_like > 60:
                signals.append(('sell', 0.5 + (rsi_like - 60) / 100))
            
            # Price momentum (short-term trend)
            price_change_3 = (recent[-1] - recent[-3]) / recent[-3] if len(recent) >= 3 else 0
            if price_change_3 < -0.015:  # -1.5% drop
                signals.append(('buy', 0.4))
            elif price_change_3 > 0.015:  # +1.5% rally
                signals.append(('sell', 0.4))
        
        # Volume spike (if volume data available)
        if 'volume' in row and len(history) >= 5:
            avg_vol = sum(h.get('volume', 0) for h in history[-5:]) / 5
            if row['volume'] > avg_vol * 1.5:  # Volume spike
                # Follow the price direction on volume
                if row['close'] > row.get('open', row['close']):
                    signals.append(('buy', 0.3))
                else:
                    signals.append(('sell', 0.3))
        
        # Aggregate with LOWER threshold (0.3 instead of 0.5)
        buy_score = sum(s[1] for s in signals if s[0] == 'buy')
        sell_score = sum(s[1] for s in signals if s[0] == 'sell')
        
        # Need at least 2 confirming signals or 1 strong signal
        if buy_score >= 0.6 or (buy_score > 0 and len([s for s in signals if s[0] == 'buy']) >= 2):
            return 'buy'
        elif sell_score >= 0.6 or (sell_score > 0 and len([s for s in signals if s[0] == 'sell']) >= 2):
            return 'sell'
        
        return 'hold'
    
    def _sentiment_signal_v3(self, row: dict, history: list) -> str:
        """
        Optimized Sentiment Strategy v3 - Quality over Quantity
        - Requires 3+ confirming signals (was 2)
        - Volume confirmation required
        - Momentum divergence detection
        - Minimum bars between trades to prevent overtrading
        """
        if len(history) < 10:
            return 'hold'
        
        # Track last trade time to enforce minimum hold
        if not hasattr(self, '_last_trade_bar'):
            self._last_trade_bar = 0
        current_bar = len(history)
        
        # Minimum 3 bars between trades (prevents overtrading)
        if current_bar - self._last_trade_bar < 3:
            return 'hold'
        
        # Calculate recent price changes
        recent_closes = [h['close'] for h in history[-15:]]
        current_price = row['close']
        
        # 1. Multi-timeframe momentum
        change_2bar = (current_price - recent_closes[-3]) / recent_closes[-3] if len(recent_closes) >= 3 else 0
        change_5bar = (current_price - recent_closes[-6]) / recent_closes[-6] if len(recent_closes) >= 6 else 0
        change_10bar = (current_price - recent_closes[-11]) / recent_closes[-11] if len(recent_closes) >= 11 else 0
        
        # 2. Volatility
        returns = [(recent_closes[i] - recent_closes[i-1]) / recent_closes[i-1] 
                   for i in range(1, len(recent_closes))]
        avg_return = sum(returns) / len(returns) if returns else 0
        volatility = (sum((r - avg_return) ** 2 for r in returns) / len(returns)) ** 0.5 if returns else 0
        
        # 3. Position in range
        recent_high = max(recent_closes)
        recent_low = min(recent_closes)
        range_size = recent_high - recent_low
        position_in_range = (current_price - recent_low) / range_size if range_size > 0 else 0.5
        
        # 4. Volume confirmation
        volume_confirmed = False
        if 'volume' in row and len(history) >= 5:
            avg_vol = sum(h.get('volume', 0) for h in history[-5:]) / 5
            if row['volume'] > avg_vol * 1.3:  # 30% above average
                volume_confirmed = True
        
        # 5. Momentum divergence detection
        # Price making lower lows but momentum stabilizing = bullish divergence
        # Price making higher highs but momentum weakening = bearish divergence
        bullish_divergence = False
        bearish_divergence = False
        
        if len(recent_closes) >= 10:
            # Compare last 5 bars vs previous 5 bars
            recent_momentum = sum(recent_closes[-5:]) / 5 - recent_closes[-6]
            previous_momentum = sum(recent_closes[-10:-5]) / 5 - recent_closes[-11] if len(recent_closes) >= 11 else 0
            
            price_trend_down = recent_closes[-1] < recent_closes[-6]
            price_trend_up = recent_closes[-1] > recent_closes[-6]
            
            bullish_divergence = price_trend_down and recent_momentum > previous_momentum * 0.8
            bearish_divergence = price_trend_up and recent_momentum < previous_momentum * 0.8
        
        # FEAR score - requires STRONG confirmation
        fear_score = 0
        
        # Strong drop (3% or more)
        if change_5bar < -0.03:
            fear_score += 3
        elif change_5bar < -0.02:
            fear_score += 2
        elif change_5bar < -0.015:
            fear_score += 1
        
        # Extended downtrend
        if change_10bar < -0.05:
            fear_score += 2
        
        # Short-term acceleration down
        if change_2bar < -0.015:
            fear_score += 1
        
        # High volatility + dropping (panic)
        if volatility > 0.015 and change_5bar < 0:
            fear_score += 1
        
        # Oversold condition
        if position_in_range < 0.15:
            fear_score += 2
        elif position_in_range < 0.25:
            fear_score += 1
        
        # GREED score - requires STRONG confirmation
        greed_score = 0
        
        # Strong rally (3% or more)
        if change_5bar > 0.03:
            greed_score += 3
        elif change_5bar > 0.02:
            greed_score += 2
        elif change_5bar > 0.015:
            greed_score += 1
        
        # Extended uptrend
        if change_10bar > 0.05:
            greed_score += 2
        
        # Short-term acceleration up
        if change_2bar > 0.015:
            greed_score += 1
        
        # High volatility + rising (euphoria)
        if volatility > 0.015 and change_5bar > 0:
            greed_score += 1
        
        # Overbought condition
        if position_in_range > 0.85:
            greed_score += 2
        elif position_in_range > 0.75:
            greed_score += 1
        
        # Generate signal - requires 3+ points AND volume confirmation
        signal = 'hold'
        if fear_score >= 3 and volume_confirmed:
            signal = 'buy'
            self._last_trade_bar = current_bar
        elif greed_score >= 3 and volume_confirmed:
            signal = 'sell'
            self._last_trade_bar = current_bar
        # Also trade on divergence even without volume
        elif fear_score >= 2 and bullish_divergence:
            signal = 'buy'
            self._last_trade_bar = current_bar
        elif greed_score >= 2 and bearish_divergence:
            signal = 'sell'
            self._last_trade_bar = current_bar
        
        return signal
    
    def _technical_signal(self, row: dict, history: list) -> str:
        """Pure technical strategy"""
        if len(history) < 20:
            return 'hold'
        
        # Simple moving average crossover
        closes = [h['close'] for h in history[-20:]]
        sma_short = sum(closes[-5:]) / 5
        sma_long = sum(closes[-20:]) / 20
        
        if sma_short > sma_long * 1.01:  # 1% buffer
            return 'buy'
        elif sma_short < sma_long * 0.99:
            return 'sell'
        
        return 'hold'
    
    def _macro_signal(self, row: dict, history: list) -> str:
        """Macro event-based strategy"""
        import random
        # Simulate macro events affecting price
        # In real implementation, this would use economic calendar data
        
        if len(history) < 2:
            return 'hold'
        
        # Large moves often follow macro events
        prev_close = history[-2]['close']
        current_close = row['close']
        change = abs(current_close - prev_close) / prev_close
        
        # Big move = potential macro event
        if change > 0.02:  # 2% move
            if current_close > prev_close:
                return 'buy'  # Follow the trend after big move up
            else:
                return 'sell'
        
        return 'hold'
    
    def _best_of_all_signal(self, row: dict, history: list) -> str:
        """
        BEST OF ALL Strategy - Combines signals from all strategies
        Only takes trades when multiple strategies agree
        """
        if len(history) < 10:
            return 'hold'
        
        # Get signals from each strategy
        smart_money_signal = self._smart_money_signal_v2(row, history)
        sentiment_signal = self._sentiment_signal_v3(row, history)
        technical_signal = self._technical_signal(row, history)
        macro_signal = self._macro_signal(row, history)
        
        # Count votes
        buy_votes = 0
        sell_votes = 0
        
        # Weight signals (best performers get higher weight)
        weights = {
            'smart_money': 1.0,   # Conservative, fewer false signals
            'sentiment': 0.8,     # Good win rate but smaller wins
            'technical': 1.2,     # Good performer
            'macro': 1.5          # Best performer - highest weight
        }
        
        # Smart Money vote
        if smart_money_signal == 'buy':
            buy_votes += weights['smart_money']
        elif smart_money_signal == 'sell':
            sell_votes += weights['smart_money']
        
        # Sentiment vote
        if sentiment_signal == 'buy':
            buy_votes += weights['sentiment']
        elif sentiment_signal == 'sell':
            sell_votes += weights['sentiment']
        
        # Technical vote
        if technical_signal == 'buy':
            buy_votes += weights['technical']
        elif technical_signal == 'sell':
            sell_votes += weights['technical']
        
        # Macro vote
        if macro_signal == 'buy':
            buy_votes += weights['macro']
        elif macro_signal == 'sell':
            sell_votes += weights['macro']
        
        # Consensus threshold: need at least 2.5 weighted votes
        CONSENSUS_THRESHOLD = 2.5
        
        if buy_votes >= CONSENSUS_THRESHOLD and buy_votes > sell_votes:
            return 'buy'
        elif sell_votes >= CONSENSUS_THRESHOLD and sell_votes > buy_votes:
            return 'sell'
        
        return 'hold'


async def run_llm_benchmark():
    """
    Run StockBench-style evaluation on LLM strategies
    """
    print("="*70)
    print("🧪 STOCKBENCH-STYLE LLM STRATEGY EVALUATION")
    print("="*70)
    print("\nTesting LLM-powered trading strategies against historical data...")
    print("Similar to: https://github.com/AI-Trader/StockBench\n")
    
    evaluator = StockBenchEvaluator(output_dir='./backtests/llm')
    
    # Test different LLM strategies
    strategies = [
        ('smart_money', 'Smart Money Following v2 (More Frequent)'),
        ('sentiment', 'Pure Sentiment v2 (Optimized Exits)'),
        ('technical', 'Pure Technical (MA Crossover)'),
        ('macro_event', 'Macro Event Following'),
        ('best_of_all', 'BEST OF ALL (Consensus Weighted)'),
    ]
    
    symbol = 'BTCUSD'
    days = 30
    results = []
    
    for strategy_name, description in strategies:
        print(f"\n{'='*70}")
        print(f"🤖 Testing: {strategy_name}")
        print(f"   {description}")
        print(f"{'='*70}")
        
        # Create strategy
        strategy = MockLLMStrategy(strategy_type=strategy_name)
        
        # Run backtest
        result = await evaluator.evaluate_strategy(
            strategy_name=strategy_name,
            symbol=symbol,
            initial_capital=100000,
            days=days,
            strategy_func=strategy.generate_signal
        )
        
        results.append(result)
        
        # Print results
        print(f"\n📊 Results:")
        print(f"   Total Return:     {result.total_return:+.2f}%")
        print(f"   Sharpe Ratio:     {result.sharpe_ratio:.2f}")
        print(f"   Max Drawdown:     -{result.max_drawdown:.2f}%")
        print(f"   Win Rate:         {result.win_rate:.1f}%")
        print(f"   Total Trades:     {result.total_trades}")
        print(f"   Profit Factor:    {result.profit_factor:.2f}")
        print(f"   Avg Win:          ${result.avg_win:.2f}")
        print(f"   Avg Loss:         ${result.avg_loss:.2f}")
    
    # Generate comparison report
    print(f"\n{'='*70}")
    print("📈 GENERATING COMPARISON REPORT")
    print(f"{'='*70}")
    
    report_path = evaluator.generate_html_report(results)
    print(f"\n✅ HTML Report saved: {report_path}")
    
    # Print summary table
    print(f"\n{'='*70}")
    print("📊 STRATEGY COMPARISON SUMMARY")
    print(f"{'='*70}")
    print(f"{'Strategy':<20} {'Return':<10} {'Sharpe':<10} {'Win Rate':<10} {'Trades':<8}")
    print(f"{'-'*70}")
    
    for r in results:
        print(f"{r.strategy_name:<20} {r.total_return:>+7.2f}%  {r.sharpe_ratio:>8.2f}  {r.win_rate:>7.1f}%   {r.total_trades:>6}")
    
    print(f"{'='*70}\n")
    
    # Find best strategy
    best = max(results, key=lambda x: x.total_return)
    print(f"🏆 BEST PERFORMER: {best.strategy_name}")
    print(f"   Return: {best.total_return:+.2f}%")
    print(f"   Sharpe: {best.sharpe_ratio:.2f}")


if __name__ == "__main__":
    asyncio.run(run_llm_benchmark())
