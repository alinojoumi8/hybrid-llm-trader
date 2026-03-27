"""
LLM Decision Engine
Combines outputs from all agents to make final trading decisions
"""
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
import json

from agents import AgentDecision, AgentContext, agent_registry
from config import config


@dataclass
class TradingDecision:
    """Final trading decision from the engine"""
    symbol: str
    action: str  # 'buy', 'sell', 'hold'
    quantity: float
    confidence: float
    reasoning: str
    agent_decisions: Dict[str, AgentDecision] = field(default_factory=dict)
    risk_approved: bool = True
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'action': self.action,
            'quantity': round(self.quantity, 4),
            'confidence': round(self.confidence, 3),
            'reasoning': self.reasoning,
            'agent_decisions': {k: v.to_dict() for k, v in self.agent_decisions.items()},
            'risk_approved': self.risk_approved,
            'timestamp': self.timestamp.isoformat()
        }


class DecisionEngine:
    """
    LLM Decision Engine
    
    Combines outputs from multiple agents to make final trading decisions.
    Inspired by TradingAgents' debate mechanism and LLM-TradeBot's adversarial framework.
    """
    
    def __init__(self):
        self.config = config
        self.decision_history: List[TradingDecision] = []
    
    async def make_decision(self, symbol: str, context: AgentContext) -> TradingDecision:
        """
        Make a trading decision by aggregating all agent outputs
        
        Args:
            symbol: Trading symbol
            context: Shared agent context
            
        Returns:
            TradingDecision with final action
        """
        # Get decisions from all agents
        agent_decisions = await agent_registry.analyze_all(context)
        
        # Aggregate agent decisions
        return self._aggregate_decisions(symbol, agent_decisions, context)
    
    def _aggregate_decisions(self, symbol: str, agent_decisions: Dict[str, AgentDecision],
                            context: AgentContext) -> TradingDecision:
        """Aggregate agent decisions into a final trading decision"""
        
        # Extract individual decisions
        market_decision = agent_decisions.get('MarketAnalyst')
        sentiment_decision = agent_decisions.get('SentimentAnalyst')
        risk_decision = agent_decisions.get('RiskManager')
        portfolio_decision = agent_decisions.get('PortfolioManager')
        
        # Check risk approval first
        risk_approved = True
        if risk_decision:
            risk_data = risk_decision.signals.get('risk_assessment', {})
            risk_approved = risk_data.get('can_trade', True)
        
        # Count buy/sell signals
        buy_signals = []
        sell_signals = []
        hold_signals = []
        
        for agent_name, decision in agent_decisions.items():
            if decision.action == 'buy':
                buy_signals.append((agent_name, decision.confidence, decision.reasoning))
            elif decision.action == 'sell':
                sell_signals.append((agent_name, decision.confidence, decision.reasoning))
            else:
                hold_signals.append((agent_name, decision.confidence, decision.reasoning))
        
        # Determine action based on signal strength
        action = 'hold'
        confidence = 0.5
        reasoning_parts = []
        
        # Calculate weighted scores
        buy_score = sum(s[1] for s in buy_signals)
        sell_score = sum(s[1] for s in sell_signals)
        
        if len(buy_signals) > 0:
            buy_score /= len(buy_signals)
        if len(sell_signals) > 0:
            sell_score /= len(sell_signals)
        
        # Decision logic
        min_signals = 2  # Minimum signals needed for action
        
        if len(buy_signals) >= min_signals and buy_score > sell_score:
            action = 'buy'
            confidence = buy_score
            reasoning_parts.append(f"Bullish consensus from {len(buy_signals)} agents")
            for agent, conf, reason in buy_signals:
                reasoning_parts.append(f"  - {agent}: {reason[:80]}...")
        elif len(sell_signals) >= min_signals and sell_score > buy_score:
            action = 'sell'
            confidence = sell_score
            reasoning_parts.append(f"Bearish consensus from {len(sell_signals)} agents")
            for agent, conf, reason in sell_signals:
                reasoning_parts.append(f"  - {agent}: {reason[:80]}...")
        else:
            action = 'hold'
            confidence = 0.5
            if buy_signals or sell_signals:
                reasoning_parts.append("Mixed signals - no clear consensus")
            else:
                reasoning_parts.append("No significant signals detected")
        
        # Apply risk veto
        if not risk_approved:
            action = 'hold'
            confidence = 0.0
            reasoning_parts.append("[RISK VETO: Trading halted]")
        
        # Calculate quantity
        quantity = self._calculate_quantity(action, context, risk_decision)
        
        reasoning = "\n".join(reasoning_parts)
        
        decision = TradingDecision(
            symbol=symbol,
            action=action,
            quantity=quantity,
            confidence=confidence,
            reasoning=reasoning,
            agent_decisions=agent_decisions,
            risk_approved=risk_approved
        )
        
        # Store in history
        self.decision_history.append(decision)
        
        return decision
    
    def _calculate_quantity(self, action: str, context: AgentContext,
                           risk_decision: Optional[AgentDecision]) -> float:
        """Calculate trade quantity based on risk parameters"""
        
        if action == 'hold':
            return 0.0
        
        # Get max position size from risk manager
        max_position = 0
        if risk_decision:
            risk_data = risk_decision.signals.get('risk_assessment', {})
            max_position = risk_data.get('max_position_size', 0)
        
        # If no risk data, calculate based on portfolio config
        if max_position == 0:
            max_position_value = context.portfolio_value * (self.config.trading.max_position_pct / 100)
            max_position = max_position_value / context.current_price if context.current_price > 0 else 0
        
        # For sell orders, don't sell more than we have
        if action == 'sell' and context.current_position > 0:
            return min(max_position, context.current_position)
        
        return max_position
    
    def get_decision_history(self, limit: int = 50) -> List[TradingDecision]:
        """Get recent decision history"""
        return self.decision_history[-limit:]
    
    def explain_last_decision(self) -> str:
        """Get human-readable explanation of the last decision"""
        if not self.decision_history:
            return "No decisions made yet"
        
        decision = self.decision_history[-1]
        
        explanation = f"""
=== Trading Decision for {decision.symbol} ===
Action: {decision.action.upper()}
Quantity: {decision.quantity:.4f}
Confidence: {decision.confidence:.2%}
Risk Approved: {decision.risk_approved}

Reasoning:
{decision.reasoning}

Agent Inputs:
"""
        for agent_name, agent_dec in decision.agent_decisions.items():
            explanation += f"\n{agent_name}:\n"
            explanation += f"  Action: {agent_dec.action}\n"
            explanation += f"  Confidence: {agent_dec.confidence:.2%}\n"
            explanation += f"  Reason: {agent_dec.reasoning[:100]}...\n"
        
        return explanation


# Global instance
decision_engine = DecisionEngine()
