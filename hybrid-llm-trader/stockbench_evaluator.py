"""
StockBench-Style Strategy Evaluator
Benchmarks LLM trading strategies against historical data
"""
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from pathlib import Path
import random


@dataclass
class Trade:
    """Individual trade record"""
    entry_time: datetime
    exit_time: Optional[datetime]
    symbol: str
    direction: str  # long, short
    entry_price: float
    exit_price: Optional[float]
    quantity: float
    pnl: Optional[float]
    pnl_percent: Optional[float]
    exit_reason: str  # tp, sl, signal_reverse, manual
    strategy: str


@dataclass
class BacktestResult:
    """Results from backtesting a strategy"""
    strategy_name: str
    symbol: str
    start_date: datetime
    end_date: datetime
    
    # Performance Metrics
    total_return: float  # percentage
    sharpe_ratio: float
    max_drawdown: float  # percentage
    win_rate: float  # percentage
    
    # Trade Statistics
    total_trades: int
    winning_trades: int
    losing_trades: int
    avg_trade_return: float
    avg_win: float
    avg_loss: float
    profit_factor: float  # gross profit / gross loss
    
    # Risk Metrics
    max_consecutive_losses: int
    max_consecutive_wins: int
    avg_holding_period: timedelta
    
    # Detailed records
    equity_curve: List[Dict[str, Any]]
    trades: List[Trade]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'strategy_name': self.strategy_name,
            'symbol': self.symbol,
            'start_date': self.start_date.isoformat(),
            'end_date': self.end_date.isoformat(),
            'total_return': self.total_return,
            'sharpe_ratio': self.sharpe_ratio,
            'max_drawdown': self.max_drawdown,
            'win_rate': self.win_rate,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'avg_trade_return': self.avg_trade_return,
            'avg_win': self.avg_win,
            'avg_loss': self.avg_loss,
            'profit_factor': self.profit_factor,
            'max_consecutive_losses': self.max_consecutive_losses,
            'max_consecutive_wins': self.max_consecutive_wins,
            'avg_holding_period_hours': self.avg_holding_period.total_seconds() / 3600,
        }


class MockHistoricalData:
    """Generates mock historical data for backtesting"""
    
    def __init__(self):
        self.base_prices = {
            'BTCUSD': 45000, 'XAUUSD': 2000, 'XAGUSD': 24,
            'EURUSD': 1.08, 'GBPUSD': 1.26, 'USDCAD': 1.35,
            'USDJPY': 148, 'AUDUSD': 0.65, 'SPY': 480,
            'AAPL': 185, 'GOOGL': 140, 'MSFT': 420
        }
        random.seed(42)  # For reproducibility
    
    def generate_ohlcv(self, symbol: str, days: int = 30, interval: str = '1h') -> List[Dict]:
        """Generate mock OHLCV data as list of dicts"""
        base = self.base_prices.get(symbol.upper(), 100)
        
        # Generate timestamps
        end_date = datetime.now()
        if interval == '1h':
            periods = days * 24
        elif interval == '1d':
            periods = days
        else:
            periods = days * 24
        
        # Generate timestamps going backwards
        timestamps = [end_date - timedelta(hours=i) for i in range(periods)]
        timestamps.reverse()  # Oldest first
        
        # Generate price with trend and volatility
        prices = [base]
        for i in range(1, periods):
            # Random walk with slight upward drift
            ret = random.gauss(0.0001, 0.02)
            trend = 0.1 / periods  # Small trend
            new_price = prices[-1] * (1 + ret + trend)
            prices.append(new_price)
        
        # Generate OHLCV data
        data = []
        for i, (ts, price) in enumerate(zip(timestamps, prices)):
            vol = random.randint(1000000, 10000000)
            data.append({
                'timestamp': ts,
                'open': price * (1 + random.gauss(0, 0.001)),
                'high': price * (1 + abs(random.gauss(0, 0.005))),
                'low': price * (1 - abs(random.gauss(0, 0.005))),
                'close': price,
                'volume': vol
            })
        
        return data


class StockBenchEvaluator:
    """
    StockBench-Style Strategy Evaluator
    
    Runs strategies against historical data and generates performance reports
    Similar to: https://github.com/AI-Trader/StockBench
    """
    
    def __init__(self, output_dir: str = './backtests'):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.data_generator = MockHistoricalData()
        
    async def evaluate_strategy(
        self,
        strategy_name: str,
        symbol: str,
        initial_capital: float = 100000,
        days: int = 30,
        strategy_func = None
    ) -> BacktestResult:
        """
        Evaluate a trading strategy against historical data
        
        Args:
            strategy_name: Name of the strategy being tested
            symbol: Trading symbol
            initial_capital: Starting capital
            days: Number of days to backtest
            strategy_func: Function that generates signals (buy/sell/hold)
        """
        
        # Generate historical data
        data = self.data_generator.generate_ohlcv(symbol, days)
        
        # Initialize tracking
        capital = initial_capital
        position = None  # None, 'long', 'short'
        position_size = 0
        entry_price = 0
        entry_time = None
        trades = []
        equity_curve = []
        
        # Simulate trading
        for idx, row in enumerate(data):
            timestamp = row['timestamp']
            price = row['close']
            
            # Get strategy signal
            if strategy_func:
                signal = await strategy_func(row, data[:idx+1])
            else:
                signal = self._mock_strategy_signal(row)
            
            # Execute based on signal
            if signal == 'buy' and position != 'long':
                # Close short if exists
                if position == 'short':
                    pnl = (entry_price - price) * position_size
                    trades.append(Trade(
                        entry_time=entry_time,
                        exit_time=timestamp,
                        symbol=symbol,
                        direction='short',
                        entry_price=entry_price,
                        exit_price=price,
                        quantity=position_size,
                        pnl=pnl,
                        pnl_percent=(entry_price - price) / entry_price * 100,
                        exit_reason='signal_reverse',
                        strategy=strategy_name
                    ))
                    capital += pnl
                
                # Open long
                position_size = (capital * 0.05) / price  # 5% risk per trade
                entry_price = price
                entry_time = timestamp
                position = 'long'
                
            elif signal == 'sell' and position != 'short':
                # Close long if exists
                if position == 'long':
                    pnl = (price - entry_price) * position_size
                    trades.append(Trade(
                        entry_time=entry_time,
                        exit_time=timestamp,
                        symbol=symbol,
                        direction='long',
                        entry_price=entry_price,
                        exit_price=price,
                        quantity=position_size,
                        pnl=pnl,
                        pnl_percent=(price - entry_price) / entry_price * 100,
                        exit_reason='signal_reverse',
                        strategy=strategy_name
                    ))
                    capital += pnl
                
                # Open short
                position_size = (capital * 0.05) / price
                entry_price = price
                entry_time = timestamp
                position = 'short'
            
            # Record equity
            unrealized_pnl = 0
            if position == 'long':
                unrealized_pnl = (price - entry_price) * position_size
            elif position == 'short':
                unrealized_pnl = (entry_price - price) * position_size
                
            equity_curve.append({
                'timestamp': timestamp.isoformat(),
                'equity': capital + unrealized_pnl,
                'price': price,
                'position': position
            })
        
        # Close final position
        if position:
            final_price = data[-1]['close']
            if position == 'long':
                pnl = (final_price - entry_price) * position_size
            else:
                pnl = (entry_price - final_price) * position_size
            
            trades.append(Trade(
                entry_time=entry_time,
                exit_time=data[-1]['timestamp'],
                symbol=symbol,
                direction=position,
                entry_price=entry_price,
                exit_price=final_price,
                quantity=position_size,
                pnl=pnl,
                pnl_percent=pnl / (entry_price * position_size) * 100,
                exit_reason='end_of_test',
                strategy=strategy_name
            ))
            capital += pnl
        
        # Calculate metrics
        return self._calculate_metrics(
            strategy_name, symbol, data, trades, equity_curve,
            initial_capital, capital
        )
    
    def _mock_strategy_signal(self, row: dict) -> str:
        """Generate mock signal for testing"""
        # Random strategy for demo
        import random
        rand = random.random()
        if rand < 0.33:
            return 'buy'
        elif rand < 0.66:
            return 'sell'
        return 'hold'
    
    def _calculate_metrics(
        self,
        strategy_name: str,
        symbol: str,
        data: List[Dict],
        trades: List[Trade],
        equity_curve: List[Dict],
        initial_capital: float,
        final_capital: float
    ) -> BacktestResult:
        """Calculate performance metrics"""
        
        if not trades:
            return BacktestResult(
                strategy_name=strategy_name,
                symbol=symbol,
                start_date=data[0]['timestamp'],
                end_date=data[-1]['timestamp'],
                total_return=0,
                sharpe_ratio=0,
                max_drawdown=0,
                win_rate=0,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                avg_trade_return=0,
                avg_win=0,
                avg_loss=0,
                profit_factor=0,
                max_consecutive_losses=0,
                max_consecutive_wins=0,
                avg_holding_period=timedelta(0),
                equity_curve=equity_curve,
                trades=[]
            )
        
        # Basic stats
        total_trades = len(trades)
        winning_trades = len([t for t in trades if t.pnl and t.pnl > 0])
        losing_trades = len([t for t in trades if t.pnl and t.pnl <= 0])
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        # Returns
        total_return = (final_capital - initial_capital) / initial_capital * 100
        
        # Trade returns
        trade_returns = [t.pnl_percent for t in trades if t.pnl_percent is not None]
        avg_trade_return = sum(trade_returns) / len(trade_returns) if trade_returns else 0
        
        wins = [t.pnl for t in trades if t.pnl and t.pnl > 0]
        losses = [abs(t.pnl) for t in trades if t.pnl and t.pnl <= 0]
        
        avg_win = sum(wins) / len(wins) if wins else 0
        avg_loss = sum(losses) / len(losses) if losses else 0
        
        gross_profit = sum(wins)
        gross_loss = sum(losses)
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        # Consecutive wins/losses
        max_consecutive_wins = 0
        max_consecutive_losses = 0
        current_wins = 0
        current_losses = 0
        
        for trade in trades:
            if trade.pnl and trade.pnl > 0:
                current_wins += 1
                current_losses = 0
                max_consecutive_wins = max(max_consecutive_wins, current_wins)
            elif trade.pnl and trade.pnl <= 0:
                current_losses += 1
                current_wins = 0
                max_consecutive_losses = max(max_consecutive_losses, current_losses)
        
        # Max drawdown
        max_drawdown = self._calculate_max_drawdown(equity_curve)
        
        # Sharpe ratio (simplified)
        sharpe_ratio = self._calculate_sharpe(equity_curve)
        
        # Avg holding period
        holding_periods = []
        for trade in trades:
            if trade.exit_time and trade.entry_time:
                holding_periods.append(trade.exit_time - trade.entry_time)
        avg_holding = sum(holding_periods, timedelta(0)) / len(holding_periods) if holding_periods else timedelta(0)
        
        return BacktestResult(
            strategy_name=strategy_name,
            symbol=symbol,
            start_date=data[0]['timestamp'],
            end_date=data[-1]['timestamp'],
            total_return=total_return,
            sharpe_ratio=sharpe_ratio,
            max_drawdown=max_drawdown,
            win_rate=win_rate,
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            avg_trade_return=avg_trade_return,
            avg_win=avg_win,
            avg_loss=avg_loss,
            profit_factor=profit_factor,
            max_consecutive_losses=max_consecutive_losses,
            max_consecutive_wins=max_consecutive_wins,
            avg_holding_period=avg_holding,
            equity_curve=equity_curve,
            trades=trades
        )
    
    def _calculate_max_drawdown(self, equity_curve: List[Dict]) -> float:
        """Calculate maximum drawdown percentage"""
        if not equity_curve:
            return 0
        
        max_dd = 0
        peak = equity_curve[0]['equity']
        
        for point in equity_curve:
            equity = point['equity']
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak * 100
            max_dd = max(max_dd, dd)
        
        return max_dd
    
    def _calculate_sharpe(self, equity_curve: List[Dict], risk_free_rate: float = 0.02) -> float:
        """Calculate Sharpe ratio (simplified)"""
        if len(equity_curve) < 2:
            return 0
        
        returns = []
        for i in range(1, len(equity_curve)):
            prev = equity_curve[i-1]['equity']
            curr = equity_curve[i]['equity']
            ret = (curr - prev) / prev
            returns.append(ret)
        
        if not returns:
            return 0
        
        avg_return = sum(returns) / len(returns)
        variance = sum((r - avg_return) ** 2 for r in returns) / len(returns)
        std_dev = variance ** 0.5
        
        if std_dev == 0:
            return 0
        
        # Annualized Sharpe (assuming hourly data)
        sharpe = (avg_return * 252 * 24 - risk_free_rate) / (std_dev * (252 * 24) ** 0.5)
        return sharpe
    
    def save_report(self, result: BacktestResult) -> str:
        """Save backtest report to file"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{result.strategy_name}_{result.symbol}_{timestamp}.json"
        filepath = self.output_dir / filename
        
        # Convert to dict (trades need special handling)
        report = result.to_dict()
        report['trades'] = [
            {
                'entry_time': t.entry_time.isoformat() if t.entry_time else None,
                'exit_time': t.exit_time.isoformat() if t.exit_time else None,
                'symbol': t.symbol,
                'direction': t.direction,
                'entry_price': t.entry_price,
                'exit_price': t.exit_price,
                'quantity': t.quantity,
                'pnl': t.pnl,
                'pnl_percent': t.pnl_percent,
                'exit_reason': t.exit_reason,
                'strategy': t.strategy
            }
            for t in result.trades
        ]
        report['equity_curve'] = result.equity_curve
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        return str(filepath)
    
    def generate_html_report(self, results: List[BacktestResult]) -> str:
        """Generate HTML comparison report"""
        html = """
<!DOCTYPE html>
<html>
<head>
    <title>StockBench Strategy Evaluation Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; }
        h1 { color: #333; border-bottom: 2px solid #4CAF50; padding-bottom: 10px; }
        h2 { color: #555; margin-top: 30px; }
        table { width: 100%; border-collapse: collapse; margin: 20px 0; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
        th { background: #4CAF50; color: white; }
        tr:hover { background: #f5f5f5; }
        .metric { display: inline-block; margin: 10px 20px 10px 0; padding: 15px; background: #f9f9f9; border-radius: 5px; }
        .metric-label { font-size: 12px; color: #666; }
        .metric-value { font-size: 24px; font-weight: bold; color: #333; }
        .positive { color: #4CAF50; }
        .negative { color: #f44336; }
        .chart { height: 300px; margin: 20px 0; background: #f9f9f9; border-radius: 5px; padding: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎯 StockBench Strategy Evaluation Report</h1>
        <p>Generated: """ + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + """</p>
        
        <h2>📊 Strategy Comparison</h2>
        <table>
            <tr>
                <th>Strategy</th>
                <th>Symbol</th>
                <th>Total Return</th>
                <th>Sharpe Ratio</th>
                <th>Max Drawdown</th>
                <th>Win Rate</th>
                <th>Total Trades</th>
                <th>Profit Factor</th>
            </tr>
"""
        
        for result in results:
            return_class = 'positive' if result.total_return > 0 else 'negative'
            html += f"""
            <tr>
                <td><strong>{result.strategy_name}</strong></td>
                <td>{result.symbol}</td>
                <td class="{return_class}">{result.total_return:+.2f}%</td>
                <td>{result.sharpe_ratio:.2f}</td>
                <td class="negative">-{result.max_drawdown:.2f}%</td>
                <td>{result.win_rate:.1f}%</td>
                <td>{result.total_trades}</td>
                <td>{result.profit_factor:.2f}</td>
            </tr>
"""
        
        html += """
        </table>
        
        <h2>📈 Detailed Metrics</h2>
"""
        
        for result in results:
            html += f"""
        <h3>{result.strategy_name} - {result.symbol}</h3>
        <div class="metric">
            <div class="metric-label">Total Return</div>
            <div class="metric-value {'positive' if result.total_return > 0 else 'negative'}">{result.total_return:+.2f}%</div>
        </div>
        <div class="metric">
            <div class="metric-label">Sharpe Ratio</div>
            <div class="metric-value">{result.sharpe_ratio:.2f}</div>
        </div>
        <div class="metric">
            <div class="metric-label">Max Drawdown</div>
            <div class="metric-value negative">-{result.max_drawdown:.2f}%</div>
        </div>
        <div class="metric">
            <div class="metric-label">Win Rate</div>
            <div class="metric-value">{result.win_rate:.1f}%</div>
        </div>
        <div class="metric">
            <div class="metric-label">Total Trades</div>
            <div class="metric-value">{result.total_trades}</div>
        </div>
        <div class="metric">
            <div class="metric-label">Avg Win</div>
            <div class="metric-value positive">${result.avg_win:.2f}</div>
        </div>
        <div class="metric">
            <div class="metric-label">Avg Loss</div>
            <div class="metric-value negative">-${result.avg_loss:.2f}</div>
        </div>
"""
        
        html += """
    </div>
</body>
</html>
"""
        
        filepath = self.output_dir / f"stockbench_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        with open(filepath, 'w') as f:
            f.write(html)
        
        return str(filepath)


# CLI Interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='StockBench Strategy Evaluator')
    parser.add_argument('--strategy', type=str, default='smart_money', help='Strategy name')
    parser.add_argument('--symbol', type=str, default='BTCUSD', help='Trading symbol')
    parser.add_argument('--days', type=int, default=30, help='Backtest period (days)')
    parser.add_argument('--capital', type=float, default=100000, help='Initial capital')
    parser.add_argument('--output', type=str, default='./backtests', help='Output directory')
    parser.add_argument('--compare', action='store_true', help='Compare all strategies')
    
    args = parser.parse_args()
    
    evaluator = StockBenchEvaluator(args.output)
    
    if args.compare:
        # Run comparison of all strategies
        strategies = ['smart_money', 'macro_event', 'sentiment', 'random']
        results = []
        
        for strategy in strategies:
            print(f"\n🧪 Testing {strategy} strategy...")
            result = asyncio.run(evaluator.evaluate_strategy(
                strategy, args.symbol, args.capital, args.days
            ))
            results.append(result)
            print(f"   Return: {result.total_return:+.2f}% | Win Rate: {result.win_rate:.1f}% | Trades: {result.total_trades}")
        
        # Generate report
        report_path = evaluator.generate_html_report(results)
        print(f"\n📊 Comparison report saved: {report_path}")
        
    else:
        # Single strategy test
        print(f"\n🧪 Backtesting {args.strategy} on {args.symbol}...")
        result = asyncio.run(evaluator.evaluate_strategy(
            args.strategy, args.symbol, args.capital, args.days
        ))
        
        # Save results
        json_path = evaluator.save_report(result)
        print(f"\n📄 JSON report saved: {json_path}")
        
        # Print summary
        print(f"\n{'='*60}")
        print(f"📈 BACKTEST RESULTS: {result.strategy_name}")
        print(f"{'='*60}")
        print(f"Total Return:    {result.total_return:+.2f}%")
        print(f"Sharpe Ratio:    {result.sharpe_ratio:.2f}")
        print(f"Max Drawdown:    -{result.max_drawdown:.2f}%")
        print(f"Win Rate:        {result.win_rate:.1f}%")
        print(f"Total Trades:    {result.total_trades}")
        print(f"Profit Factor:   {result.profit_factor:.2f}")
        print(f"Avg Win:         ${result.avg_win:.2f}")
        print(f"Avg Loss:        ${result.avg_loss:.2f}")
        print(f"{'='*60}")
