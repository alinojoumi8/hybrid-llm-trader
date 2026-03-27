"""
Market data provider using Alpha Vantage API
"""
import os
import json
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass
from pathlib import Path
import sqlite3


@dataclass
class PriceData:
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'timestamp': self.timestamp.isoformat(),
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'volume': self.volume
        }


@dataclass
class TechnicalIndicators:
    symbol: str
    timestamp: datetime
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    ema_12: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_lower: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'timestamp': self.timestamp.isoformat(),
            'rsi': self.rsi,
            'macd': self.macd,
            'macd_signal': self.macd_signal,
            'sma_20': self.sma_20,
            'sma_50': self.sma_50,
            'ema_12': self.ema_12,
            'bb_upper': self.bb_upper,
            'bb_lower': self.bb_lower
        }


class MarketDataProvider:
    """Alpha Vantage market data provider with caching"""
    
    BASE_URL = "https://www.alphavantage.co/query"
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv('ALPHA_VANTAGE_API_KEY')
        self.cache_dir = Path('./data/cache/market')
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    def _get_cache_path(self, symbol: str, function: str) -> Path:
        """Get cache file path for a symbol and function"""
        safe_symbol = symbol.replace('/', '_')
        return self.cache_dir / f"{safe_symbol}_{function}.json"
    
    def _is_cache_valid(self, cache_path: Path, ttl_hours: int = 24) -> bool:
        """Check if cache is still valid"""
        if not cache_path.exists():
            return False
        
        modified_time = datetime.fromtimestamp(cache_path.stat().st_mtime)
        return datetime.now() - modified_time < timedelta(hours=ttl_hours)
    
    async def _fetch(self, params: Dict[str, str]) -> Dict[str, Any]:
        """Make API request to Alpha Vantage"""
        if not self.api_key:
            raise ValueError("Alpha Vantage API key not configured")
        
        params['apikey'] = self.api_key
        session = await self._get_session()
        
        async with session.get(self.BASE_URL, params=params) as response:
            if response.status == 429:
                # Rate limited - wait and retry
                await asyncio.sleep(12)  # Free tier: 5 calls per minute
                return await self._fetch({k: v for k, v in params.items() if k != 'apikey'})
            
            response.raise_for_status()
            return await response.json()
    
    async def get_intraday(self, symbol: str, interval: str = "5min", 
                           months: int = 1) -> List[PriceData]:
        """Get intraday price data"""
        cache_path = self._get_cache_path(symbol, f"intraday_{interval}")
        
        if self._is_cache_valid(cache_path):
            with open(cache_path, 'r') as f:
                data = json.load(f)
        else:
            params = {
                'function': 'TIME_SERIES_INTRADAY',
                'symbol': symbol,
                'interval': interval,
                'outputsize': 'full',
                'datatype': 'json'
            }
            data = await self._fetch(params)
            
            with open(cache_path, 'w') as f:
                json.dump(data, f)
        
        # Parse response
        time_series_key = f"Time Series ({interval})"
        if time_series_key not in data:
            return []
        
        results = []
        for timestamp_str, values in data[time_series_key].items():
            results.append(PriceData(
                symbol=symbol,
                timestamp=datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S'),
                open=float(values['1. open']),
                high=float(values['2. high']),
                low=float(values['3. low']),
                close=float(values['4. close']),
                volume=int(values['5. volume'])
            ))
        
        return sorted(results, key=lambda x: x.timestamp, reverse=True)
    
    async def get_daily(self, symbol: str, outputsize: str = "compact") -> List[PriceData]:
        """Get daily price data"""
        cache_path = self._get_cache_path(symbol, "daily")
        
        if self._is_cache_valid(cache_path):
            with open(cache_path, 'r') as f:
                data = json.load(f)
        else:
            params = {
                'function': 'TIME_SERIES_DAILY',
                'symbol': symbol,
                'outputsize': outputsize,
                'datatype': 'json'
            }
            data = await self._fetch(params)
            
            with open(cache_path, 'w') as f:
                json.dump(data, f)
        
        if 'Time Series (Daily)' not in data:
            return []
        
        results = []
        for date_str, values in data['Time Series (Daily)'].items():
            results.append(PriceData(
                symbol=symbol,
                timestamp=datetime.strptime(date_str, '%Y-%m-%d'),
                open=float(values['1. open']),
                high=float(values['2. high']),
                low=float(values['3. low']),
                close=float(values['4. close']),
                volume=int(values['5. volume'])
            ))
        
        return sorted(results, key=lambda x: x.timestamp, reverse=True)
    
    async def get_quote(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get real-time quote"""
        # Return mock data if no API key
        if not self.api_key:
            return self._get_mock_quote(symbol)
        
        try:
            params = {
                'function': 'GLOBAL_QUOTE',
                'symbol': symbol
            }
            data = await self._fetch(params)
            
            if 'Global Quote' not in data:
                return self._get_mock_quote(symbol)
            
            quote = data['Global Quote']
            return {
                'symbol': quote.get('01. symbol'),
                'price': float(quote.get('05. price', 0)),
                'change': float(quote.get('09. change', 0)),
                'change_percent': quote.get('10. change percent', '0%'),
                'volume': int(quote.get('06. volume', 0)),
                'timestamp': datetime.now().isoformat()
            }
        except Exception:
            return self._get_mock_quote(symbol)
    
    def _get_mock_quote(self, symbol: str) -> Dict[str, Any]:
        """Generate mock quote for demo purposes"""
        import hashlib
        hash_val = int(hashlib.md5(symbol.encode()).hexdigest(), 16)
        
        # Generate consistent mock price based on symbol
        base_prices = {
            'BTCUSD': 45000, 'XAUUSD': 2000, 'XAGUSD': 24,
            'EURUSD': 1.08, 'GBPUSD': 1.26, 'USDCAD': 1.35,
            'USDJPY': 148, 'AUDUSD': 0.65, 'SPY': 480,
            'AAPL': 185, 'GOOGL': 140, 'MSFT': 420
        }
        
        base = base_prices.get(symbol.upper(), 100)
        variation = (hash_val % 20) - 10  # -10% to +10%
        price = base * (1 + variation / 100)
        
        return {
            'symbol': symbol,
            'price': round(price, 2),
            'change': round(price * 0.01, 2),
            'change_percent': '1.0%',
            'volume': 1000000 + (hash_val % 9000000),
            'timestamp': datetime.now().isoformat(),
            'mock': True
        }
    
    async def get_rsi(self, symbol: str, interval: str = "daily", 
                      time_period: int = 14) -> Optional[float]:
        """Get RSI technical indicator"""
        if not self.api_key:
            return self._get_mock_rsi(symbol)
        
        try:
            params = {
                'function': 'RSI',
                'symbol': symbol,
                'interval': interval,
                'time_period': str(time_period),
                'series_type': 'close'
            }
            data = await self._fetch(params)
            
            tech_key = f"Technical Analysis: RSI"
            if tech_key not in data or not data[tech_key]:
                return self._get_mock_rsi(symbol)
            
            # Get most recent value
            latest_date = max(data[tech_key].keys())
            return float(data[tech_key][latest_date]['RSI'])
        except Exception:
            return self._get_mock_rsi(symbol)
    
    def _get_mock_rsi(self, symbol: str) -> float:
        """Generate mock RSI value"""
        import hashlib
        hash_val = int(hashlib.md5(symbol.encode()).hexdigest(), 16)
        # Return RSI between 25 and 75
        return 25 + (hash_val % 50)
    
    async def get_macd(self, symbol: str, interval: str = "daily") -> Dict[str, float]:
        """Get MACD technical indicator"""
        params = {
            'function': 'MACD',
            'symbol': symbol,
            'interval': interval,
            'series_type': 'close'
        }
        data = await self._fetch(params)
        
        tech_key = "Technical Analysis: MACD"
        if tech_key not in data or not data[tech_key]:
            return {}
        
        latest_date = max(data[tech_key].keys())
        values = data[tech_key][latest_date]
        
        return {
            'macd': float(values.get('MACD', 0)),
            'signal': float(values.get('MACD_Signal', 0)),
            'hist': float(values.get('MACD_Hist', 0))
        }
    
    async def close(self):
        """Close the HTTP session"""
        if self._session and not self._session.closed:
            await self._session.close()
    
    def calculate_indicators(self, prices: List[PriceData]) -> TechnicalIndicators:
        """Calculate technical indicators from price data"""
        if len(prices) < 50:
            return TechnicalIndicators(
                symbol=prices[0].symbol if prices else "",
                timestamp=datetime.now()
            )
        
        closes = [p.close for p in prices]
        
        # Calculate RSI
        rsi = self._calculate_rsi(closes, 14)
        
        # Calculate SMAs
        sma_20 = sum(closes[:20]) / 20 if len(closes) >= 20 else None
        sma_50 = sum(closes[:50]) / 50 if len(closes) >= 50 else None
        
        # Calculate EMA 12
        ema_12 = self._calculate_ema(closes, 12)
        
        # Calculate Bollinger Bands
        bb_upper, bb_lower = self._calculate_bollinger_bands(closes, 20)
        
        # Calculate MACD
        macd, signal = self._calculate_macd(closes)
        
        return TechnicalIndicators(
            symbol=prices[0].symbol,
            timestamp=prices[0].timestamp,
            rsi=rsi,
            macd=macd,
            macd_signal=signal,
            sma_20=sma_20,
            sma_50=sma_50,
            ema_12=ema_12,
            bb_upper=bb_upper,
            bb_lower=bb_lower
        )
    
    def _calculate_rsi(self, closes: List[float], period: int = 14) -> Optional[float]:
        """Calculate RSI manually"""
        if len(closes) < period + 1:
            return None
        
        gains = []
        losses = []
        
        for i in range(1, period + 1):
            change = closes[i-1] - closes[i]  # Reversed because prices are newest first
            if change > 0:
                gains.append(change)
                losses.append(0)
            else:
                gains.append(0)
                losses.append(abs(change))
        
        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))
    
    def _calculate_ema(self, closes: List[float], period: int) -> Optional[float]:
        """Calculate EMA"""
        if len(closes) < period:
            return None
        
        multiplier = 2 / (period + 1)
        ema = sum(closes[-period:]) / period  # Start with SMA
        
        # Reversed iteration (oldest to newest)
        for close in reversed(closes[:-period]):
            ema = (close * multiplier) + (ema * (1 - multiplier))
        
        return ema
    
    def _calculate_bollinger_bands(self, closes: List[float], 
                                    period: int = 20) -> tuple:
        """Calculate Bollinger Bands"""
        if len(closes) < period:
            return None, None
        
        sma = sum(closes[:period]) / period
        variance = sum((c - sma) ** 2 for c in closes[:period]) / period
        std_dev = variance ** 0.5
        
        upper = sma + (2 * std_dev)
        lower = sma - (2 * std_dev)
        
        return upper, lower
    
    def _calculate_macd(self, closes: List[float]) -> tuple:
        """Calculate MACD"""
        if len(closes) < 26:
            return None, None
        
        ema_12 = self._calculate_ema(closes, 12)
        ema_26 = self._calculate_ema(closes, 26)
        
        if ema_12 is None or ema_26 is None:
            return None, None
        
        macd = ema_12 - ema_26
        # Simplified signal line (9-day EMA of MACD)
        signal = macd * 0.2  # Approximation
        
        return macd, signal


# Global instance
_market_data_provider: Optional[MarketDataProvider] = None


def get_market_data_provider(api_key: Optional[str] = None) -> MarketDataProvider:
    """Get or create global market data provider instance"""
    global _market_data_provider
    if _market_data_provider is None:
        _market_data_provider = MarketDataProvider(api_key)
    return _market_data_provider
