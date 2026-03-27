"""
Strategy Parameter Optimizer
Auto-tunes strategy parameters using grid search
"""
import asyncio
import json
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass
from pathlib import Path
import itertools
from stockbench_evaluator import StockBenchEvaluator, BacktestResult
from llm_strategy_benchmark import MockLLMStrategy


@dataclass
class ParameterRange:
    """Parameter range for optimization"""
    name: str
    min_val: float
    max_val: float
    step: float


@dataclass
class OptimizationResult:
    """Result of parameter optimization"""
    strategy_name: str
    best_params: Dict[str, float]
    best_sharpe: float
    best_return: float
    all_results: List[Dict[str, Any]]


class StrategyOptimizer:
    """
    Grid search optimizer for trading strategy parameters
    
    Usage:
        optimizer = StrategyOptimizer()
        result = await optimizer.optimize('sentiment', 'BTCUSD', days=30)
    """
    
    def __init__(self, output_dir: str = './backtests/optimized'):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.evaluator = StockBenchEvaluator(output_dir=output_dir)
    
    def get_parameter_ranges(self, strategy_name: str) -> List[ParameterRange]:
        """Get parameter ranges for a strategy"""
        
        if strategy_name == 'smart_money':
            return [
                ParameterRange('rsi_lower', 30, 45, 5),      # RSI oversold threshold
                ParameterRange('rsi_upper', 55, 70, 5),      # RSI overbought threshold
                ParameterRange('momentum_threshold', 0.01, 0.025, 0.005),  # Price move %
                ParameterRange('consensus_threshold', 0.4, 0.8, 0.1),  # Signal strength needed
                ParameterRange('volume_multiplier', 1.2, 1.8, 0.2),  # Volume spike threshold
            ]
        
        elif strategy_name == 'sentiment':
            return [
                ParameterRange('fear_drop_5bar', 0.02, 0.04, 0.005),  # 5-bar drop %
                ParameterRange('greed_rally_5bar', 0.02, 0.04, 0.005),  # 5-bar rally %
                ParameterRange('oversold_threshold', 0.15, 0.30, 0.05),  # Range position
                ParameterRange('overbought_threshold', 0.70, 0.85, 0.05),
                ParameterRange('min_fear_score', 2, 4, 1),  # Required fear signals
                ParameterRange('min_greed_score', 2, 4, 1),
                ParameterRange('min_bars_between_trades', 2, 5, 1),
            ]
        
        elif strategy_name == 'macro_event':
            return [
                ParameterRange('move_threshold', 0.015, 0.035, 0.005),  # Big move %
                ParameterRange('trend_follow_bars', 1, 5, 1),  # How many bars to follow
            ]
        
        elif strategy_name == 'technical':
            return [
                ParameterRange('short_ma_period', 3, 10, 1),   # Short MA period
                ParameterRange('long_ma_period', 15, 30, 5),   # Long MA period
                ParameterRange('ma_buffer', 0.005, 0.02, 0.005),  # Crossover buffer %
            ]
        
        else:
            return []
    
    async def optimize(
        self,
        strategy_name: str,
        symbol: str = 'BTCUSD',
        days: int = 30,
        initial_capital: float = 100000,
        metric: str = 'sharpe'  # 'sharpe', 'return', 'profit_factor'
    ) -> OptimizationResult:
        """
        Run grid search optimization for a strategy
        
        Args:
            strategy_name: Name of strategy to optimize
            symbol: Trading symbol
            days: Backtest period
            initial_capital: Starting capital
            metric: Metric to optimize for
        """
        print(f"\n{'='*70}")
        print(f"🔧 OPTIMIZING: {strategy_name}")
        print(f"{'='*70}")
        print(f"Symbol: {symbol} | Days: {days} | Target: {metric}")
        
        param_ranges = self.get_parameter_ranges(strategy_name)
        
        if not param_ranges:
            print(f"⚠️ No parameters defined for {strategy_name}")
            return OptimizationResult(
                strategy_name=strategy_name,
                best_params={},
                best_sharpe=0,
                best_return=0,
                all_results=[]
            )
        
        print(f"\n📊 Parameters to optimize:")
        for p in param_ranges:
            print(f"   {p.name}: {p.min_val} to {p.max_val} (step {p.step})")
        
        # Generate all parameter combinations
        param_names = [p.name for p in param_ranges]
        param_values = [
            [round(v, 6) for v in self._frange(p.min_val, p.max_val, p.step)]
            for p in param_ranges
        ]
        
        combinations = list(itertools.product(*param_values))
        total_combinations = len(combinations)
        
        print(f"\n🔄 Testing {total_combinations} parameter combinations...")
        
        best_result = None
        best_metric_value = float('-inf')
        all_results = []
        
        for i, combo in enumerate(combinations):
            params = dict(zip(param_names, combo))
            
            # Run backtest with these parameters
            result = await self._test_params(
                strategy_name, symbol, days, initial_capital, params
            )
            
            # Extract metric
            if metric == 'sharpe':
                metric_value = result.sharpe_ratio
            elif metric == 'return':
                metric_value = result.total_return
            elif metric == 'profit_factor':
                metric_value = result.profit_factor
            else:
                metric_value = result.sharpe_ratio
            
            # Store result
            all_results.append({
                'params': params,
                'sharpe': result.sharpe_ratio,
                'return': result.total_return,
                'max_dd': result.max_drawdown,
                'win_rate': result.win_rate,
                'trades': result.total_trades,
                'profit_factor': result.profit_factor
            })
            
            # Track best
            if metric_value > best_metric_value:
                best_metric_value = metric_value
                best_result = result
                best_params = params
                
                print(f"\n   ✅ New best at combo {i+1}/{total_combinations}:")
                print(f"      Params: {params}")
                print(f"      Sharpe: {result.sharpe_ratio:.2f} | Return: {result.total_return:+.2f}%")
            
            # Progress update every 10%
            if (i + 1) % max(1, total_combinations // 10) == 0:
                pct = (i + 1) / total_combinations * 100
                print(f"   Progress: {pct:.0f}% ({i+1}/{total_combinations})")
        
        # Sort results by metric
        all_results.sort(key=lambda x: x[metric], reverse=True)
        
        # Save optimization report
        report_path = self._save_optimization_report(
            strategy_name, all_results, best_params, metric
        )
        
        print(f"\n{'='*70}")
        print(f"✅ OPTIMIZATION COMPLETE: {strategy_name}")
        print(f"{'='*70}")
        print(f"Best {metric}: {best_metric_value:.2f}")
        print(f"Best params: {best_params}")
        print(f"Report saved: {report_path}")
        
        return OptimizationResult(
            strategy_name=strategy_name,
            best_params=best_params,
            best_sharpe=best_result.sharpe_ratio if best_result else 0,
            best_return=best_result.total_return if best_result else 0,
            all_results=all_results
        )
    
    async def _test_params(
        self,
        strategy_name: str,
        symbol: str,
        days: int,
        initial_capital: float,
        params: Dict[str, float]
    ) -> BacktestResult:
        """Test a specific parameter combination"""
        
        # Create strategy with parameters
        strategy = MockLLMStrategy(strategy_type=strategy_name)
        strategy.params = params  # Store params for strategy to use
        
        # Run backtest
        result = await self.evaluator.evaluate_strategy(
            strategy_name=f"{strategy_name}_opt",
            symbol=symbol,
            initial_capital=initial_capital,
            days=days,
            strategy_func=strategy.generate_signal
        )
        
        return result
    
    def _frange(self, start: float, stop: float, step: float) -> List[float]:
        """Generate float range"""
        result = []
        current = start
        while current <= stop + 1e-9:  # Add epsilon for floating point
            result.append(current)
            current += step
        return result
    
    def _save_optimization_report(
        self,
        strategy_name: str,
        all_results: List[Dict],
        best_params: Dict[str, float],
        metric: str
    ) -> str:
        """Save optimization report to JSON"""
        report = {
            'strategy': strategy_name,
            'optimization_metric': metric,
            'best_params': best_params,
            'top_10_results': all_results[:10],
            'total_combinations_tested': len(all_results)
        }
        
        filepath = self.output_dir / f"{strategy_name}_optimization.json"
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        return str(filepath)
    
    async def optimize_all(
        self,
        symbol: str = 'BTCUSD',
        days: int = 30,
        strategies: List[str] = None
    ) -> Dict[str, OptimizationResult]:
        """Optimize all strategies"""
        
        if strategies is None:
            strategies = ['smart_money', 'sentiment', 'technical', 'macro_event']
        
        results = {}
        
        for strategy in strategies:
            result = await self.optimize(strategy, symbol, days)
            results[strategy] = result
        
        # Generate comparison report
        self._generate_comparison_report(results)
        
        return results
    
    def _generate_comparison_report(self, results: Dict[str, OptimizationResult]):
        """Generate final comparison of optimized strategies"""
        print(f"\n{'='*70}")
        print("📊 OPTIMIZED STRATEGIES COMPARISON")
        print(f"{'='*70}")
        print(f"{'Strategy':<20} {'Sharpe':<10} {'Return':<10} {'Best Params'}")
        print(f"{'-'*70}")
        
        for name, result in results.items():
            print(f"{name:<20} {result.best_sharpe:>8.2f}  {result.best_return:>+7.2f}%  {result.best_params}")
        
        print(f"{'='*70}\n")


async def run_optimizer():
    """Run full optimization suite"""
    optimizer = StrategyOptimizer()
    
    # Optimize sentiment strategy first (the one with issues)
    print("\n" + "="*70)
    print("🎯 PHASE 1: Optimizing Sentiment Strategy")
    print("="*70)
    sentiment_result = await optimizer.optimize('sentiment', 'BTCUSD', days=30, metric='sharpe')
    
    # Then optimize all strategies
    print("\n" + "="*70)
    print("🎯 PHASE 2: Optimizing All Strategies")
    print("="*70)
    all_results = await optimizer.optimize_all('BTCUSD', days=30)
    
    # Final summary
    print("\n" + "="*70)
    print("🏆 OPTIMIZATION COMPLETE")
    print("="*70)
    print("\nBest parameters found:")
    for name, result in all_results.items():
        print(f"\n{name}:")
        print(f"  Sharpe: {result.best_sharpe:.2f}")
        print(f"  Return: {result.best_return:+.2f}%")
        print(f"  Params: {result.best_params}")


if __name__ == "__main__":
    asyncio.run(run_optimizer())
