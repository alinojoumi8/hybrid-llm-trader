"""
Macro Event Trading Strategy
Trades around major economic calendar events
"""
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from strategies.base_strategy import BaseStrategy
from data.economic_calendar import get_economic_calendar, EconomicEvent


class MacroEventStrategy(BaseStrategy):
    """
    Macro Event Trading Strategy
    
    Trades FOMC, NFP, CPI, GDP releases with three phases:
    1. Pre-event positioning (24h before) - small position with tight stop
    2. Event reaction (within 1h of release) - follow momentum
    3. Post-event continuation - ride trend for 4 hours
    
    Risk Management:
    - Reduce position size 50% before major events
    - Wider stops during event volatility
    - Close positions 1h before if uncertain
    """
    
    def __init__(self):
        super().__init__(
            name="Macro Event Trading",
            description="Trades major economic events with pre-positioning and momentum capture"
        )
        self.calendar = get_economic_calendar()
        
        # Strategy parameters
        self.pre_event_hours = 24
        self.post_event_hours = 4
        self.position_size_reduction = 0.5  # 50% reduction
        self.tight_stop_multiplier = 0.25  # 0.5% instead of 2%
        self.wide_stop_multiplier = 2.0  # 4% instead of 2%
    
    async def generate_signals(self, symbol: str) -> Dict[str, Any]:
        """Generate signals based on upcoming macro events"""
        
        signals = {
            'symbol': symbol,
            'timestamp': datetime.now().isoformat(),
            'signals': {},
            'summary': {}
        }
        
        # Check for upcoming events
        upcoming_events = self.calendar.get_upcoming_events(hours=48)
        high_impact_events = [e for e in upcoming_events if e.is_high_impact()]
        
        if not high_impact_events:
            signals['signals']['status'] = 'no_major_events'
            signals['summary'] = {
                'overall_signal': 'neutral',
                'confidence': 0.0,
                'reason': 'No major macro events in next 48h'
            }
            return signals
        
        # Get next major event
        next_event = high_impact_events[0]
        hours_until = (next_event.timestamp - datetime.now()).total_seconds() / 3600
        
        signals['signals']['next_event'] = {
            'name': next_event.name,
            'timestamp': next_event.timestamp.isoformat(),
            'hours_until': round(hours_until, 1),
            'impact': next_event.impact,
            'historical_bias': next_event.historical_bias,
            'typical_volatility': next_event.typical_volatility
        }
        
        # Determine strategy phase and signal
        if hours_until <= self.pre_event_hours and hours_until > 1:
            # Pre-event positioning phase
            signal = self._pre_event_signal(next_event, symbol)
            signals['signals']['phase'] = 'pre_event'
            
        elif hours_until <= 1 and hours_until > -0.5:
            # Event imminent - caution mode
            signal = {
                'type': 'hold',
                'confidence': 0.5,
                'reason': f"{next_event.name} within 1 hour - caution mode"
            }
            signals['signals']['phase'] = 'event_imminent'
            
        elif hours_until <= 0 and hours_until > -self.post_event_hours:
            # Post-event reaction phase
            signal = self._post_event_signal(next_event, symbol)
            signals['signals']['phase'] = 'post_event'
            
        else:
            # No active signal
            signal = {
                'type': 'hold',
                'confidence': 0.0,
                'reason': 'Outside active trading window'
            }
            signals['signals']['phase'] = 'inactive'
        
        signals['signals']['macro_signal'] = signal
        signals['summary'] = {
            'overall_signal': signal['type'],
            'confidence': signal['confidence'],
            'reason': signal['reason'],
            'position_size_adjustment': self._get_position_adjustment(signal['type']),
            'stop_loss_adjustment': self._get_stop_adjustment(next_event)
        }
        
        self.record_signal(symbol, signals)
        return signals
    
    def _pre_event_signal(self, event: EconomicEvent, symbol: str) -> Dict[str, Any]:
        """Generate pre-event positioning signal"""
        
        bias = event.historical_bias
        
        if bias == 'bullish':
            return {
                'type': 'buy',
                'confidence': 0.6,
                'reason': f"Pre-{event.name} positioning. Historical bullish bias for {symbol}.",
                'position_size': 0.25,  # 25% of normal
                'stop_loss': 0.005  # 0.5%
            }
        elif bias == 'bearish':
            return {
                'type': 'sell',
                'confidence': 0.6,
                'reason': f"Pre-{event.name} positioning. Historical bearish bias for {symbol}.",
                'position_size': 0.25,
                'stop_loss': 0.005
            }
        else:
            return {
                'type': 'hold',
                'confidence': 0.3,
                'reason': f"{event.name} approaching but bias uncertain - wait for event",
                'position_size': 0.0,
                'stop_loss': None
            }
    
    def _post_event_signal(self, event: EconomicEvent, symbol: str) -> Dict[str, Any]:
        """Generate post-event momentum signal"""
        
        # For demo purposes, assume actual equals forecast
        # In production, this would use real-time data
        actual = event.actual
        forecast = event.forecast
        
        if actual is None or forecast is None:
            # Event just happened - wait for data
            return {
                'type': 'hold',
                'confidence': 0.4,
                'reason': f"{event.name} released - analyzing data",
                'position_size': 0.0,
                'take_profit': 0.02  # 2R target
            }
        
        surprise = (actual - forecast) / forecast if forecast != 0 else 0
        
        # Determine signal based on surprise and historical bias
        if abs(surprise) > 0.1:  # >10% surprise
            if event.historical_bias == 'inverse':
                # Strong data = USD up = Gold down
                direction = 'sell' if surprise > 0 else 'buy'
            elif event.historical_bias == 'direct':
                direction = 'buy' if surprise > 0 else 'sell'
            else:
                direction = 'buy' if surprise > 0 else 'sell'
            
            return {
                'type': direction,
                'confidence': min(abs(surprise) * 2, 0.9),
                'reason': f"{event.name} surprise: {surprise:+.1%}. Following momentum.",
                'position_size': 0.75,  # 75% size for momentum
                'take_profit': 0.02,
                'stop_loss': 0.01
            }
        else:
            return {
                'type': 'hold',
                'confidence': 0.3,
                'reason': f"{event.name} in line with expectations - no trade",
                'position_size': 0.0
            }
    
    def _get_position_adjustment(self, signal_type: str) -> float:
        """Get position size adjustment based on signal"""
        if signal_type in ['buy', 'sell']:
            return self.position_size_reduction
        return 1.0
    
    def _get_stop_adjustment(self, event: EconomicEvent) -> Dict[str, float]:
        """Get stop loss adjustment based on event proximity"""
        hours_until = (event.timestamp - datetime.now()).total_seconds() / 3600
        
        if 0 < hours_until <= self.pre_event_hours:
            # Pre-event: tight stops
            return {
                'mode': 'tight',
                'stop_loss_pct': 0.5,
                'reason': 'Tight stops before major event'
            }
        elif -1 <= hours_until <= 1:
            # Event window: wide stops
            return {
                'mode': 'wide',
                'stop_loss_pct': 4.0,
                'reason': 'Wide stops during event volatility'
            }
        else:
            return {
                'mode': 'normal',
                'stop_loss_pct': 2.0,
                'reason': 'Normal stop loss'
            }
    
    def should_trade(self, signals: Dict[str, Any]) -> bool:
        """Determine if we should trade"""
        summary = signals.get('summary', {})
        return summary.get('overall_signal') in ['buy', 'sell']
    
    def get_signal_description(self, signals: Dict[str, Any]) -> str:
        """Get human-readable description"""
        summary = signals.get('summary', {})
        macro_signal = signals.get('signals', {}).get('macro_signal', {})
        event = signals.get('signals', {}).get('next_event', {})
        
        desc = f"""
=== Macro Event Strategy: {signals.get('symbol')} ===
Signal: {summary.get('overall_signal', 'unknown').upper()}
Confidence: {summary.get('confidence', 0):.1%}

Next Event: {event.get('name', 'None')}
Time Until: {event.get('hours_until', 0):.1f} hours
Historical Bias: {event.get('historical_bias', 'neutral')}
Expected Volatility: {event.get('typical_volatility', 0):.1f}%

Reason: {summary.get('reason', 'N/A')}
"""
        
        # Add risk adjustments
        stop_adj = signals.get('signals', {}).get('stop_loss_adjustment', {})
        if stop_adj:
            desc += f"\nRisk: {stop_adj.get('mode', 'normal')} mode - {stop_adj.get('reason', '')}"
        
        return desc
    
    def get_event_risk_level(self) -> str:
        """Get current event risk level"""
        if self.calendar.is_event_risk_period(hours_before=24):
            high_impact = len(self.calendar.get_high_impact_events(24))
            return f"HIGH ({high_impact} major events in 24h)"
        elif self.calendar.is_event_risk_period(hours_before=48):
            return "ELEVATED (events within 48h)"
        return "LOW (no major events)"
