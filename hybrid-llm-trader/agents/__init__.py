"""
Agent module initialization and registration
"""
from agents.base_agent import BaseAgent, AgentDecision, AgentContext, agent_registry
from agents.market_analyst import MarketAnalystAgent
from agents.sentiment_analyst import SentimentAnalystAgent
from agents.risk_manager import RiskManagerAgent
from agents.portfolio_manager import PortfolioManagerAgent


def register_agents():
    """Register all agents with the global registry"""
    # Clear existing registrations
    agent_registry.agents.clear()
    
    # Register agents
    agent_registry.register(MarketAnalystAgent())
    agent_registry.register(SentimentAnalystAgent())
    agent_registry.register(RiskManagerAgent())
    agent_registry.register(PortfolioManagerAgent())
    
    print(f"✅ Registered {len(agent_registry.agents)} agents")
    return agent_registry


def get_agent(name: str) -> BaseAgent:
    """Get an agent by name"""
    return agent_registry.get(name)


def get_all_agents() -> dict:
    """Get all registered agents"""
    return agent_registry.get_all()


__all__ = [
    'BaseAgent',
    'AgentDecision',
    'AgentContext',
    'agent_registry',
    'MarketAnalystAgent',
    'SentimentAnalystAgent',
    'RiskManagerAgent',
    'PortfolioManagerAgent',
    'register_agents',
    'get_agent',
    'get_all_agents',
]
