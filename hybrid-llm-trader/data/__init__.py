"""
Data module initialization and exports
"""
from .market_data import (
    MarketDataProvider, 
    PriceData, 
    TechnicalIndicators,
    get_market_data_provider
)
from .cot_data import (
    COTDataProvider,
    COTReport,
    COTSignal,
    get_cot_provider
)
from .sentiment_data import (
    SentimentDataProvider,
    SentimentData,
    SentimentSignal,
    get_sentiment_provider
)
from .economic_calendar import (
    EconomicCalendarProvider,
    EconomicEvent,
    get_economic_calendar
)

__all__ = [
    'MarketDataProvider',
    'PriceData',
    'TechnicalIndicators',
    'get_market_data_provider',
    'COTDataProvider',
    'COTReport',
    'COTSignal',
    'get_cot_provider',
    'SentimentDataProvider',
    'SentimentData',
    'SentimentSignal',
    'get_sentiment_provider',
    'EconomicCalendarProvider',
    'EconomicEvent',
    'get_economic_calendar',
]
