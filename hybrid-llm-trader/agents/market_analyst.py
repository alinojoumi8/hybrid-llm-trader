"""
Market Analyst Agent
Analyzes COT data and technical indicators using Market Intelligence OS
"""
from typing import Dict, Any
from agents.base_agent import BaseAgent, AgentDecision, AgentContext
from data import get_cot_provider, get_market_data_provider
from data.market_intel_connector import get_market_intel_connector


class MarketAnalystAgent(BaseAgent):
    """
    Market Analyst Agent - Analyzes COT positioning and technical indicators
    
    Combines:
    - COT (Commitment of Traders) smart money signals from Market Intel OS
    - Technical analysis (RSI, MACD, Moving Averages)
    - Real price data from Market Intel OS
    """
    
    def __init__(self):
        super().__init__(
            name="MarketAnalyst",
            description="Analyzes COT data and technical indicators for trading signals"
        )
        self.cot_provider = get_cot_provider()
        self.market_provider = get_market_data_provider()
        self.mi_connector = get_market_intel_connector()
        self.use_real_data = True  # Toggle between real and mock data
    
    async def analyze(self, context: AgentContext) -> AgentDecision:
        """Analyze market conditions and return decision"""
        
        symbol = context.symbol
        signals = {}
        
        # Try to get real data from Market Intelligence OS first
        if self.use_real_data:
            try:
                mi_signals = self.mi_connector.get_all_signals(symbol)
                
                # Process COT from Market Intel
                cot_data = mi_signals.get('cot')
                if cot_data:
                    signals['cot'] = {
                        'signal_type': cot_data.signal_type.lower(),
                        'strength': cot_data.signal_strength / 10,  # Normalize to 0-1
                        'reason': f"Commercials {cot_data.commercial_percentile:.0f}th percentile - {cot_data.signal_type}",
                        'commercial_extreme': cot_data.commercial_percentile > 80 or cot_data.commercial_percentile < 20,
                        'commercial_net': cot_data.commercial_net_position,
                        'percentile': cot_data.commercial_percentile,
                        'source': 'MarketIntelOS'
                    }
                
                # Process price data from Market Intel
                price_data = mi_signals.get('price')
                if price_data:
                    signals['price'] = {
                        'price': price_data.price,
                        'change': price_data.change,
                        'change_percent': price_data.change_percent,
                        'volume': price_data.volume,
                        'source': 'MarketIntelOS'
                    }
                    
            except Exception as e:
                print(f"[MarketAnalyst] Market Intel data unavailable: {e}")
                signals['data_source'] = 'fallback'
        
        # Fallback to mock data if real data not available
        if 'cot' not in signals:
            cot_signal = self.cot_provider.get_signal_for_symbol(symbol)
            if cot_signal:
                signals['cot'] = {
                    'signal_type': cot_signal.signal_type,
                    'strength': cot_signal.strength,
                    'reason': cot_signal.reason,
                    'commercial_extreme': cot_signal.commercial_extreme,
                    'source': 'mock'
                }
        
        # Get technical indicators (from Alpha Vantage or mock)
        try:
            rsi = await self.market_provider.get_rsi(symbol)
            macd_data = await self.market_provider.get_macd(symbol)
            
            signals['technical'] = {
                'rsi': rsi,
                'macd': macd_data.get('macd'),
                'macd_signal': macd_data.get('signal')
            }
            
            # Determine technical signal
            tech_signals = []
            if rsi is not None:
                if rsi < 30:
                    tech_signals.append(('oversold', 0.7))
                elif rsi > 70:
                    tech_signals.append(('overbought', 0.7))
            
            if macd_data.get('macd') and macd_data.get('signal'):
                if macd_data['macd'] > macd_data['signal']:
                    tech_signals.append(('macd_bullish', 0.5))
                else:
                    tech_signals.append(('macd_bearish', 0.5))
            
            signals['technical']['interpretation'] = tech_signals
        except Exception as e:
            signals['technical'] = {'error': str(e)}
        
        # Aggregate signals into decision
        return self._aggregate_signals(signals, symbol)
    
    def _aggregate_signals(self, signals: Dict[str, Any], symbol: str) -> AgentDecision:
        """Aggregate multiple signals into a decision"""
        
        bullish_signals = []
        bearish_signals = []
        
        # Analyze COT signal
        cot = signals.get('cot', {})
        if cot.get('signal_type') == 'bullish':
            bullish_signals.append(('COT', cot.get('strength', 0), cot.get('reason', '')))
        elif cot.get('signal_type') == 'bearish':
            bearish_signals.append(('COT', cot.get('strength', 0), cot.get('reason', '')))
        
        # Analyze technical signals
        tech = signals.get('technical', {})
        interpretation = tech.get('interpretation', [])
        
        for signal_type, strength in interpretation:
            if signal_type == 'oversold':
                bullish_signals.append(('Technical', strength, 'RSI oversold (<30)'))
            elif signal_type == 'overbought':
                bearish_signals.append(('Technical', strength, 'RSI overbought (>70)'))
            elif signal_type == 'macd_bullish':
                bullish_signals.append(('Technical', strength, 'MACD bullish crossover'))
            elif signal_type == 'macd_bearish':
                bearish_signals.append(('Technical', strength, 'MACD bearish crossover'))
        
        # Make decision
        if len(bullish_signals) > len(bearish_signals):
            avg_strength = sum(s[1] for s in bullish_signals) / len(bullish_signals)
            reasoning = f"Bullish signals: " + "; ".join([f"{s[0]} ({s[2]})" for s in bullish_signals])
            return AgentDecision(
                action='buy',
                confidence=avg_strength,
                reasoning=reasoning,
                signals=signals
            )
        elif len(bearish_signals) > len(bullish_signals):
            avg_strength = sum(s[1] for s in bearish_signals) / len(bearish_signals)
            reasoning = f"Bearish signals: " + "; ".join([f"{s[0]} ({s[2]})" for s in bearish_signals])
            return AgentDecision(
                action='sell',
                confidence=avg_strength,
                reasoning=reasoning,
                signals=signals
            )
        else:
            return AgentDecision(
                action='hold',
                confidence=0.5,
                reasoning="Mixed or neutral signals - no clear directional bias",
                signals=signals
            )
