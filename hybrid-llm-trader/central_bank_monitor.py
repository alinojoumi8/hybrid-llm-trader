"""
Central Bank Event Monitor
Tracks FOMC, ECB, BoE, BoJ meetings and generates trading signals

DATA SOURCES:
1. Alpha Vantage Economic Calendar (primary - requires premium API)
2. Manual calendar (fallback when API unavailable)
"""
import json
import asyncio
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from pathlib import Path
from enum import Enum

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))


class PolicyStance(Enum):
    """Central bank policy stance"""
    HAWKISH = "hawkish"
    DOVISH = "dovish"
    NEUTRAL = "neutral"
    MIXED = "mixed"


class EventType(Enum):
    """Types of central bank events"""
    RATE_DECISION = "rate_decision"
    PRESS_CONFERENCE = "press_conference"
    MINUTES_RELEASE = "minutes_release"
    DOT_PLOT = "dot_plot"
    SPEECH = "speech"


@dataclass
class CentralBankEvent:
    """Central bank event data"""
    bank: str  # FOMC, ECB, BoE, BoJ, etc.
    event_type: EventType
    datetime: datetime
    timezone: str
    expected_rate: Optional[float]
    actual_rate: Optional[float]
    statement_summary: Optional[str]
    policy_stance: Optional[PolicyStance]
    hawkish_score: float  # 0-100, higher = more hawkish
    impact_forecast: str  # high, medium, low
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'bank': self.bank,
            'event_type': self.event_type.value,
            'datetime': self.datetime.isoformat(),
            'timezone': self.timezone,
            'expected_rate': self.expected_rate,
            'actual_rate': self.actual_rate,
            'statement_summary': self.statement_summary,
            'policy_stance': self.policy_stance.value if self.policy_stance else None,
            'hawkish_score': self.hawkish_score,
            'impact_forecast': self.impact_forecast
        }


@dataclass
class TradingSignal:
    """Generated trading signal from central bank event"""
    event: CentralBankEvent
    signal_type: str  # buy, sell, hold
    confidence: float  # 0-100
    direction: str  # bullish, bearish, neutral
    affected_pairs: List[str]  # EURUSD, GBPUSD, etc.
    timeframe: str  # intraday, swing, position
    entry_zones: List[Dict[str, float]]  # Support/resistance levels
    stop_loss: float
    take_profit: float
    rationale: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'event': self.event.to_dict(),
            'signal_type': self.signal_type,
            'confidence': self.confidence,
            'direction': self.direction,
            'affected_pairs': self.affected_pairs,
            'timeframe': self.timeframe,
            'entry_zones': self.entry_zones,
            'stop_loss': self.stop_loss,
            'take_profit': self.take_profit,
            'rationale': self.rationale
        }


class CentralBankCalendar:
    """
    2026 Central Bank Meeting Calendar
    
    Uses Alpha Vantage Economic Calendar as primary source
    Falls back to manual calendar if API unavailable
    """
    
    def __init__(self):
        # Try to import Alpha Vantage calendar
        try:
            from data.alphavantage_economic import AlphaVantageEconomicCalendar
            self.av_calendar = AlphaVantageEconomicCalendar()
            self.use_av = True
        except ImportError:
            self.av_calendar = None
            self.use_av = False
    
    async def get_upcoming_events(self, days_ahead: int = 30) -> List[CentralBankEvent]:
        """Get upcoming events from Alpha Vantage or manual calendar"""
        
        # Try Alpha Vantage first
        if self.use_av and self.av_calendar._has_premium:
            try:
                av_events = await self.av_calendar.get_central_bank_events(days_ahead)
                
                if av_events:
                    # Convert Alpha Vantage events to CentralBankEvent format
                    events = []
                    now = datetime.now()
                    end_date = now + timedelta(days=days_ahead)
                    for e in av_events:
                        event = CentralBankEvent(
                            bank=self._map_country_to_bank(e.country),
                            event_type=EventType.RATE_DECISION,
                            datetime=datetime.combine(e.date, datetime.min.time()),
                            timezone=e.timezone,
                            expected_rate=None,
                            actual_rate=None,
                            statement_summary=None,
                            policy_stance=None,
                            hawkish_score=50,
                            impact_forecast="high" if e.importance == 3 else "medium"
                        )
                        if now <= event.datetime <= end_date:
                            events.append(event)
                    
                    if events:
                        print(f"[CB Monitor] Using Alpha Vantage data: {len(events)} events found")
                        return sorted(events, key=lambda x: x.datetime)
            except Exception as e:
                print(f"[CB Monitor] Alpha Vantage error: {e}, using manual calendar")
        
        # Fallback to manual calendar
        return self._get_manual_events(days_ahead)
    
    def _map_country_to_bank(self, country: str) -> str:
        """Map country name to central bank abbreviation"""
        mapping = {
            'united states': 'FOMC',
            'euro zone': 'ECB',
            'united kingdom': 'BoE',
            'japan': 'BoJ',
            'canada': 'BoC',
            'australia': 'RBA',
            'switzerland': 'SNB'
        }
        return mapping.get(country.lower(), country.upper()[:3])
    
    def get_next_event(self) -> Optional[CentralBankEvent]:
        """Get next event (async wrapper)"""
        try:
            loop = asyncio.get_event_loop()
            events = loop.run_until_complete(self.get_upcoming_events(365))
            return events[0] if events else None
        except:
            # Fallback for non-async contexts
            events = self._get_manual_events(365)
            return events[0] if events else None
    
    # FOMC 2026 Schedule (manual fallback)
    FOMC_DATES = [
        # (Month, Day, Has Press Conference)
        (1, 28, True),   # Jan 28 - No change expected
        (3, 18, True),   # Mar 18 - Dot plot, key meeting
        (5, 6, True),    # May 6
        (6, 17, True),   # Jun 17 - Dot plot
        (7, 29, True),   # Jul 29
        (9, 16, True),   # Sep 16 - Dot plot
        (10, 28, True),  # Oct 28
        (12, 15, True),  # Dec 15 - Dot plot
    ]
    
    # ECB 2026 Schedule (first Thursday of month, except Jan/Aug)
    ECB_DATES = [
        (1, 29),   # Jan 29
        (3, 12),   # Mar 12
        (4, 16),   # Apr 16
        (6, 11),   # Jun 11
        (7, 23),   # Jul 23
        (9, 10),   # Sep 10
        (10, 22),  # Oct 22
        (12, 17),  # Dec 17
    ]
    
    # BoE 2026 Schedule
    BOE_DATES = [
        (2, 6),    # Feb 6
        (3, 20),   # Mar 20
        (5, 8),    # May 8
        (6, 19),   # Jun 19
        (8, 7),    # Aug 7
        (9, 18),   # Sep 18
        (11, 6),   # Nov 6
        (12, 18),  # Dec 18
    ]
    
    # BoJ 2026 Schedule (roughly quarterly)
    BOJ_DATES = [
        (1, 23),   # Jan 23
        (3, 18),   # Mar 18
        (4, 29),   # Apr 29
        (6, 19),   # Jun 19
        (7, 31),   # Jul 31
        (9, 18),   # Sep 18
        (10, 30),  # Oct 30
        (12, 18),  # Dec 18
    ]
    
    # RBA 2026 Schedule (first Tuesday of month, except Jan)
    RBA_DATES = [
        (2, 4),    # Feb 4
        (3, 4),    # Mar 4
        (4, 1),    # Apr 1
        (5, 6),    # May 6
        (6, 3),    # Jun 3
        (7, 8),    # Jul 8 (delayed)
        (8, 5),    # Aug 5
        (9, 2),    # Sep 2
        (10, 7),   # Oct 7
        (11, 4),   # Nov 4
        (12, 2),   # Dec 2
    ]
    
    # BoC 2026 Schedule (8 meetings/year, Wednesdays)
    BOC_DATES = [
        (1, 29),   # Jan 29
        (3, 12),   # Mar 12
        (4, 16),   # Apr 16
        (6, 4),    # Jun 4
        (7, 16),   # Jul 16
        (9, 3),    # Sep 3
        (10, 22),  # Oct 22
        (12, 10),  # Dec 10
    ]
    
    # SNB 2026 Schedule (quarterly - Mar, Jun, Sep, Dec)
    SNB_DATES = [
        (3, 20),   # Mar 20
        (6, 19),   # Jun 19
        (9, 18),   # Sep 18
        (12, 18),  # Dec 18
    ]
    
    def _get_manual_events(self, days_ahead: int = 30) -> List[CentralBankEvent]:
        """Get events from manual calendar (fallback)"""
        events = []
        now = datetime.now()
        end_date = now + timedelta(days=days_ahead)
        
        # Generate FOMC events
        for month, day, has_pc in self.FOMC_DATES:
            event_date = datetime(2026, month, day, 14, 0)  # 2:00 PM EST
            if now <= event_date <= end_date:
                events.append(CentralBankEvent(
                    bank="FOMC",
                    event_type=EventType.RATE_DECISION,
                    datetime=event_date,
                    timezone="EST",
                    expected_rate=None,
                    actual_rate=None,
                    statement_summary=None,
                    policy_stance=None,
                    hawkish_score=50,  # Neutral until known
                    impact_forecast="high"
                ))
        
        # Generate ECB events (8:15 AM CET)
        for month, day in self.ECB_DATES:
            event_date = datetime(2026, month, day, 8, 15)
            if now <= event_date <= end_date:
                events.append(CentralBankEvent(
                    bank="ECB",
                    event_type=EventType.RATE_DECISION,
                    datetime=event_date,
                    timezone="CET",
                    expected_rate=None,
                    actual_rate=None,
                    statement_summary=None,
                    policy_stance=None,
                    hawkish_score=50,
                    impact_forecast="high"
                ))
        
        # Generate BoE events (12:00 PM GMT)
        for month, day in self.BOE_DATES:
            event_date = datetime(2026, month, day, 12, 0)
            if now <= event_date <= end_date:
                events.append(CentralBankEvent(
                    bank="BoE",
                    event_type=EventType.RATE_DECISION,
                    datetime=event_date,
                    timezone="GMT",
                    expected_rate=None,
                    actual_rate=None,
                    statement_summary=None,
                    policy_stance=None,
                    hawkish_score=50,
                    impact_forecast="high"
                ))
        
        # Generate BoJ events (pre-market Japan time)
        for month, day in self.BOJ_DATES:
            event_date = datetime(2026, month, day, 3, 0)
            if now <= event_date <= end_date:
                events.append(CentralBankEvent(
                    bank="BoJ",
                    event_type=EventType.RATE_DECISION,
                    datetime=event_date,
                    timezone="JST",
                    expected_rate=None,
                    actual_rate=None,
                    statement_summary=None,
                    policy_stance=None,
                    hawkish_score=50,
                    impact_forecast="high"
                ))
        
        # Generate RBA events (14:30 AEDT)
        for month, day in self.RBA_DATES:
            event_date = datetime(2026, month, day, 14, 30)
            if now <= event_date <= end_date:
                events.append(CentralBankEvent(
                    bank="RBA",
                    event_type=EventType.RATE_DECISION,
                    datetime=event_date,
                    timezone="AEDT",
                    expected_rate=None,
                    actual_rate=None,
                    statement_summary=None,
                    policy_stance=None,
                    hawkish_score=50,
                    impact_forecast="high"
                ))
        
        # Generate BoC events (10:00 EST)
        for month, day in self.BOC_DATES:
            event_date = datetime(2026, month, day, 10, 0)
            if now <= event_date <= end_date:
                events.append(CentralBankEvent(
                    bank="BoC",
                    event_type=EventType.RATE_DECISION,
                    datetime=event_date,
                    timezone="EST",
                    expected_rate=None,
                    actual_rate=None,
                    statement_summary=None,
                    policy_stance=None,
                    hawkish_score=50,
                    impact_forecast="high"
                ))
        
        # Generate SNB events (08:30 CET)
        for month, day in self.SNB_DATES:
            event_date = datetime(2026, month, day, 8, 30)
            if now <= event_date <= end_date:
                events.append(CentralBankEvent(
                    bank="SNB",
                    event_type=EventType.RATE_DECISION,
                    datetime=event_date,
                    timezone="CET",
                    expected_rate=None,
                    actual_rate=None,
                    statement_summary=None,
                    policy_stance=None,
                    hawkish_score=50,
                    impact_forecast="high"
                ))
        
        return sorted(events, key=lambda x: x.datetime)


class SignalGenerator:
    """Generates trading signals from central bank events"""
    
    def __init__(self):
        self.pair_mappings = {
            'FOMC': ['EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD', 'USOIL'],
            'ECB': ['EURUSD', 'EURGBP', 'EURJPY', 'DAX', 'CAC40'],
            'BoE': ['GBPUSD', 'EURGBP', 'GBPJPY', 'FTSE100'],
            'BoJ': ['USDJPY', 'EURJPY', 'GBPJPY', 'Nikkei225'],
            'RBA': ['AUDUSD', 'AUDJPY', 'AUDNZD', 'ASX200'],
            'BoC': ['USDCAD', 'CADJPY', 'EURCAD', 'GBPCAD'],
            'SNB': ['USDCHF', 'EURCHF', 'CHFJPY', 'GBPCHF'],
        }
    
    def generate_signal(self, event: CentralBankEvent) -> TradingSignal:
        """Generate trading signal from central bank event"""
        
        # Determine direction based on hawkish score
        if event.hawkish_score >= 65:
            direction = "bearish" if event.bank == "FOMC" else "bullish"
            signal_type = "sell" if event.bank == "FOMC" else "buy"
            confidence = event.hawkish_score
        elif event.hawkish_score <= 35:
            direction = "bullish" if event.bank == "FOMC" else "bearish"
            signal_type = "buy" if event.bank == "FOMC" else "sell"
            confidence = 100 - event.hawkish_score
        else:
            direction = "neutral"
            signal_type = "hold"
            confidence = 50
        
        # Get affected pairs
        affected_pairs = self.pair_mappings.get(event.bank, ['EURUSD'])
        
        # Generate rationale
        rationale = self._generate_rationale(event, direction)
        
        # Calculate entry/stop/target (simplified)
        entry_zones = self._calculate_entry_zones(event, direction)
        stop_loss = 0.5  # 0.5% stop
        take_profit = 1.0  # 1% target (2:1 R:R)
        
        return TradingSignal(
            event=event,
            signal_type=signal_type,
            confidence=confidence,
            direction=direction,
            affected_pairs=affected_pairs,
            timeframe="intraday" if event.event_type == EventType.RATE_DECISION else "swing",
            entry_zones=entry_zones,
            stop_loss=stop_loss,
            take_profit=take_profit,
            rationale=rationale
        )
    
    def _generate_rationale(self, event: CentralBankEvent, direction: str) -> str:
        """Generate human-readable rationale"""
        if event.policy_stance == PolicyStance.HAWKISH:
            return f"{event.bank} delivered hawkish {event.event_type.value}. " \
                   f"Higher rates expected, {direction} for USD-pairs."
        elif event.policy_stance == PolicyStance.DOVISH:
            return f"{event.bank} delivered dovish {event.event_type.value}. " \
                   f"Rate cuts expected, {direction} for USD-pairs."
        else:
            return f"{event.bank} {event.event_type.value} - mixed signals. " \
                   f"Cautious approach warranted."
    
    def _calculate_entry_zones(self, event: CentralBankEvent, direction: str) -> List[Dict[str, float]]:
        """Calculate support/resistance entry zones"""
        # Simplified - in real implementation would use actual price data
        return [
            {'type': 'support', 'level': 0.0},
            {'type': 'resistance', 'level': 0.0}
        ]


class CentralBankMonitor:
    """
    Main monitoring engine for central bank events
    
    Features:
    - Track upcoming FOMC, ECB, BoE, BoJ meetings
    - Generate pre-event warnings
    - Real-time signal generation during events
    - Post-event analysis
    """
    
    def __init__(self, output_dir: str = './data/central_bank'):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.calendar = CentralBankCalendar()
        self.signal_generator = SignalGenerator()
        self.events_file = self.output_dir / 'events.json'
        self.signals_file = self.output_dir / 'signals.json'
    
    async def get_upcoming_events(self, days_ahead: int = 30) -> List[CentralBankEvent]:
        """Get list of upcoming central bank events (async)"""
        return await self.calendar.get_upcoming_events(days_ahead)
    
    async def get_next_event(self) -> Optional[CentralBankEvent]:
        """Get the next upcoming event (async)"""
        events = await self.get_upcoming_events(365)
        return events[0] if events else None
    
    def generate_pre_event_alert(self, event: CentralBankEvent) -> str:
        """Generate pre-event warning message"""
        delta = event.datetime - datetime.now()
        total_seconds = int(delta.total_seconds())
        
        if total_seconds <= 0:
            time_str = "due now / stale event"
        elif total_seconds >= 86400:
            time_str = f"{total_seconds // 86400} days"
        else:
            time_str = f"{total_seconds // 3600} hours"
        
        msg = f"""
🏦 CENTRAL BANK ALERT - {event.bank}

⏰ Event: {event.event_type.value.replace('_', ' ').title()}
📅 Date: {event.datetime.strftime('%A, %B %d, %Y')}
🕐 Time: {event.datetime.strftime('%H:%M')} {event.timezone}
⏳ Countdown: {time_str}

💥 Expected Impact: {event.impact_forecast.upper()}
📊 Affected Pairs: {', '.join(self.signal_generator.pair_mappings.get(event.bank, ['EURUSD']))}

⚠️ Trading Recommendations:
• Reduce position sizes before event
• Widen stop losses
• Consider staying flat during announcement
• Watch for volatility expansion

📈 Signal will be generated after statement release.
"""
        return msg
    
    def generate_signal_alert(self, signal: TradingSignal) -> str:
        """Generate trading signal alert"""
        event = signal.event
        
        msg = f"""
🚨 CENTRAL BANK TRADING SIGNAL - {event.bank}

📊 Signal: {signal.signal_type.upper()} {signal.direction.upper()}
🎯 Confidence: {signal.confidence:.0f}%
⏱️  Timeframe: {signal.timeframe.title()}

💱 Affected Pairs:
"""
        for pair in signal.affected_pairs[:3]:  # Top 3 pairs
            action = "SELL" if signal.signal_type == "sell" else "BUY"
            msg += f"   • {pair}: {action}\n"
        
        msg += f"""
📝 Rationale:
{signal.rationale}

⚠️ Risk Management:
• Stop Loss: {signal.stop_loss:.2f}%
• Take Profit: {signal.take_profit:.2f}%
• Risk/Reward: 1:2

💡 Next Steps:
• Wait for initial volatility to settle (5-15 min)
• Enter on pullback to support/resistance
• Scale out partial profits at 0.5%
• Trail stop to breakeven at +0.5%
"""
        return msg
    
    def save_events(self, events: List[CentralBankEvent]):
        """Save events to file"""
        data = [e.to_dict() for e in events]
        with open(self.events_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    def save_signals(self, signals: List[TradingSignal]):
        """Save signals to file"""
        data = [s.to_dict() for s in signals]
        with open(self.signals_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get data for dashboard display"""
        events = self.get_upcoming_events(90)
        
        return {
            'next_event': events[0].to_dict() if events else None,
            'upcoming_events_count': len(events),
            'events_by_bank': {
                'FOMC': len([e for e in events if e.bank == 'FOMC']),
                'ECB': len([e for e in events if e.bank == 'ECB']),
                'BoE': len([e for e in events if e.bank == 'BoE']),
                'BoJ': len([e for e in events if e.bank == 'BoJ']),
            },
            'next_30_days': [e.to_dict() for e in events[:5]]
        }


# CLI Interface
async def main_async():
    import argparse
    
    parser = argparse.ArgumentParser(description='Central Bank Event Monitor')
    parser.add_argument('--upcoming', action='store_true', help='Show upcoming events')
    parser.add_argument('--next', action='store_true', help='Show next event with alert')
    parser.add_argument('--dashboard', action='store_true', help='Show dashboard data')
    parser.add_argument('--days', type=int, default=30, help='Days to look ahead')
    
    args = parser.parse_args()
    
    monitor = CentralBankMonitor()
    
    if args.next:
        event = await monitor.get_next_event()
        if event:
            print(monitor.generate_pre_event_alert(event))
        else:
            print("No upcoming events found.")
    
    elif args.upcoming:
        events = await monitor.get_upcoming_events(args.days)
        print(f"\n🏦 Upcoming Central Bank Events (Next {args.days} Days)\n")
        print(f"{'Date':<15} {'Bank':<8} {'Type':<20} {'Impact':<10}")
        print("-" * 60)
        for e in events:
            print(f"{e.datetime.strftime('%b %d %H:%M'):<15} {e.bank:<8} "
                  f"{e.event_type.value:<20} {e.impact_forecast:<10}")
    
    elif args.dashboard:
        import json
        events = await monitor.get_upcoming_events(90)
        data = {
            'next_event': events[0].to_dict() if events else None,
            'upcoming_events_count': len(events),
            'events_by_bank': {
                'FOMC': len([e for e in events if e.bank == 'FOMC']),
                'ECB': len([e for e in events if e.bank == 'ECB']),
                'BoE': len([e for e in events if e.bank == 'BoE']),
                'BoJ': len([e for e in events if e.bank == 'BoJ']),
            },
            'next_30_days': [e.to_dict() for e in events[:5]]
        }
        print(json.dumps(data, indent=2))
    
    else:
        # Default: show next event
        event = await monitor.get_next_event()
        if event:
            print(monitor.generate_pre_event_alert(event))

if __name__ == "__main__":
    asyncio.run(main_async())
