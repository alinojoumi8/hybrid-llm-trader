"""
Base Agent class for Hybrid LLM Trader
Inspired by AI-Trader's MCP approach and TradingAgents' specialization
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
import json

from config import config, LLMConfig


@dataclass
class AgentDecision:
    """Standard agent decision output"""
    action: str  # 'buy', 'sell', 'hold'
    confidence: float  # 0.0 to 1.0
    reasoning: str
    signals: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'action': self.action,
            'confidence': round(self.confidence, 3),
            'reasoning': self.reasoning,
            'signals': self.signals,
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class AgentContext:
    """Shared context for all agents"""
    symbol: str
    current_price: float
    portfolio_value: float
    available_cash: float
    current_position: float  # Number of units held
    market_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'symbol': self.symbol,
            'current_price': self.current_price,
            'portfolio_value': self.portfolio_value,
            'available_cash': self.available_cash,
            'current_position': self.current_position,
            'market_data': self.market_data
        }


class BaseAgent(ABC):
    """Base class for all trading agents"""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.llm_config = config.llm
        self.memory: List[Dict[str, Any]] = []
    
    @abstractmethod
    async def analyze(self, context: AgentContext) -> AgentDecision:
        """
        Analyze market conditions and return a decision
        
        Args:
            context: Shared agent context with market data
            
        Returns:
            AgentDecision with action, confidence, and reasoning
        """
        pass
    
    def store_memory(self, decision: AgentDecision, outcome: Optional[Dict] = None):
        """Store decision in memory for learning"""
        memory_entry = {
            'timestamp': datetime.now().isoformat(),
            'agent': self.name,
            'decision': decision.to_dict(),
            'outcome': outcome
        }
        self.memory.append(memory_entry)
        
        # Keep only last 100 memories
        if len(self.memory) > 100:
            self.memory = self.memory[-100:]
    
    def get_memory(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent memories"""
        return self.memory[-limit:]
    
    def format_prompt(self, template: str, **kwargs) -> str:
        """Format a prompt template with context"""
        return template.format(**kwargs)
    
    async def call_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Call LLM with the configured provider
        
        This is a simplified implementation - in production,
        this would use the actual LLM client's API
        """
        # Placeholder - actual implementation would use OpenAI, Anthropic, etc.
        return f"[LLM Response Placeholder] Analysis of: {prompt[:100]}..."
    
    def validate_decision(self, decision: AgentDecision, context: AgentContext) -> AgentDecision:
        """Validate and potentially modify a decision based on constraints"""
        # Ensure confidence is within bounds
        decision.confidence = max(0.0, min(1.0, decision.confidence))
        
        # Ensure action is valid
        if decision.action not in ['buy', 'sell', 'hold']:
            decision.action = 'hold'
            decision.reasoning += " [Action normalized to 'hold']"
        
        return decision


class AgentRegistry:
    """Registry for managing multiple agents"""
    
    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
    
    def register(self, agent: BaseAgent):
        """Register an agent"""
        self.agents[agent.name] = agent
    
    def get(self, name: str) -> Optional[BaseAgent]:
        """Get an agent by name"""
        return self.agents.get(name)
    
    def get_all(self) -> Dict[str, BaseAgent]:
        """Get all registered agents"""
        return self.agents.copy()
    
    async def analyze_all(self, context: AgentContext) -> Dict[str, AgentDecision]:
        """Run all enabled agents and collect decisions"""
        decisions = {}
        for name, agent in self.agents.items():
            try:
                decision = await agent.analyze(context)
                decisions[name] = decision
            except Exception as e:
                # Log error but continue with other agents
                decisions[name] = AgentDecision(
                    action='hold',
                    confidence=0.0,
                    reasoning=f"Error during analysis: {str(e)}"
                )
        return decisions


# Global registry
agent_registry = AgentRegistry()
