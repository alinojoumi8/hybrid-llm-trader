"""
Paper Trading Engine
Simulates trading with virtual money for backtesting and strategy validation
"""
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import json
from pathlib import Path

from config import config


class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"


@dataclass
class Order:
    """Trade order"""
    symbol: str
    side: OrderSide
    quantity: float
    order_type: OrderType = OrderType.MARKET
    price: Optional[float] = None  # For limit/stop orders
    timestamp: datetime = field(default_factory=datetime.now)
    order_id: str = field(default_factory=lambda: datetime.now().strftime('%Y%m%d%H%M%S%f'))
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'order_id': self.order_id,
            'symbol': self.symbol,
            'side': self.side.value,
            'quantity': round(self.quantity, 4),
            'order_type': self.order_type.value,
            'price': self.price,
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class Trade:
    """Executed trade"""
    order: Order
    executed_price: float
    commission: float
    timestamp: datetime = field(default_factory=datetime.now)
    trade_id: str = field(default_factory=lambda: datetime.now().strftime('%Y%m%d%H%M%S%f'))
    
    @property
    def value(self) -> float:
        return self.order.quantity * self.executed_price
    
    @property
    def pnl(self) -> Optional[float]:
        """Profit/loss (only for closing trades)"""
        return None  # Calculated separately
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'trade_id': self.trade_id,
            'order': self.order.to_dict(),
            'executed_price': round(self.executed_price, 4),
            'commission': round(self.commission, 4),
            'value': round(self.value, 2),
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class Position:
    """Current position in a symbol"""
    symbol: str
    quantity: float
    avg_entry_price: float
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def market_value(self, current_price: float = 0) -> float:
        return self.quantity * current_price
    
    @property
    def unrealized_pnl(self, current_price: float = 0) -> float:
        if self.quantity == 0:
            return 0
        return (current_price - self.avg_entry_price) * self.quantity
    
    def to_dict(self, current_price: float = 0) -> Dict[str, Any]:
        market_value = self.quantity * current_price
        unrealized_pnl = (current_price - self.avg_entry_price) * self.quantity if self.quantity > 0 else 0
        return {
            'symbol': self.symbol,
            'quantity': round(self.quantity, 4),
            'avg_entry_price': round(self.avg_entry_price, 4),
            'market_value': round(market_value, 2),
            'unrealized_pnl': round(unrealized_pnl, 2),
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class Portfolio:
    """Portfolio state"""
    cash: float
    positions: Dict[str, Position] = field(default_factory=dict)
    trades: List[Trade] = field(default_factory=list)
    
    @property
    def total_value(self, prices: Dict[str, float] = None) -> float:
        positions_value = 0
        if prices:
            for symbol, position in self.positions.items():
                price = prices.get(symbol, 0)
                positions_value += position.market_value(price)
        return self.cash + positions_value
    
    @property
    def total_unrealized_pnl(self, prices: Dict[str, float]) -> float:
        total = 0
        for symbol, position in self.positions.items():
            price = prices.get(symbol, 0)
            total += position.unrealized_pnl(price)
        return total
    
    def to_dict(self, prices: Dict[str, float] = None) -> Dict[str, Any]:
        positions_value = 0
        if prices:
            for symbol, position in self.positions.items():
                price = prices.get(symbol, 0)
                positions_value += position.quantity * price
        total = self.cash + positions_value
        
        return {
            'cash': round(self.cash, 2),
            'total_value': round(total, 2),
            'positions': {k: v.to_dict(prices.get(k, 0)) for k, v in self.positions.items()},
            'trade_count': len(self.trades)
        }


class PaperTradingEngine:
    """
    Paper Trading Engine
    
    Simulates real trading with:
    - Virtual portfolio starting capital
    - Transaction costs (spread, commission)
    - Position tracking
    - P&L calculation
    - Trade history
    """
    
    def __init__(self, initial_capital: Optional[float] = None):
        self.config = config.trading
        self.initial_capital = initial_capital or self.config.initial_capital
        
        # Initialize portfolio
        self.portfolio = Portfolio(cash=self.initial_capital)
        
        # Current prices
        self.current_prices: Dict[str, float] = {}
        
        # Performance tracking
        self.equity_curve: List[Dict[str, Any]] = []
        
        # Data directory
        self.data_dir = Path('./data/paper_trading')
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    def update_price(self, symbol: str, price: float):
        """Update current price for a symbol"""
        self.current_prices[symbol] = price
    
    def update_prices(self, prices: Dict[str, float]):
        """Update multiple prices"""
        self.current_prices.update(prices)
    
    def execute_order(self, order: Order) -> Trade:
        """Execute an order and return the trade"""
        
        symbol = order.symbol
        current_price = self.current_prices.get(symbol, 0)
        
        if current_price == 0:
            raise ValueError(f"No price available for {symbol}")
        
        # Calculate execution price with spread
        if order.side == OrderSide.BUY:
            executed_price = current_price * (1 + self.config.spread_pct / 100)
        else:
            executed_price = current_price * (1 - self.config.spread_pct / 100)
        
        # Calculate commission
        trade_value = order.quantity * executed_price
        commission = trade_value * (self.config.commission_pct / 100)
        
        # Create trade
        trade = Trade(
            order=order,
            executed_price=executed_price,
            commission=commission
        )
        
        # Update portfolio
        self._update_portfolio(trade)
        
        # Record trade
        self.portfolio.trades.append(trade)
        
        return trade
    
    def _update_portfolio(self, trade: Trade):
        """Update portfolio state after a trade"""
        
        symbol = trade.order.symbol
        side = trade.order.side
        quantity = trade.order.quantity
        price = trade.executed_price
        commission = trade.commission
        total_cost = quantity * price + commission
        
        if side == OrderSide.BUY:
            # Deduct cash
            self.portfolio.cash -= total_cost
            
            # Update position
            if symbol in self.portfolio.positions:
                pos = self.portfolio.positions[symbol]
                # Calculate new average entry price
                total_value = (pos.quantity * pos.avg_entry_price) + (quantity * price)
                total_quantity = pos.quantity + quantity
                pos.avg_entry_price = total_value / total_quantity if total_quantity > 0 else 0
                pos.quantity = total_quantity
            else:
                self.portfolio.positions[symbol] = Position(
                    symbol=symbol,
                    quantity=quantity,
                    avg_entry_price=price
                )
        
        else:  # SELL
            # Add cash
            self.portfolio.cash += (quantity * price) - commission
            
            # Update position
            if symbol in self.portfolio.positions:
                pos = self.portfolio.positions[symbol]
                pos.quantity -= quantity
                
                # Remove position if fully closed
                if pos.quantity <= 0:
                    del self.portfolio.positions[symbol]
    
    def get_position(self, symbol: str) -> Optional[Position]:
        """Get current position for a symbol"""
        return self.portfolio.positions.get(symbol)
    
    def get_all_positions(self) -> Dict[str, Position]:
        """Get all current positions"""
        return self.portfolio.positions.copy()
    
    def get_portfolio_summary(self) -> Dict[str, Any]:
        """Get portfolio summary"""
        return self.portfolio.to_dict(self.current_prices)
    
    def calculate_metrics(self) -> Dict[str, Any]:
        """Calculate trading performance metrics"""
        
        trades = self.portfolio.trades
        if not trades:
            return {
                'total_trades': 0,
                'win_rate': 0,
                'total_pnl': 0,
                'sharpe_ratio': 0
            }
        
        # Calculate realized P&L
        # This is simplified - proper calculation requires tracking cost basis
        total_commission = sum(t.commission for t in trades)
        
        # Calculate returns from equity curve
        returns = []
        for i in range(1, len(self.equity_curve)):
            prev_value = self.equity_curve[i-1]['total_value']
            curr_value = self.equity_curve[i]['total_value']
            if prev_value > 0:
                returns.append((curr_value - prev_value) / prev_value)
        
        # Calculate Sharpe ratio (simplified)
        if len(returns) > 1:
            avg_return = sum(returns) / len(returns)
            variance = sum((r - avg_return) ** 2 for r in returns) / len(returns)
            std_dev = variance ** 0.5
            sharpe = (avg_return / std_dev) * (252 ** 0.5) if std_dev > 0 else 0
        else:
            sharpe = 0
        
        return {
            'total_trades': len(trades),
            'total_commission': round(total_commission, 2),
            'current_value': round(self.portfolio.total_value(self.current_prices), 2),
            'cash': round(self.portfolio.cash, 2),
            'sharpe_ratio': round(sharpe, 3)
        }
    
    def record_equity(self):
        """Record current equity to curve"""
        self.equity_curve.append({
            'timestamp': datetime.now().isoformat(),
            'total_value': self.portfolio.total_value(self.current_prices),
            'cash': self.portfolio.cash,
            'unrealized_pnl': self.portfolio.total_unrealized_pnl(self.current_prices)
        })
    
    def reset(self):
        """Reset the engine to initial state"""
        self.portfolio = Portfolio(cash=self.initial_capital)
        self.current_prices = {}
        self.equity_curve = []
    
    def save_state(self, filename: Optional[str] = None):
        """Save current state to file"""
        filename = filename or f"paper_trading_{datetime.now().strftime('%Y%m%d')}.json"
        filepath = self.data_dir / filename
        
        state = {
            'timestamp': datetime.now().isoformat(),
            'initial_capital': self.initial_capital,
            'portfolio': self.portfolio.to_dict(self.current_prices),
            'metrics': self.calculate_metrics(),
            'equity_curve': self.equity_curve[-100:]  # Last 100 points
        }
        
        with open(filepath, 'w') as f:
            json.dump(state, f, indent=2)
        
        return filepath


# Global instance
_paper_trading_engine: Optional[PaperTradingEngine] = None


def get_paper_trading_engine(initial_capital: Optional[float] = None) -> PaperTradingEngine:
    """Get or create global paper trading engine"""
    global _paper_trading_engine
    if _paper_trading_engine is None:
        _paper_trading_engine = PaperTradingEngine(initial_capital)
    return _paper_trading_engine
