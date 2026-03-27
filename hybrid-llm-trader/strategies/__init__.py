"""
Strategies module initialization and exports
"""
from .base_strategy import BaseStrategy
from .smart_money_strategy import SmartMoneyFollowingStrategy
from .macro_event_strategy import MacroEventStrategy
from .sentiment_strategy import SentimentTradingStrategy
from .regime_detector import (
    RegimeDetector, 
    MarketRegime, 
    RegimeAnalysis,
    get_regime_detector
)
from .strategy_manager import (
    StrategyManager, 
    StrategyPerformance,
    get_strategy_manager
)

__all__ = [
    'BaseStrategy',
    'SmartMoneyFollowingStrategy',
    'MacroEventStrategy',
    'SentimentTradingStrategy',
    'RegimeDetector',
    'MarketRegime',
    'RegimeAnalysis',
    'get_regime_detector',
    'StrategyManager',
    'StrategyPerformance',
    'get_strategy_manager',
]
