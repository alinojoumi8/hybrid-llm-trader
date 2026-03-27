"""
Configuration management for Hybrid LLM Trader
"""
import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class LLMConfig:
    provider: str = "openai"
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    deepseek_api_key: Optional[str] = None
    primary_model: str = "gpt-4o"
    fallback_model: str = "gpt-3.5-turbo"
    temperature: float = 0.2
    max_tokens: int = 2000
    timeout: int = 60


@dataclass
class TradingConfig:
    initial_capital: float = 100000.0
    currency: str = "USD"
    symbols: list = field(default_factory=lambda: ["XAUUSD", "USDCAD", "EURUSD", "BTCUSD", "SPY"])
    max_position_pct: float = 20.0
    max_total_exposure: float = 80.0
    stop_loss_pct: float = 2.0
    take_profit_pct: float = 4.0
    max_drawdown_pct: float = 10.0
    commission_pct: float = 0.001
    spread_pct: float = 0.0005


@dataclass
class StrategyConfig:
    name: str = "Smart Money Following"
    description: str = "Combines COT, sentiment, technical, and options flow signals"
    min_signals_for_buy: int = 3
    min_signals_for_sell: int = 3
    weights: Dict[str, float] = field(default_factory=lambda: {
        "cot_signal": 0.30,
        "sentiment_signal": 0.25,
        "technical_signal": 0.25,
        "options_signal": 0.20
    })


@dataclass
class DataConfig:
    alpha_vantage_api_key: Optional[str] = None
    market_intel_db: str = "./data/market_intel.db"
    cache_dir: str = "./data/cache"
    cache_ttl_hours: int = 24


@dataclass
class APIConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list = field(default_factory=lambda: ["http://localhost:3000"])


class Config:
    """Main configuration class"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.llm = LLMConfig()
        self.trading = TradingConfig()
        self.strategy = StrategyConfig()
        self.data = DataConfig()
        self.api = APIConfig()
        self._load_config()
    
    def _load_config(self):
        """Load configuration from YAML and environment variables"""
        config_path = Path(__file__).parent / "config.yaml"
        
        if config_path.exists():
            with open(config_path, 'r') as f:
                config_data = yaml.safe_load(f)
            
            if config_data:
                self._load_from_dict(config_data)
        
        # Override with environment variables
        self._load_from_env()
    
    def _load_from_dict(self, data: Dict[str, Any]):
        """Load configuration from dictionary"""
        if 'llm' in data:
            llm_data = data['llm']
            self.llm.provider = llm_data.get('provider', self.llm.provider)
            self.llm.primary_model = llm_data.get('primary_model', self.llm.primary_model)
            self.llm.fallback_model = llm_data.get('fallback_model', self.llm.fallback_model)
            self.llm.temperature = llm_data.get('temperature', self.llm.temperature)
            self.llm.max_tokens = llm_data.get('max_tokens', self.llm.max_tokens)
            self.llm.timeout = llm_data.get('timeout', self.llm.timeout)
        
        if 'trading' in data:
            t = data['trading']
            self.trading.initial_capital = t.get('initial_capital', self.trading.initial_capital)
            self.trading.currency = t.get('currency', self.trading.currency)
            self.trading.symbols = t.get('symbols', self.trading.symbols)
            self.trading.max_position_pct = t.get('max_position_pct', self.trading.max_position_pct)
            self.trading.max_total_exposure = t.get('max_total_exposure', self.trading.max_total_exposure)
            self.trading.stop_loss_pct = t.get('stop_loss_pct', self.trading.stop_loss_pct)
            self.trading.take_profit_pct = t.get('take_profit_pct', self.trading.take_profit_pct)
            self.trading.max_drawdown_pct = t.get('max_drawdown_pct', self.trading.max_drawdown_pct)
            self.trading.commission_pct = t.get('commission_pct', self.trading.commission_pct)
            self.trading.spread_pct = t.get('spread_pct', self.trading.spread_pct)
        
        if 'strategies' in data and 'smart_money_following' in data['strategies']:
            s = data['strategies']['smart_money_following']
            self.strategy.name = s.get('name', self.strategy.name)
            self.strategy.description = s.get('description', self.strategy.description)
            self.strategy.min_signals_for_buy = s.get('min_signals_for_buy', self.strategy.min_signals_for_buy)
            self.strategy.min_signals_for_sell = s.get('min_signals_for_sell', self.strategy.min_signals_for_sell)
            self.strategy.weights = s.get('weights', self.strategy.weights)
        
        if 'data' in data:
            d = data['data']
            self.data.alpha_vantage_api_key = d.get('alpha_vantage_api_key', self.data.alpha_vantage_api_key)
            self.data.market_intel_db = d.get('market_intel_db', self.data.market_intel_db)
            self.data.cache_dir = d.get('cache_dir', self.data.cache_dir)
            self.data.cache_ttl_hours = d.get('cache_ttl_hours', self.data.cache_ttl_hours)
        
        if 'api' in data:
            a = data['api']
            self.api.host = a.get('host', self.api.host)
            self.api.port = a.get('port', self.api.port)
            self.api.cors_origins = a.get('cors_origins', self.api.cors_origins)
    
    def _load_from_env(self):
        """Override config with environment variables"""
        self.llm.provider = os.getenv('LLM_PROVIDER', self.llm.provider)
        self.llm.openai_api_key = os.getenv('OPENAI_API_KEY', self.llm.openai_api_key)
        self.llm.anthropic_api_key = os.getenv('ANTHROPIC_API_KEY', self.llm.anthropic_api_key)
        self.llm.deepseek_api_key = os.getenv('DEEPSEEK_API_KEY', self.llm.deepseek_api_key)
        self.llm.primary_model = os.getenv('LLM_MODEL', self.llm.primary_model)
        self.llm.fallback_model = os.getenv('LLM_FALLBACK_MODEL', self.llm.fallback_model)
        
        self.data.alpha_vantage_api_key = os.getenv('ALPHA_VANTAGE_API_KEY', self.data.alpha_vantage_api_key)
        self.data.market_intel_db = os.getenv('MARKET_INTEL_DB_PATH', self.data.market_intel_db)
    
    def get_api_key(self) -> Optional[str]:
        """Get the appropriate API key for the configured provider"""
        if self.llm.provider == 'openai':
            return self.llm.openai_api_key
        elif self.llm.provider == 'anthropic':
            return self.llm.anthropic_api_key
        elif self.llm.provider == 'deepseek':
            return self.llm.deepseek_api_key
        return None


# Global config instance
config = Config()
