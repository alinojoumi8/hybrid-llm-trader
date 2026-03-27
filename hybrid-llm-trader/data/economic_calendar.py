"""
Economic Calendar Data Provider
Fetches and manages macroeconomic events
"""
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass, field
from pathlib import Path
import hashlib


@dataclass
class EconomicEvent:
    """Economic calendar event"""
    name: str
    currency: str
    timestamp: datetime
    impact: str  # 'HIGH', 'MEDIUM', 'LOW'
    forecast: Optional[float] = None
    previous: Optional[float] = None
    actual: Optional[float] = None
    
    # Historical analysis
    typical_volatility: float = 0.0  # Avg price movement %
    historical_bias: str = "neutral"  # 'bullish', 'bearish', 'neutral' for gold
    
    def is_upcoming(self, hours: int = 48) -> bool:
        """Check if event is within the next N hours"""
        time_until = self.timestamp - datetime.now()
        return timedelta(0) < time_until <= timedelta(hours=hours)
    
    def is_high_impact(self) -> bool:
        return self.impact == "HIGH"
    
    def surprise_direction(self) -> Optional[str]:
        """Determine if actual was above/below forecast"""
        if self.actual is None or self.forecast is None:
            return None
        if self.actual > self.forecast:
            return "above"
        elif self.actual < self.forecast:
            return "below"
        return "in_line"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'currency': self.currency,
            'timestamp': self.timestamp.isoformat(),
            'impact': self.impact,
            'forecast': self.forecast,
            'previous': self.previous,
            'actual': self.actual,
            'typical_volatility': self.typical_volatility,
            'historical_bias': self.historical_bias
        }


class EconomicCalendarProvider:
    """
    Economic Calendar Data Provider
    
    Tracks major macro events:
    - FOMC rate decisions
    - Non-Farm Payrolls (NFP)
    - CPI inflation reports
    - GDP releases
    - ECB/BOE/BOJ decisions
    """
    
    # Event configurations with historical impact on gold
    EVENT_CONFIG = {
        'FOMC Rate Decision': {
            'impact': 'HIGH',
            'currency': 'USD',
            'typical_volatility': 1.5,
            'gold_bias': 'depends'  # Rate cut = bullish, hike = bearish
        },
        'Non-Farm Payrolls': {
            'impact': 'HIGH',
            'currency': 'USD',
            'typical_volatility': 1.2,
            'gold_bias': 'inverse'  # Strong NFP = USD up = Gold down
        },
        'CPI MoM': {
            'impact': 'HIGH',
            'currency': 'USD',
            'typical_volatility': 1.3,
            'gold_bias': 'inverse'  # High CPI = rate hike fears = Gold down short-term
        },
        'CPI YoY': {
            'impact': 'HIGH',
            'currency': 'USD',
            'typical_volatility': 1.3,
            'gold_bias': 'inverse'
        },
        'GDP QoQ': {
            'impact': 'MEDIUM',
            'currency': 'USD',
            'typical_volatility': 0.8,
            'gold_bias': 'inverse'
        },
        'Unemployment Rate': {
            'impact': 'HIGH',
            'currency': 'USD',
            'typical_volatility': 1.0,
            'gold_bias': 'direct'  # High unemployment = dovish Fed = Gold up
        },
        'ECB Rate Decision': {
            'impact': 'HIGH',
            'currency': 'EUR',
            'typical_volatility': 1.0,
            'gold_bias': 'depends'
        },
        'BoE Rate Decision': {
            'impact': 'MEDIUM',
            'currency': 'GBP',
            'typical_volatility': 0.8,
            'gold_bias': 'depends'
        }
    }
    
    def __init__(self):
        self.cache_dir = Path('./data/cache/economic_calendar')
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.events: List[EconomicEvent] = []
        self._load_mock_events()
    
    def _load_mock_events(self):
        """Generate mock economic calendar for demo"""
        now = datetime.now()
        
        # Generate events for next 30 days
        mock_events = [
            # FOMC events
            {
                'name': 'FOMC Rate Decision',
                'date_offset': 5,
                'forecast': 5.25,
                'previous': 5.50
            },
            {
                'name': 'Non-Farm Payrolls',
                'date_offset': 3,
                'forecast': 200.0,
                'previous': 180.0
            },
            {
                'name': 'CPI MoM',
                'date_offset': 7,
                'forecast': 0.3,
                'previous': 0.2
            },
            {
                'name': 'CPI YoY',
                'date_offset': 7,
                'forecast': 3.2,
                'previous': 3.4
            },
            {
                'name': 'Unemployment Rate',
                'date_offset': 3,
                'forecast': 3.8,
                'previous': 3.7
            },
            {
                'name': 'GDP QoQ',
                'date_offset': 12,
                'forecast': 2.1,
                'previous': 2.4
            },
            {
                'name': 'ECB Rate Decision',
                'date_offset': 10,
                'forecast': 4.0,
                'previous': 4.0
            }
        ]
        
        for event_data in mock_events:
            config = self.EVENT_CONFIG.get(event_data['name'], {})
            event_date = now + timedelta(days=event_data['date_offset'])
            
            event = EconomicEvent(
                name=event_data['name'],
                currency=config.get('currency', 'USD'),
                timestamp=event_date,
                impact=config.get('impact', 'MEDIUM'),
                forecast=event_data.get('forecast'),
                previous=event_data.get('previous'),
                typical_volatility=config.get('typical_volatility', 0.5),
                historical_bias=self._get_gold_bias(config.get('gold_bias'), event_data)
            )
            self.events.append(event)
        
        # Sort by timestamp
        self.events.sort(key=lambda x: x.timestamp)
    
    def _get_gold_bias(self, bias_type: str, event_data: Dict) -> str:
        """Determine gold bias based on event and forecast vs previous"""
        if bias_type == 'depends':
            # For rate decisions, compare forecast to previous
            if 'Rate Decision' in event_data.get('name', ''):
                forecast = event_data.get('forecast', 0)
                previous = event_data.get('previous', 0)
                if forecast < previous:
                    return 'bullish'  # Rate cut = bullish for gold
                elif forecast > previous:
                    return 'bearish'
            return 'neutral'
        elif bias_type == 'inverse':
            # Strong data = USD up = Gold down (bearish)
            forecast = event_data.get('forecast', 0)
            previous = event_data.get('previous', 0)
            if forecast > previous:
                return 'bearish'
            elif forecast < previous:
                return 'bullish'
            return 'neutral'
        elif bias_type == 'direct':
            # High unemployment = dovish = Gold up
            forecast = event_data.get('forecast', 0)
            previous = event_data.get('previous', 0)
            if forecast > previous:
                return 'bullish'
            elif forecast < previous:
                return 'bearish'
            return 'neutral'
        return 'neutral'
    
    def get_upcoming_events(self, hours: int = 48) -> List[EconomicEvent]:
        """Get events within the next N hours"""
        return [e for e in self.events if e.is_upcoming(hours)]
    
    def get_high_impact_events(self, hours: int = 48) -> List[EconomicEvent]:
        """Get high impact events within the next N hours"""
        return [e for e in self.events if e.is_upcoming(hours) and e.is_high_impact()]
    
    def get_next_major_event(self) -> Optional[EconomicEvent]:
        """Get the next major (HIGH impact) event"""
        upcoming = self.get_high_impact_events(hours=168)  # Next 7 days
        return upcoming[0] if upcoming else None
    
    def is_event_risk_period(self, hours_before: int = 24) -> bool:
        """Check if we're in a period before major events"""
        return len(self.get_high_impact_events(hours_before)) > 0
    
    def get_volatility_expectation(self) -> float:
        """Get expected volatility from upcoming events"""
        events = self.get_high_impact_events(hours=48)
        if not events:
            return 0.5  # Low volatility expected
        return max(e.typical_volatility for e in events) / 2  # Scale 0-1
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'events': [e.to_dict() for e in self.events],
            'upcoming_48h': [e.to_dict() for e in self.get_upcoming_events(48)],
            'high_impact_48h': [e.to_dict() for e in self.get_high_impact_events(48)]
        }


# Global instance
_economic_calendar: Optional[EconomicCalendarProvider] = None


def get_economic_calendar() -> EconomicCalendarProvider:
    """Get or create global economic calendar"""
    global _economic_calendar
    if _economic_calendar is None:
        _economic_calendar = EconomicCalendarProvider()
    return _economic_calendar
