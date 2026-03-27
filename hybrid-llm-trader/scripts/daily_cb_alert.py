#!/usr/bin/env python3
"""
Daily Central Bank Alert Script
Run via cron to send daily updates on upcoming central bank events

DATA SOURCE: Alpha Vantage Economic Calendar (premium API)
FALLBACK: Manual calendar if API unavailable
"""
import sys
sys.path.insert(0, '/home/ali/.openclaw/workspace/hybrid-llm-trader/hybrid-llm-trader')

from central_bank_monitor import CentralBankMonitor
import asyncio

async def send_daily_alert():
    """Generate and send daily central bank alert"""
    monitor = CentralBankMonitor()
    
    # Get next event (uses Alpha Vantage if available, else manual)
    next_event = await monitor.get_next_event()
    
    if not next_event:
        print("No upcoming central bank events.")
        return
    
    # Generate alert
    alert = monitor.generate_pre_event_alert(next_event)
    
    # Get events in next 30 days for context
    upcoming = await monitor.get_upcoming_events(30)
    
    # Determine data source
    data_source = "Alpha Vantage API" if monitor.calendar.use_av else "Manual Calendar"
    
    # Add summary
    alert += f"""

📅 Summary (Next 30 Days):
• Total Events: {len(upcoming)}
• FOMC: {len([e for e in upcoming if e.bank == 'FOMC'])}
• ECB: {len([e for e in upcoming if e.bank == 'ECB'])}
• BoE: {len([e for e in upcoming if e.bank == 'BoE'])}
• BoJ: {len([e for e in upcoming if e.bank == 'BoJ'])}

📡 Data Source: {data_source}

💡 Tip: Central bank events often cause 50-100 pip moves in forex pairs.
Prepare your risk management accordingly.

---
🤖 Sent by Morpheus Central Bank Monitor
"""
    
    print(alert)
    
    # Save to file for reference
    with open('/home/ali/.openclaw/workspace/hybrid-llm-trader/hybrid-llm-trader/data/central_bank/daily_alert.txt', 'w') as f:
        f.write(alert)
    
    return alert

if __name__ == "__main__":
    asyncio.run(send_daily_alert())
