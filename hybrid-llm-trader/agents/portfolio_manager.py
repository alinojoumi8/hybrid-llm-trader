"""
Portfolio Manager Agent
Manages capital allocation across assets
"""
from typing import Dict, Any, List
from dataclasses import dataclass
from datetime import datetime
from agents.base_agent import BaseAgent, AgentDecision, AgentContext
from config import config


@dataclass
class Allocation:
    """Capital allocation for a symbol"""
    symbol: str
    target_pct: float  # Target allocation as % of portfolio
    current_pct: float  # Current allocation
    adjustment: float  # Recommended adjustment (+buy, -sell)


class PortfolioManagerAgent(BaseAgent):
    """
    Portfolio Manager Agent - Manages capital allocation across assets
    
    Responsibilities:
    - Determine target allocations based on signals
    - Rebalance portfolio when needed
    - Ensure diversification
    - Manage cash reserves
    """
    
    def __init__(self):
        super().__init__(
            name="PortfolioManager",
            description="Manages capital allocation and portfolio construction"
        )
        self.trading_config = config.trading
        self.target_allocations: Dict[str, float] = {}
    
    async def analyze(self, context: AgentContext) -> AgentDecision:
        """
        Analyze portfolio allocation and return decision
        
        This agent considers the current portfolio composition
        and recommends allocation adjustments.
        """
        
        symbol = context.symbol
        portfolio_value = context.portfolio_value
        available_cash = context.available_cash
        current_price = context.current_price
        current_position = context.current_position
        
        # Calculate current allocation
        position_value = current_position * current_price
        current_allocation_pct = (position_value / portfolio_value * 100) if portfolio_value > 0 else 0
        cash_pct = (available_cash / portfolio_value * 100) if portfolio_value > 0 else 0
        
        signals = {
            'portfolio': {
                'symbol': symbol,
                'position_value': round(position_value, 2),
                'current_allocation_pct': round(current_allocation_pct, 2),
                'cash_pct': round(cash_pct, 2),
                'portfolio_value': round(portfolio_value, 2)
            }
        }
        
        # Determine if rebalancing is needed
        # For now, use a simple rule: max 20% per position
        max_allocation = self.trading_config.max_position_pct
        
        if current_allocation_pct > max_allocation:
            # Overallocated - suggest reducing
            excess_pct = current_allocation_pct - max_allocation
            excess_value = portfolio_value * (excess_pct / 100)
            excess_units = excess_value / current_price if current_price > 0 else 0
            
            return AgentDecision(
                action='sell',
                confidence=0.8,
                reasoning=f"Overallocated: {current_allocation_pct:.1f}% vs max {max_allocation:.1f}%. "
                          f"Recommend reducing by {excess_units:.2f} units.",
                signals=signals
            )
        
        elif current_allocation_pct < max_allocation and available_cash > 0:
            # Room to add
            available_allocation = min(max_allocation - current_allocation_pct, 
                                      (available_cash / portfolio_value * 100))
            potential_value = portfolio_value * (available_allocation / 100)
            potential_units = potential_value / current_price if current_price > 0 else 0
            
            signals['portfolio']['potential_add_units'] = round(potential_units, 4)
            signals['portfolio']['potential_add_value'] = round(potential_value, 2)
            
            return AgentDecision(
                action='approve',  # Approve adding to position
                confidence=0.7,
                reasoning=f"Allocation room available: {available_allocation:.1f}% ({potential_units:.2f} units max). "
                          f"Current: {current_allocation_pct:.1f}%, Target max: {max_allocation:.1f}%",
                signals=signals
            )
        
        else:
            return AgentDecision(
                action='hold',
                confidence=0.5,
                reasoning=f"Position appropriately sized at {current_allocation_pct:.1f}% of portfolio",
                signals=signals
            )
    
    def calculate_allocations(self, signals: Dict[str, Dict[str, Any]], 
                             portfolio_value: float) -> List[Allocation]:
        """
        Calculate target allocations based on agent signals
        
        Args:
            signals: Dict of symbol -> signal data from all agents
            portfolio_value: Total portfolio value
            
        Returns:
            List of Allocation recommendations
        """
        allocations = []
        
        for symbol, signal_data in signals.items():
            # Extract confidence scores from different agents
            market_confidence = signal_data.get('MarketAnalyst', {}).get('confidence', 0)
            sentiment_confidence = signal_data.get('SentimentAnalyst', {}).get('confidence', 0)
            
            # Combined score
            combined_score = (market_confidence + sentiment_confidence) / 2
            
            # Scale to allocation percentage (max 20% per position)
            target_pct = min(combined_score * self.trading_config.max_position_pct, 
                           self.trading_config.max_position_pct)
            
            # Calculate current allocation
            current_value = signal_data.get('current_value', 0)
            current_pct = (current_value / portfolio_value * 100) if portfolio_value > 0 else 0
            
            allocations.append(Allocation(
                symbol=symbol,
                target_pct=target_pct,
                current_pct=current_pct,
                adjustment=target_pct - current_pct
            ))
        
        return allocations
    
    def should_rebalance(self, allocations: List[Allocation], 
                        threshold: float = 5.0) -> bool:
        """
        Determine if portfolio rebalancing is needed
        
        Args:
            allocations: Current allocations
            threshold: Minimum deviation % to trigger rebalance
            
        Returns:
            True if rebalancing is recommended
        """
        for alloc in allocations:
            if abs(alloc.adjustment) > threshold:
                return True
        return False
