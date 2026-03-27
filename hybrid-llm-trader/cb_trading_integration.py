"""
Central Bank Trading Integration
Hooks into Hybrid LLM Trader for auto risk management
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent))

from cb_event_countdown import CBTradingIntegration


class CBRiskManager:
    """
    Risk Manager Extension for Central Bank Events
    
    Integrates with the trading system to:
    1. Adjust position sizes before CB events
    2. Block new entries during high volatility
    3. Auto-generate signals after events
    """
    
    def __init__(self):
        self.cb_integration = CBTradingIntegration()
        self.cb_mode_active = False
        self.cb_event = None
        self.original_params = {}
    
    async def check_before_trade(self, symbol: str, proposed_size: float) -> dict:
        """
        Check if trade should be allowed and adjust size
        Call this before executing any trade
        
        Returns:
            {
                'allow_trade': bool,
                'adjusted_size': float,
                'reason': str,
                'stop_adjustment': float
            }
        """
        risk_status = await self.cb_integration.check_event_proximity()
        
        if risk_status['status'] == 'during_event':
            return {
                'allow_trade': False,
                'adjusted_size': 0,
                'reason': f"{risk_status['event'].bank} event in progress - trading paused",
                'stop_adjustment': 1.0
            }
        
        elif risk_status['status'] == 'pre_event':
            adjusted_size = proposed_size * risk_status['position_size_multiplier']
            return {
                'allow_trade': True,
                'adjusted_size': adjusted_size,
                'reason': f"CB event in {risk_status['minutes_until']:.0f}min - size reduced to {risk_status['position_size_multiplier']*100:.0f}%",
                'stop_adjustment': risk_status['stop_multiplier']
            }
        
        return {
            'allow_trade': True,
            'adjusted_size': proposed_size,
            'reason': 'Normal trading conditions',
            'stop_adjustment': 1.0
        }
    
    async def get_portfolio_adjustments(self) -> dict:
        """
        Get portfolio-level adjustments
        Returns exposure limits and recommendations
        """
        risk_status = await self.cb_integration.check_event_proximity()
        
        if risk_status['status'] == 'pre_event':
            return {
                'max_portfolio_exposure': 0.50,  # 50% max (vs normal 70%)
                'max_correlated_positions': 2,    # Max 2 positions in same currency
                'reduce_existing': True,
                'target_exposure': 0.30,          # Target 30% exposure
                'message': f"Reduce exposure before {risk_status['event'].bank} event"
            }
        
        elif risk_status['status'] == 'during_event':
            return {
                'max_portfolio_exposure': 0.30,
                'hold_positions': True,
                'trail_stops': True,
                'message': 'Event in progress - maintain positions only'
            }
        
        return {
            'max_portfolio_exposure': 0.70,
            'normal_trading': True,
            'message': 'Normal portfolio limits apply'
        }
    
    async def post_event_signal(self, bank: str, hawkish_score: float) -> dict:
        """
        Generate trading signal after CB event
        Call this after event announcement
        
        Args:
            bank: Which central bank (FOMC, ECB, etc.)
            hawkish_score: 0-100 (higher = more hawkish)
        
        Returns:
            Trading signal with entry/stop/target
        """
        # Get the event
        events = await self.cb_integration.monitor.get_upcoming_events(1)
        event = None
        for e in events:
            if e.bank == bank:
                event = e
                break
        
        if not event:
            return {'error': f'No recent event found for {bank}'}
        
        # Generate signal
        signal = await self.cb_integration.generate_trading_signal(event, hawkish_score)
        
        return signal


# Integration with Paper Trading Engine
def integrate_with_paper_trading():
    """
    Integration function for the paper trading engine
    
    Usage in trading engine:
        from cb_trading_integration import integrate_with_paper_trading
        cb_risk = integrate_with_paper_trading()
        
        # Before placing trade:
        check = await cb_risk.check_before_trade(symbol, size)
        if not check['allow_trade']:
            return {'error': check['reason']}
        
        adjusted_size = check['adjusted_size']
        stop_width = normal_stop * check['stop_adjustment']
    """
    return CBRiskManager()


# Example usage
async def demo():
    """Demonstrate CB trading integration"""
    print("="*70)
    print("🏦 CENTRAL BANK TRADING INTEGRATION DEMO")
    print("="*70)
    
    cb_risk = CBRiskManager()
    
    # Simulate trade check
    print("\n1. Checking trade conditions...")
    result = await cb_risk.check_before_trade("EURUSD", 10000)
    print(f"   Allow trade: {result['allow_trade']}")
    print(f"   Adjusted size: {result['adjusted_size']}")
    print(f"   Reason: {result['reason']}")
    
    # Get portfolio adjustments
    print("\n2. Portfolio adjustments...")
    portfolio = await cb_risk.get_portfolio_adjustments()
    print(f"   Max exposure: {portfolio['max_portfolio_exposure']*100:.0f}%")
    print(f"   Message: {portfolio['message']}")
    
    # Simulate post-event signal
    print("\n3. Post-event signal (FOMC, hawkish=70)...")
    signal = await cb_risk.post_event_signal("FOMC", hawkish_score=70)
    if 'alert' in signal:
        print(signal['alert'])
    else:
        print(f"   Signal: {signal}")
    
    print("\n" + "="*70)


if __name__ == "__main__":
    import asyncio
    asyncio.run(demo())
