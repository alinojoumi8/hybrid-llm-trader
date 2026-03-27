#!/usr/bin/env python3
"""
30-Minute Central Bank Alert
Triggered by cb_daily_scheduler when event is 30 minutes away
"""
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))


def send_30min_alert(bank, event_time, timezone):
    """Generate and print 30-minute warning alert"""
    
    # Get affected pairs
    mappings = {
        'FOMC': ['EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD'],
        'ECB': ['EURUSD', 'EURGBP', 'EURJPY', 'DAX'],
        'BoE': ['GBPUSD', 'EURGBP', 'GBPJPY', 'FTSE100'],
        'BoJ': ['USDJPY', 'EURJPY', 'GBPJPY', 'Nikkei225'],
        'RBA': ['AUDUSD', 'AUDJPY', 'ASX200'],
        'BoC': ['USDCAD', 'CADJPY', 'USOIL'],
        'SNB': ['USDCHF', 'EURCHF', 'CHFJPY'],
    }
    pairs = mappings.get(bank, ['EURUSD'])
    
    # Pro tips by bank
    tips = {
        'FOMC': "Watch for dot plot changes - they move markets more than the rate decision",
        'ECB': "Lagarde's press conference often causes bigger moves than the rate decision",
        'BoE': "BoE is data-dependent - watch for forward guidance shifts",
        'BoJ': "YCC policy changes cause massive JPY gaps - be careful",
        'RBA': "RBA often surprises - AUD can gap 50+ pips",
        'BoC': "Oil correlation is high - watch USDCAD + crude together",
        'SNB': "Intervention risk always present - CHF can gap 100+ pips"
    }
    
    alert = f"""
╔══════════════════════════════════════════════════════════════╗
║  🚨 CENTRAL BANK EVENT - 30 MINUTES TO GO! 🚨               ║
╚══════════════════════════════════════════════════════════════╝

🏦 {bank} Rate Decision
🕐 Event Time: {event_time} {timezone}
⏰ Your Alert: 30 minutes before event

💱 AFFECTED PAIRS:
   {', '.join(pairs)}

⚡ IMMEDIATE ACTIONS REQUIRED:
   1. CLOSE 50% of open positions NOW
   2. CANCEL all pending orders
   3. WIDEN stop losses to 2x normal
   4. REDUCE position sizes
   5. PREPARE for 50-100 pip moves

🎯 TRADING PLAN:
   • Stay FLAT during announcement (5-15 min)
   • Wait for initial volatility to settle
   • Signal will generate automatically post-event
   • Entry on pullback, not breakout

💡 PRO TIP: {tips.get(bank, 'Watch for unexpected policy shifts')}

📊 Expected Impact: HIGH
🎲 Volatility: 50-100 pips typical
⏳ Signal Generation: ~5 min after event

---
🤖 Morpheus Central Bank Monitor
⚡ This is your 30-minute warning
"""
    print(alert)
    return alert


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--bank', required=True, help='Central bank name')
    parser.add_argument('--time', required=True, help='Event time')
    parser.add_argument('--tz', default='EST', help='Timezone')
    
    args = parser.parse_args()
    
    send_30min_alert(args.bank, args.time, args.tz)
