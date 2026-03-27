"""
Risk Manager Agent
Manages position sizing, stop losses, and portfolio risk
"""
from typing import Dict, Any, List
from dataclasses import dataclass
from agents.base_agent import BaseAgent, AgentDecision, AgentContext
from config import config


@dataclass
class RiskAssessment:
    """Risk assessment output"""
    can_trade: bool
    max_position_size: float
    stop_loss_price: float
    take_profit_price: float
    risk_pct: float  # Risk as % of portfolio
    warning_messages: List[str]


class RiskManagerAgent(BaseAgent):
    """
    Risk Manager Agent - Manages trading risk and position sizing
    
    Responsibilities:
    - Calculate position sizes based on risk parameters
    - Set stop-loss and take-profit levels
    - Monitor portfolio drawdown
    - Enforce risk limits
    """
    
    def __init__(self):
        super().__init__(
            name="RiskManager",
            description="Manages position sizing, stop losses, and portfolio risk"
        )
        self.trading_config = config.trading
        self.consecutive_losses = 0
        self.peak_portfolio_value = 0.0
    
    async def analyze(self, context: AgentContext) -> AgentDecision:
        """
        Analyze risk and return risk-adjusted decision
        
        Note: This agent works differently - it doesn't generate buy/sell signals
        but rather validates if a trade should proceed based on risk parameters.
        """
        
        symbol = context.symbol
        current_price = context.current_price
        portfolio_value = context.portfolio_value
        current_position = context.current_position
        
        # Update peak value
        if portfolio_value > self.peak_portfolio_value:
            self.peak_portfolio_value = portfolio_value
        
        # Calculate drawdown
        drawdown = self._calculate_drawdown(portfolio_value)
        
        # Check if trading should be halted
        warnings = []
        can_trade = True
        
        if drawdown > self.trading_config.max_drawdown_pct:
            can_trade = False
            warnings.append(f"Trading halted: Drawdown ({drawdown:.1f}%) exceeds limit")
        
        if self.consecutive_losses >= 3:
            can_trade = False
            warnings.append(f"Trading halted: {self.consecutive_losses} consecutive losses")
        
        # Calculate position sizing
        max_position_value = portfolio_value * (self.trading_config.max_position_pct / 100)
        max_position_units = max_position_value / current_price if current_price > 0 else 0
        
        # Calculate stop loss and take profit levels
        stop_loss_pct = self.trading_config.stop_loss_pct / 100
        take_profit_pct = self.trading_config.take_profit_pct / 100
        
        if current_position > 0:
            # Long position
            stop_loss_price = current_price * (1 - stop_loss_pct)
            take_profit_price = current_price * (1 + take_profit_pct)
        elif current_position < 0:
            # Short position
            stop_loss_price = current_price * (1 + stop_loss_pct)
            take_profit_price = current_price * (1 - take_profit_pct)
        else:
            # No position - use current price as reference
            stop_loss_price = current_price * (1 - stop_loss_pct)
            take_profit_price = current_price * (1 + take_profit_pct)
        
        # Calculate risk per trade
        risk_per_trade = portfolio_value * 0.01  # 1% risk per trade
        
        assessment = RiskAssessment(
            can_trade=can_trade,
            max_position_size=max_position_units,
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
            risk_pct=(risk_per_trade / portfolio_value * 100) if portfolio_value > 0 else 0,
            warning_messages=warnings
        )
        
        signals = {
            'risk_assessment': {
                'can_trade': assessment.can_trade,
                'max_position_size': round(assessment.max_position_size, 4),
                'stop_loss_price': round(assessment.stop_loss_price, 4),
                'take_profit_price': round(assessment.take_profit_price, 4),
                'risk_pct': round(assessment.risk_pct, 2),
                'drawdown_pct': round(drawdown, 2),
                'consecutive_losses': self.consecutive_losses,
                'warnings': warnings
            }
        }
        
        # Generate decision
        if not can_trade:
            return AgentDecision(
                action='hold',
                confidence=1.0,
                reasoning=f"Risk limits triggered: {'; '.join(warnings)}",
                signals=signals
            )
        
        reasoning = f"Risk acceptable. Max position: {max_position_units:.2f} units. "
        reasoning += f"Stop-loss: ${stop_loss_price:.2f}, Take-profit: ${take_profit_price:.2f}"
        
        return AgentDecision(
            action='approve',  # Special action - indicates risk approval
            confidence=0.9,
            reasoning=reasoning,
            signals=signals
        )
    
    def _calculate_drawdown(self, current_value: float) -> float:
        """Calculate current drawdown from peak"""
        if self.peak_portfolio_value == 0:
            self.peak_portfolio_value = current_value
            return 0.0
        
        if current_value < self.peak_portfolio_value:
            return ((self.peak_portfolio_value - current_value) / self.peak_portfolio_value) * 100
        return 0.0
    
    def record_trade_result(self, pnl: float):
        """Record trade result for consecutive loss tracking"""
        if pnl < 0:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0
    
    def validate_trade(self, context: AgentContext, proposed_action: str, 
                       proposed_quantity: float) -> tuple:
        """
        Validate a proposed trade against risk parameters
        
        Returns:
            (is_valid: bool, adjusted_quantity: float, message: str)
        """
        # Get current risk assessment
        import asyncio
        decision = asyncio.run(self.analyze(context))
        
        risk_data = decision.signals.get('risk_assessment', {})
        
        if not risk_data.get('can_trade', True):
            return False, 0.0, "Trading halted due to risk limits"
        
        max_position = risk_data.get('max_position_size', 0)
        
        if proposed_quantity > max_position:
            return True, max_position, f"Position size reduced to {max_position:.2f} (max allowed)"
        
        return True, proposed_quantity, "Trade approved by risk manager"
