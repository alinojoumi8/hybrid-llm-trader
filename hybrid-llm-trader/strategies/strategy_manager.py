"""
Strategy Manager
Orchestrates multiple trading strategies with weighted signal combination
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
from dataclasses import dataclass, field

from strategies.base_strategy import BaseStrategy
from strategies.smart_money_strategy import SmartMoneyFollowingStrategy
from strategies.macro_event_strategy import MacroEventStrategy
from strategies.sentiment_strategy import SentimentTradingStrategy
from strategies.regime_detector import get_regime_detector, RegimeAnalysis


@dataclass
class StrategyPerformance:
    """Track strategy performance"""
    strategy_name: str
    total_signals: int = 0
    buy_signals: int = 0
    sell_signals: int = 0
    win_count: int = 0
    loss_count: int = 0
    avg_return: float = 0.0
    last_signal: Optional[Dict] = None
    
    @property
    def win_rate(self) -> float:
        total = self.win_count + self.loss_count
        return self.win_count / total if total > 0 else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'strategy': self.strategy_name,
            'total_signals': self.total_signals,
            'buy_signals': self.buy_signals,
            'sell_signals': self.sell_signals,
            'win_rate': round(self.win_rate, 2),
            'avg_return': round(self.avg_return, 3),
            'last_signal': self.last_signal
        }


class StrategyManager:
    """
    Strategy Manager
    
    Manages multiple strategies:
    - Runs all strategies simultaneously
    - Combines signals using weighted average
    - Tracks individual strategy performance
    - Automatically selects strategy based on market regime
    """
    
    def __init__(self):
        # Initialize all strategies
        self.strategies: Dict[str, BaseStrategy] = {
            'smart_money': SmartMoneyFollowingStrategy(),
            'macro_event': MacroEventStrategy(),
            'sentiment': SentimentTradingStrategy()
        }
        
        # Regime detector
        self.regime_detector = get_regime_detector()
        
        # Performance tracking
        self.performance: Dict[str, StrategyPerformance] = {
            name: StrategyPerformance(name) for name in self.strategies.keys()
        }
        
        # Current regime
        self.current_regime: Optional[RegimeAnalysis] = None
        
        # Signal history
        self.signal_history: List[Dict[str, Any]] = []
    
    async def analyze(self, symbol: str) -> Dict[str, Any]:
        """
        Run all strategies and combine signals
        
        Returns:
            Combined signal with strategy breakdown
        """
        # Detect current regime
        self.current_regime = self.regime_detector.detect_regime(symbol)
        
        # Get strategy weights from regime
        weights = self.current_regime.strategy_weights
        
        # Run all strategies
        all_signals = {}
        for name, strategy in self.strategies.items():
            try:
                signals = await strategy.generate_signals(symbol)
                all_signals[name] = signals
                
                # Update performance tracking
                self._update_performance(name, signals)
            except Exception as e:
                all_signals[name] = {
                    'error': str(e),
                    'summary': {'overall_signal': 'hold', 'confidence': 0}
                }
        
        # Combine signals using weighted average
        combined = self._combine_signals(all_signals, weights)
        
        # Create result
        result = {
            'timestamp': datetime.now().isoformat(),
            'symbol': symbol,
            'regime': self.current_regime.to_dict(),
            'individual_signals': all_signals,
            'combined_signal': combined,
            'performance': {k: v.to_dict() for k, v in self.performance.items()}
        }
        
        # Store in history
        self.signal_history.append(result)
        if len(self.signal_history) > 1000:
            self.signal_history = self.signal_history[-1000:]
        
        return result
    
    def _combine_signals(self, all_signals: Dict[str, Any], 
                        weights: Dict[str, float]) -> Dict[str, Any]:
        """Combine signals from multiple strategies using weights"""
        
        # Calculate weighted scores
        buy_score = 0.0
        sell_score = 0.0
        total_weight = 0.0
        
        details = []
        
        for strategy_name, signals in all_signals.items():
            if 'error' in signals:
                continue
            
            weight = weights.get(strategy_name, 0.33)
            summary = signals.get('summary', {})
            signal_type = summary.get('overall_signal', 'hold')
            confidence = summary.get('confidence', 0)
            
            weighted_confidence = confidence * weight
            
            if signal_type == 'buy':
                buy_score += weighted_confidence
            elif signal_type == 'sell':
                sell_score += weighted_confidence
            
            total_weight += weight
            
            details.append({
                'strategy': strategy_name,
                'signal': signal_type,
                'confidence': confidence,
                'weight': weight,
                'weighted_score': weighted_confidence,
                'reason': summary.get('reason', '')[:50]
            })
        
        # Normalize scores
        if total_weight > 0:
            buy_score /= total_weight
            sell_score /= total_weight
        
        # Determine final signal
        threshold = 0.4  # Minimum weighted confidence to trigger
        
        if buy_score > threshold and buy_score > sell_score:
            final_signal = 'buy'
            final_confidence = buy_score
        elif sell_score > threshold and sell_score > buy_score:
            final_signal = 'sell'
            final_confidence = sell_score
        else:
            final_signal = 'hold'
            final_confidence = max(buy_score, sell_score)
        
        # Calculate position size adjustment
        position_adjustment = self.current_regime.position_size_adjustment if self.current_regime else 1.0
        
        return {
            'overall_signal': final_signal,
            'confidence': round(final_confidence, 3),
            'buy_score': round(buy_score, 3),
            'sell_score': round(sell_score, 3),
            'threshold': threshold,
            'position_size_adjustment': position_adjustment,
            'strategy_breakdown': details,
            'reason': self._generate_reason(final_signal, details)
        }
    
    def _generate_reason(self, final_signal: str, details: List[Dict]) -> str:
        """Generate human-readable reason for the combined signal"""
        
        supporting = [d for d in details if d['signal'] == final_signal and final_signal != 'hold']
        
        if not supporting:
            return "No clear consensus among strategies"
        
        reason = f"{final_signal.upper()} signal from {len(supporting)} strategies: "
        reason += ", ".join([f"{d['strategy']} ({d['confidence']:.0%})" for d in supporting])
        
        return reason
    
    def _update_performance(self, strategy_name: str, signals: Dict[str, Any]):
        """Update performance tracking for a strategy"""
        perf = self.performance[strategy_name]
        summary = signals.get('summary', {})
        
        perf.total_signals += 1
        signal_type = summary.get('overall_signal', 'hold')
        
        if signal_type == 'buy':
            perf.buy_signals += 1
        elif signal_type == 'sell':
            perf.sell_signals += 1
        
        perf.last_signal = {
            'timestamp': datetime.now().isoformat(),
            'signal': signal_type,
            'confidence': summary.get('confidence', 0)
        }
    
    def get_active_strategies(self) -> List[str]:
        """Get list of currently active strategies"""
        if not self.current_regime:
            return list(self.strategies.keys())
        
        active = []
        for name, weight in self.current_regime.strategy_weights.items():
            if weight > 0.05:  # More than 5% allocation
                active.append(name)
        
        return active
    
    def get_signal_strength(self) -> int:
        """Get overall signal strength 0-100"""
        if not self.signal_history:
            return 50
        
        last = self.signal_history[-1]
        combined = last.get('combined_signal', {})
        confidence = combined.get('confidence', 0.5)
        
        return int(confidence * 100)
    
    def get_strategy_comparison(self) -> Dict[str, Any]:
        """Get comparison of all strategies"""
        return {
            'current_regime': self.current_regime.to_dict() if self.current_regime else None,
            'strategy_performance': {k: v.to_dict() for k, v in self.performance.items()},
            'active_strategies': self.get_active_strategies(),
            'total_signals_generated': sum(p.total_signals for p in self.performance.values())
        }
    
    def should_trade(self, analysis: Dict[str, Any]) -> bool:
        """Determine if we should trade based on combined signal"""
        combined = analysis.get('combined_signal', {})
        return combined.get('overall_signal') in ['buy', 'sell'] and combined.get('confidence', 0) > 0.4
    
    def get_description(self, analysis: Dict[str, Any]) -> str:
        """Get human-readable description of the analysis"""
        combined = analysis.get('combined_signal', {})
        regime = analysis.get('regime', {})
        
        desc = f"""
{'='*60}
MULTI-STRATEGY ANALYSIS: {analysis.get('symbol', 'UNKNOWN')}
{'='*60}

COMBINED SIGNAL: {combined.get('overall_signal', 'UNKNOWN').upper()}
Confidence: {combined.get('confidence', 0):.1%}
Signal Strength: {self.get_signal_strength()}/100
Position Size: {combined.get('position_size_adjustment', 1.0):.0%} of normal

{combined.get('reason', '')}

MARKET REGIME: {regime.get('regime', 'unknown').upper()}
{regime.get('description', '')}
Risk Level: {regime.get('risk_level', 'UNKNOWN')}

STRATEGY ALLOCATION:
"""
        for strategy, weight in regime.get('strategy_weights', {}).items():
            status = "🟢 ACTIVE" if weight > 0.05 else "⚪ INACTIVE"
            desc += f"  • {strategy}: {weight:.0%} {status}\n"
        
        desc += f"\nSTRATEGY BREAKDOWN:\n"
        for detail in combined.get('strategy_breakdown', []):
            desc += f"  • {detail['strategy']}: {detail['signal'].upper()} (conf: {detail['confidence']:.0%}, weight: {detail['weight']:.0%})\n"
        
        return desc


# Global instance
_strategy_manager: Optional[StrategyManager] = None


def get_strategy_manager() -> StrategyManager:
    """Get or create global strategy manager"""
    global _strategy_manager
    if _strategy_manager is None:
        _strategy_manager = StrategyManager()
    return _strategy_manager
