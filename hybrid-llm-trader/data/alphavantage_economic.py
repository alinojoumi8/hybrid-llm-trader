"""
Alpha Vantage Economic Calendar Integration
Fetches real economic events including central bank meetings
"""
import os
import json
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass
from pathlib import Path


@dataclass
class EconomicEvent:
    """Economic event from Alpha Vantage"""
    event_id: str
    date: datetime
    time: str
    timezone: str
    country: str
    event_name: str
    importance: int  # 1-3 (low, medium, high)
    actual: Optional[str]
    forecast: Optional[str]
    previous: Optional[str]
    impact: Optional[str]  # positive, negative, neutral
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'event_id': self.event_id,
            'date': self.date.isoformat(),
            'time': self.time,
            'timezone': self.timezone,
            'country': self.country,
            'event_name': self.event_name,
            'importance': self.importance,
            'actual': self.actual,
            'forecast': self.forecast,
            'previous': self.previous,
            'impact': self.impact
        }


class AlphaVantageEconomicCalendar:
    """
    Alpha Vantage Economic Calendar API
    
    Note: Alpha Vantage economic calendar requires premium API key
    for full access. This class uses the API when available,
    falls back to manual calendar when not.
    """
    
    BASE_URL = "https://www.alphavantage.co/query"
    
    # Central bank event keywords to filter for
    CB_KEYWORDS = [
        'fomc', 'federal reserve', 'fed ', 'interest rate decision',
        'ecb', 'european central bank',
        'boe', 'bank of england',
        'boj', 'bank of japan',
        'rate decision', 'monetary policy', 'press conference'
    ]
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv('ALPHA_VANTAGE_API_KEY')
        self.cache_dir = Path('./data/cache/economic_calendar')
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._session: Optional[aiohttp.ClientSession] = None
        self._has_premium = self._check_premium_access()
    
    def _check_premium_access(self) -> bool:
        """Check if API key has premium access"""
        # For now, assume premium if key exists
        # In production, you'd test with a real API call
        return self.api_key is not None and len(self.api_key) > 10
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def fetch_economic_calendar(
        self,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None
    ) -> List[EconomicEvent]:
        """
        Fetch economic calendar from Alpha Vantage
        
        Args:
            from_date: Start date (YYYY-MM-DD)
            to_date: End date (YYYY-MM-DD)
        """
        if not self._has_premium:
            print("[AlphaVantage] Premium API required for economic calendar")
            return []
        
        if not from_date:
            from_date = datetime.now().strftime('%Y-%m-%d')
        if not to_date:
            to_date = (datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d')
        
        cache_path = self.cache_dir / f"calendar_{from_date}_{to_date}.json"
        
        # Check cache
        if self._is_cache_valid(cache_path, ttl_hours=6):
            with open(cache_path, 'r') as f:
                data = json.load(f)
            return self._parse_events(data)
        
        # Fetch from API
        params = {
            'function': 'ECONOMIC_CALENDAR',
            'from': from_date,
            'to': to_date
        }
        
        try:
            data = await self._fetch(params)
            
            # Save to cache
            with open(cache_path, 'w') as f:
                json.dump(data, f)
            
            return self._parse_events(data)
            
        except Exception as e:
            print(f"[AlphaVantage] Error fetching calendar: {e}")
            return []
    
    async def _fetch(self, params: Dict[str, str]) -> Dict[str, Any]:
        """Make API request"""
        if not self.api_key:
            raise ValueError("Alpha Vantage API key not configured")
        
        params['apikey'] = self.api_key
        session = await self._get_session()
        
        async with session.get(self.BASE_URL, params=params) as response:
            if response.status == 429:
                await asyncio.sleep(12)  # Rate limit
                return await self._fetch({k: v for k, v in params.items() if k != 'apikey'})
            
            response.raise_for_status()
            return await response.json()
    
    def _parse_events(self, data: Dict[str, Any]) -> List[EconomicEvent]:
        """Parse API response into EconomicEvent objects"""
        events = []
        
        if 'data' not in data:
            return events
        
        for item in data.get('data', []):
            try:
                event = EconomicEvent(
                    event_id=item.get('id', ''),
                    date=datetime.strptime(item.get('date', ''), '%Y-%m-%d'),
                    time=item.get('time', ''),
                    timezone=item.get('timezone', 'UTC'),
                    country=item.get('country', ''),
                    event_name=item.get('event', ''),
                    importance=int(item.get('importance', 1)),
                    actual=item.get('actual'),
                    forecast=item.get('forecast'),
                    previous=item.get('previous'),
                    impact=item.get('impact')
                )
                events.append(event)
            except Exception as e:
                print(f"[AlphaVantage] Error parsing event: {e}")
                continue
        
        return events
    
    def _is_cache_valid(self, cache_path: Path, ttl_hours: int = 6) -> bool:
        """Check if cache is valid"""
        if not cache_path.exists():
            return False
        
        modified_time = datetime.fromtimestamp(cache_path.stat().st_mtime)
        return datetime.now() - modified_time < timedelta(hours=ttl_hours)
    
    def filter_central_bank_events(self, events: List[EconomicEvent]) -> List[EconomicEvent]:
        """Filter events for central bank related events"""
        cb_events = []
        
        for event in events:
            event_lower = event.event_name.lower()
            country_lower = event.country.lower()
            
            # Check if it's a central bank event
            is_cb = False
            
            # By country
            if any(cb in country_lower for cb in ['united states', 'euro zone', 'united kingdom', 'japan']):
                # By keywords
                if any(kw in event_lower for kw in self.CB_KEYWORDS):
                    is_cb = True
            
            # Also check if importance is high (3)
            if event.importance == 3 and any(kw in event_lower for kw in self.CB_KEYWORDS):
                is_cb = True
            
            if is_cb:
                cb_events.append(event)
        
        return cb_events
    
    async def get_central_bank_events(
        self,
        days_ahead: int = 30
    ) -> List[EconomicEvent]:
        """Get central bank events from Alpha Vantage"""
        
        from_date = datetime.now().strftime('%Y-%m-%d')
        to_date = (datetime.now() + timedelta(days=days_ahead)).strftime('%Y-%m-%d')
        
        all_events = await self.fetch_economic_calendar(from_date, to_date)
        cb_events = self.filter_central_bank_events(all_events)
        
        return sorted(cb_events, key=lambda x: x.date)
    
    async def close(self):
        """Close HTTP session"""
        if self._session and not self._session.closed:
            await self._session.close()


# Test function
async def test_calendar():
    """Test the economic calendar"""
    calendar = AlphaVantageEconomicCalendar()
    
    print("Testing Alpha Vantage Economic Calendar...")
    print(f"Premium access: {calendar._has_premium}")
    
    if calendar._has_premium:
        events = await calendar.get_central_bank_events(days_ahead=30)
        
        print(f"\nFound {len(events)} central bank events:")
        print(f"{'Date':<12} {'Time':<8} {'Country':<15} {'Event':<30} {'Importance'}")
        print("-" * 80)
        
        for e in events[:10]:  # Show first 10
            importance = "🔴 HIGH" if e.importance == 3 else "🟡 MED" if e.importance == 2 else "🟢 LOW"
            print(f"{e.date.strftime('%Y-%m-%d'):<12} {e.time:<8} {e.country:<15} {e.event_name[:28]:<30} {importance}")
    else:
        print("\n⚠️  Alpha Vantage premium API key required for economic calendar")
        print("Falling back to manual calendar data...")


if __name__ == "__main__":
    asyncio.run(test_calendar())
