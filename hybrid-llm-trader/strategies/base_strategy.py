"""
Base Strategy class
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List
from datetime import datetime

from engine import TradingDecision


class BaseStrategy(ABC):
    """Base class for trading strategies"""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.signals: List[Dict[str, Any]] = []
    
    @abstractmethod
    async def generate_signals(self, symbol: str) -> Dict[str, Any]:
        """Generate trading signals for a symbol"""
        pass
    
    @abstractmethod
    def should_trade(self, signals: Dict[str, Any]) -> bool:
        """Determine if we should trade based on signals"""
        pass
    
    def record_signal(self, symbol: str, signal_data: Dict[str, Any]):
        """Record a signal for later analysis"""
        self.signals.append({
            'timestamp': datetime.now().isoformat(),
            'symbol': symbol,
            'data': signal_data
        })
        
        # Keep only last 1000 signals
        if len(self.signals) > 1000:
            self.signals = self.signals[-1000:]
    
    def get_signal_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent signal history"""
        return self.signals[-limit:]
