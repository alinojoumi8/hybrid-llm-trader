"""
COT (Commitment of Traders) Data Provider
Integrates with Market Intelligence OS database
"""
import os
import sqlite3
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass
from pathlib import Path
import json


@dataclass
class COTReport:
    """COT report data structure"""
    symbol: str
    report_date: datetime
    
    # Commercial (Smart Money)
    commercial_long: int
    commercial_short: int
    commercial_spreading: int
    
    # Non-Commercial (Large Speculators)
    non_commercial_long: int
    non_commercial_short: int
    non_commercial_spreading: int
    
    # Non-Reportable (Small Traders)
    non_reportable_long: int
    non_reportable_short: int
    
    @property
    def commercial_net(self) -> int:
        """Commercial net position (long - short)"""
        return self.commercial_long - self.commercial_short
    
    @property
    def non_commercial_net(self) -> int:
        """Non-commercial net position"""
        return self.non_commercial_long - self.non_commercial_short
    
    @property
    def total_open_interest(self) -> int:
        """Total open interest"""
        return (self.commercial_long + self.commercial_short +
                self.non_commercial_long + self.non_commercial_short +
                self.non_reportable_long + self.non_reportable_short)
    
    @property
    def commercial_pct_long(self) -> float:
        """Percentage of commercial long positions"""
        total = self.commercial_long + self.commercial_short
        return (self.commercial_long / total * 100) if total > 0 else 0
    
    @property
    def commercial_pct_short(self) -> float:
        """Percentage of commercial short positions"""
        total = self.commercial_long + self.commercial_short
        return (self.commercial_short / total * 100) if total > 0 else 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'report_date': self.report_date.isoformat(),
            'commercial': {
                'long': self.commercial_long,
                'short': self.commercial_short,
                'net': self.commercial_net,
                'pct_long': round(self.commercial_pct_long, 2),
                'pct_short': round(self.commercial_pct_short, 2)
            },
            'non_commercial': {
                'long': self.non_commercial_long,
                'short': self.non_commercial_short,
                'net': self.non_commercial_net
            },
            'total_open_interest': self.total_open_interest
        }


@dataclass
class COTSignal:
    """Generated COT trading signal"""
    symbol: str
    signal_date: datetime
    signal_type: str  # 'bullish', 'bearish', 'neutral'
    strength: float  # 0.0 to 1.0
    reason: str
    
    # Detailed analysis
    commercial_extreme: bool
    commercial_extreme_type: Optional[str]  # 'long', 'short'
    commercial_extreme_pct: float


class COTDataProvider:
    """COT data provider with Market Intelligence OS integration"""
    
    # Symbol mappings (COT codes to trading symbols)
    COT_SYMBOLS = {
        'GOLD': 'XAUUSD',
        'SILVER': 'XAGUSD',
        'USD_INDEX': 'DXY',
        'CRUDE_OIL': 'USOIL',
        'COPPER': 'COPPER',
        'NATURAL_GAS': 'NATGAS',
        'CORN': 'CORN',
        'WHEAT': 'WHEAT',
        'SOYBEANS': 'SOYBEANS',
        'EUR': 'EURUSD',
        'GBP': 'GBPUSD',
        'JPY': 'USDJPY',
        'CAD': 'USDCAD',
        'AUD': 'AUDUSD',
        'CHF': 'USDCHF',
        'NZD': 'NZDUSD',
        'BTC': 'BTCUSD'
    }
    
    # Extreme positioning thresholds
    EXTREME_LONG_THRESHOLD = 65.0   # Commercials >65% long = extreme
    EXTREME_SHORT_THRESHOLD = 65.0  # Commercials >65% short = extreme
    
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.getenv('MARKET_INTEL_DB_PATH', './data/market_intel.db')
        self.cache_dir = Path('./data/cache/cot')
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def get_latest_report(self, symbol: str) -> Optional[COTReport]:
        """Get the most recent COT report for a symbol"""
        # Try database first
        if Path(self.db_path).exists():
            try:
                conn = self._get_connection()
                cursor = conn.cursor()
                
                # Look for COT reports table
                cursor.execute("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name LIKE '%cot%' OR name LIKE '%commitment%'
                """)
                tables = cursor.fetchall()
                
                # Try to find data in various table formats
                for table in tables:
                    table_name = table[0]
                    try:
                        cursor.execute(f"""
                            SELECT * FROM {table_name}
                            WHERE symbol = ? OR instrument = ?
                            ORDER BY report_date DESC
                            LIMIT 1
                        """, (symbol, symbol))
                        row = cursor.fetchone()
                        if row:
                            return self._parse_report_row(row, symbol)
                    except:
                        continue
                
                conn.close()
            except Exception as e:
                print(f"Database query error: {e}")
        
        # Fallback to mock data for demo
        return self._get_mock_report(symbol)
    
    def _parse_report_row(self, row: sqlite3.Row, symbol: str) -> COTReport:
        """Parse database row into COTReport"""
        row_dict = dict(row)
        
        return COTReport(
            symbol=symbol,
            report_date=datetime.fromisoformat(row_dict.get('report_date', datetime.now().isoformat())),
            commercial_long=int(row_dict.get('commercial_long', 0)),
            commercial_short=int(row_dict.get('commercial_short', 0)),
            commercial_spreading=int(row_dict.get('commercial_spreading', 0)),
            non_commercial_long=int(row_dict.get('non_commercial_long', 0)),
            non_commercial_short=int(row_dict.get('non_commercial_short', 0)),
            non_commercial_spreading=int(row_dict.get('non_commercial_spreading', 0)),
            non_reportable_long=int(row_dict.get('non_reportable_long', 0)),
            non_reportable_short=int(row_dict.get('non_reportable_short', 0))
        )
    
    def _get_mock_report(self, symbol: str) -> COTReport:
        """Generate mock COT data for demo purposes"""
        import hashlib
        
        # Generate consistent mock data based on symbol
        hash_val = int(hashlib.md5(symbol.encode()).hexdigest(), 16)
        
        # Commercial positioning (smart money)
        commercial_long = 50000 + (hash_val % 30000)
        commercial_short = 20000 + (hash_val % 20000)
        
        # Non-commercial (speculators)
        non_commercial_long = 30000 + (hash_val % 25000)
        non_commercial_short = 45000 + (hash_val % 20000)
        
        return COTReport(
            symbol=symbol,
            report_date=datetime.now() - timedelta(days=3),  # COT is delayed
            commercial_long=commercial_long,
            commercial_short=commercial_short,
            commercial_spreading=5000,
            non_commercial_long=non_commercial_long,
            non_commercial_short=non_commercial_short,
            non_commercial_spreading=3000,
            non_reportable_long=15000,
            non_reportable_short=12000
        )
    
    def generate_signal(self, report: COTReport) -> COTSignal:
        """Generate trading signal from COT report"""
        
        # Check for extreme commercial positioning
        commercial_pct_long = report.commercial_pct_long
        commercial_pct_short = report.commercial_pct_short
        
        is_extreme_long = commercial_pct_long > self.EXTREME_LONG_THRESHOLD
        is_extreme_short = commercial_pct_short > self.EXTREME_SHORT_THRESHOLD
        
        # Generate signal
        if is_extreme_long:
            signal_type = 'bullish'
            strength = (commercial_pct_long - self.EXTREME_LONG_THRESHOLD) / 35.0
            reason = f"Commercials extremely long ({commercial_pct_long:.1f}%) - smart money buying"
            extreme_type = 'long'
            extreme_pct = commercial_pct_long
        elif is_extreme_short:
            signal_type = 'bearish'
            strength = (commercial_pct_short - self.EXTREME_SHORT_THRESHOLD) / 35.0
            reason = f"Commercials extremely short ({commercial_pct_short:.1f}%) - smart money selling"
            extreme_type = 'short'
            extreme_pct = commercial_pct_short
        else:
            signal_type = 'neutral'
            strength = 0.0
            reason = f"Commercial positioning normal ({commercial_pct_long:.1f}% long)"
            extreme_type = None
            extreme_pct = 0.0
        
        # Cap strength at 1.0
        strength = min(strength, 1.0)
        
        return COTSignal(
            symbol=report.symbol,
            signal_date=datetime.now(),
            signal_type=signal_type,
            strength=strength,
            reason=reason,
            commercial_extreme=is_extreme_long or is_extreme_short,
            commercial_extreme_type=extreme_type,
            commercial_extreme_pct=extreme_pct
        )
    
    def get_signal_for_symbol(self, symbol: str) -> Optional[COTSignal]:
        """Get COT signal for a symbol"""
        report = self.get_latest_report(symbol)
        if report:
            return self.generate_signal(report)
        return None
    
    def get_all_signals(self) -> Dict[str, COTSignal]:
        """Get COT signals for all tracked symbols"""
        signals = {}
        for cot_symbol, trading_symbol in self.COT_SYMBOLS.items():
            signal = self.get_signal_for_symbol(trading_symbol)
            if signal:
                signals[trading_symbol] = signal
        return signals


# Global instance
_cot_provider: Optional[COTDataProvider] = None


def get_cot_provider(db_path: Optional[str] = None) -> COTDataProvider:
    """Get or create global COT data provider"""
    global _cot_provider
    if _cot_provider is None:
        _cot_provider = COTDataProvider(db_path)
    return _cot_provider
