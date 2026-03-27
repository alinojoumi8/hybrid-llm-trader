"""
Central Bank Event Countdown & Trading Integration
Pre-event alerts and auto risk management
"""
import asyncio
import sys
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent))

from central_bank_monitor import CentralBankMonitor, CentralBankEvent


class CBEventCountdown:
    """
    Pre-event countdown alerts
    Sends warnings at: 24h, 1h, 15min before event
    """
    
    ALERT_THRESHOLDS = [
        (24 * 60, "24 hours", "📅"),      # 24 hours
        (60, "1 hour", "⏰"),              # 1 hour
        (15, "15 minutes", "🚨"),          # 15 minutes
    ]
    
    def __init__(self):
        self.monitor = CentralBankMonitor()
        self.sent_alerts = set()  # Track sent alerts to avoid duplicates
    
    async def check_and_alert(self):
        """Check for upcoming events and send alerts"""
        events = await self.monitor.get_upcoming_events(2)  # Next 2 days
        
        alerts_sent = []
        
        for event in events:
            minutes_until = self._minutes_until_event(event)
            
            # Check each threshold
            for threshold_min, time_str, emoji in self.ALERT_THRESHOLDS:
                alert_key = f"{event.bank}_{event.datetime.isoformat()}_{threshold_min}"
                
                # If within threshold window (±5 minutes) and not already sent
                if (threshold_min - 5) <= minutes_until <= (threshold_min + 5):
                    if alert_key not in self.sent_alerts:
                        alert = self._generate_countdown_alert(event, time_str, emoji)
                        alerts_sent.append(alert)
                        self.sent_alerts.add(alert_key)
        
        return alerts_sent
    
    def _minutes_until_event(self, event: CentralBankEvent) -> float:
        """Calculate minutes until event"""
        now = datetime.now()
        diff = event.datetime - now
        return diff.total_seconds() / 60
    
    def _generate_countdown_alert(self, event: CentralBankEvent, time_str: str, emoji: str) -> str:
        """Generate countdown alert message"""
        
        # Get risk management advice based on time remaining
        if "24 hours" in time_str:
            risk_advice = """
📊 POSITION ADJUSTMENTS (24h before):
• Reduce position sizes by 25%
• Review open orders
• Prepare for volatility"""
        elif "1 hour" in time_str:
            risk_advice = """
⚠️  FINAL WARNINGS (1h before):
• Reduce position sizes by 50%
• Cancel pending orders near event time
• Widen stop losses 2x
• Consider closing 50% of profitable positions"""
        else:  # 15 minutes
            risk_advice = """
🚨 LAST CHANCE (15min before):
• Stay flat during announcement (5-15 min)
• Keep stops wide
• Prepare for 50-100 pip moves
• Signal will generate after volatility settles"""
        
        msg = f"""
{emoji} CENTRAL BANK COUNTDOWN - {time_str.upper()} TO GO!

🏦 Bank: {event.bank}
📅 Date: {event.datetime.strftime('%A, %B %d, %Y')}
🕐 Time: {event.datetime.strftime('%H:%M')} {event.timezone}
📊 Event: {event.event_type.value.replace('_', ' ').title()}

💱 Affected Pairs: {', '.join(self.monitor.signal_generator.pair_mappings.get(event.bank, ['EURUSD'])[:4])}

{risk_advice}

💡 Pro Tip: {self._get_pro_tip(event.bank)}

---
🤖 Morpheus Central Bank Monitor
"""
        return msg
    
    def _get_pro_tip(self, bank: str) -> str:
        """Get pro tip for each central bank"""
        tips = {
            'FOMC': "Fed decisions move all USD pairs. Watch for dot plot changes.",
            'ECB': "Lagarde's press conference often causes bigger moves than the rate decision.",
            'BoE': "BoE is data-dependent. Watch for forward guidance changes.",
            'BoJ': "YCC policy changes cause massive JPY moves. Very high impact.",
            'RBA': "RBA often surprises. AUD can move 50+ pips on unexpected decisions.",
            'BoC': "Oil correlation high. CAD moves with BoC and oil prices.",
            'SNB': "Intervention risk always present. CHF can gap 100+ pips."
        }
        return tips.get(bank, "Watch for unexpected policy shifts.")


class CBTradingIntegration:
    """
    Trading system integration for central bank events
    Auto-adjusts risk parameters before/during/after events
    """
    
    def __init__(self):
        self.monitor = CentralBankMonitor()
        self.high_volatility_mode = False
        self.original_risk_params = {}
    
    async def check_event_proximity(self) -> dict:
        """
        Check if we're near a central bank event
        Returns risk adjustment recommendations
        """
        events = await self.monitor.get_upcoming_events(1)  # Next 24 hours
        
        for event in events:
            minutes_until = self._minutes_until(event)
            
            # Within 1 hour of event
            if 0 <= minutes_until <= 60:
                return {
                    'status': 'pre_event',
                    'event': event,
                    'minutes_until': minutes_until,
                    'action': 'reduce_risk',
                    'position_size_multiplier': 0.5,  # 50% size
                    'stop_multiplier': 2.0,  # 2x wider stops
                    'max_risk_per_trade': 0.01,  # 1% max risk
                    'allow_new_entries': minutes_until > 15  # No new entries in last 15 min
                }
            
            # During event (±15 minutes)
            if -15 <= minutes_until < 0:
                return {
                    'status': 'during_event',
                    'event': event,
                    'action': 'pause_trading',
                    'allow_new_entries': False,
                    'trail_stops': True,
                    'message': 'Event in progress - high volatility'
                }
        
        return {'status': 'normal', 'action': 'none'}
    
    def _minutes_until(self, event: CentralBankEvent) -> float:
        """Minutes until event (negative means event started)"""
        now = datetime.now()
        diff = event.datetime - now
        return diff.total_seconds() / 60
    
    def get_position_sizing_adjustment(self) -> dict:
        """
        Get position sizing adjustment based on CB event proximity
        Call this before placing any trade
        """
        # This would be called from the trading engine
        # Returns adjustment factors
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        risk_status = loop.run_until_complete(self.check_event_proximity())
        loop.close()
        
        if risk_status['status'] == 'pre_event':
            return {
                'adjust_position_size': True,
                'size_multiplier': risk_status['position_size_multiplier'],
                'reason': f"{risk_status['event'].bank} event in {risk_status['minutes_until']:.0f} minutes"
            }
        elif risk_status['status'] == 'during_event':
            return {
                'block_new_trades': True,
                'reason': f"{risk_status['event'].bank} event in progress"
            }
        
        return {'adjust_position_size': False}
    
    async def generate_trading_signal(self, event: CentralBankEvent, 
                                      hawkish_score: float = 50) -> dict:
        """
        Generate trading signal after event announcement
        
        Args:
            event: The central bank event
            hawkish_score: 0-100, higher = more hawkish
        """
        # Update event with hawkish score
        event.hawkish_score = hawkish_score
        
        # Generate signal
        signal = self.monitor.signal_generator.generate_signal(event)
        
        return {
            'signal': signal.signal_type,
            'direction': signal.direction,
            'confidence': signal.confidence,
            'pairs': signal.affected_pairs,
            'stop_loss': signal.stop_loss,
            'take_profit': signal.take_profit,
            'rationale': signal.rationale,
            'alert': self.monitor.generate_signal_alert(signal)
        }


async def run_countdown_check():
    """Run countdown check and print alerts"""
    countdown = CBEventCountdown()
    alerts = await countdown.check_and_alert()
    
    if alerts:
        for alert in alerts:
            print(alert)
            print("\n" + "="*70 + "\n")
    else:
        # Show next event info
        monitor = CentralBankMonitor()
        next_event = await monitor.get_next_event()
        if next_event:
            minutes = countdown._minutes_until_event(next_event)
            hours = minutes / 60
            print(f"Next event: {next_event.bank} in {hours:.1f} hours ({next_event.datetime.strftime('%b %d %H:%M')})")


if __name__ == "__main__":
    asyncio.run(run_countdown_check())
