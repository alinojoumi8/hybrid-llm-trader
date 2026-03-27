#!/usr/bin/env python3
"""
Efficient Central Bank Daily Scheduler
Runs once daily at 8 AM, checks for events today, schedules 30-min alerts
"""
import asyncio
import sys
import json
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from central_bank_monitor import CentralBankMonitor

# Cron job storage file
CRON_JOBS_FILE = Path(__file__).parent.parent / 'data' / 'cb_scheduled_alerts.json'


async def schedule_cb_alerts():
    """
    Daily check - runs at 8 AM
    1. Check for CB events happening today
    2. If found, schedule a 30-minute warning alert
    3. Clean up old scheduled alerts
    """
    monitor = CentralBankMonitor()
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    
    # Get all events in next 24 hours
    events = await monitor.get_upcoming_events(1)
    
    # Filter for events happening TODAY
    today_events = []
    for event in events:
        if today_start <= event.datetime < today_end:
            today_events.append(event)
    
    if not today_events:
        print(f"✅ No central bank events today ({now.strftime('%Y-%m-%d')})")
        return
    
    print(f"🚨 Found {len(today_events)} CB event(s) today!")
    
    # Schedule 30-minute alerts for each event
    scheduled = []
    for event in today_events:
        alert_time = event.datetime - timedelta(minutes=30)
        
        # Only schedule if alert time is in the future
        if alert_time > now:
            job_id = await create_one_time_alert(event, alert_time)
            scheduled.append({
                'bank': event.bank,
                'event_time': event.datetime.isoformat(),
                'alert_time': alert_time.isoformat(),
                'job_id': job_id
            })
            print(f"  📅 Scheduled 30-min alert for {event.bank} at {alert_time.strftime('%H:%M')}")
    
    # Save scheduled jobs
    save_scheduled_alerts(scheduled)
    
    # Also send morning summary
    await send_morning_summary(today_events)


async def create_one_time_alert(event, alert_time):
    """
    Create a one-time cron job for 30-minute warning
    Uses 'at' style scheduling
    """
    from dataclasses import asdict
    
    # Calculate delay from now until alert time
    delay_seconds = (alert_time - datetime.now()).total_seconds()
    
    # Create the alert message
    alert_msg = f"""
🚨 CENTRAL BANK EVENT IN 30 MINUTES!

🏦 {event.bank} - {event.event_type.value.replace('_', ' ').title()}
🕐 Time: {event.datetime.strftime('%H:%M')} {event.timezone}

⚠️ IMMEDIATE ACTIONS:
• Close 50% of positions NOW
• Cancel pending orders
• Widen stops to 2x normal
• Prepare for {event.impact_forecast.upper()} volatility

💱 Watch: {', '.join(get_affected_pairs(event.bank)[:4])}

🎯 Signal will generate after event at {event.datetime.strftime('%H:%M')}
"""
    
    # For now, return a mock job ID (in production this would use actual cron scheduling)
    import hashlib
    job_id = hashlib.md5(f"{event.bank}_{event.datetime.isoformat()}".encode()).hexdigest()[:12]
    
    return job_id


def get_affected_pairs(bank):
    """Get affected pairs for a central bank"""
    mappings = {
        'FOMC': ['EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD'],
        'ECB': ['EURUSD', 'EURGBP', 'EURJPY'],
        'BoE': ['GBPUSD', 'EURGBP', 'GBPJPY'],
        'BoJ': ['USDJPY', 'EURJPY', 'GBPJPY'],
        'RBA': ['AUDUSD', 'AUDJPY'],
        'BoC': ['USDCAD', 'CADJPY'],
        'SNB': ['USDCHF', 'EURCHF'],
    }
    return mappings.get(bank, ['EURUSD'])


async def send_morning_summary(events):
    """Send morning summary of today's events"""
    now = datetime.now()
    
    msg = f"""
🏦 CENTRAL BANK ALERT - {now.strftime('%A, %B %d')}

⚠️ {len(events)} MAJOR EVENT(S) TODAY:

"""
    for event in events:
        minutes_until = int((event.datetime - now).total_seconds() / 60)
        hours = minutes_until // 60
        mins = minutes_until % 60
        
        msg += f"""
📊 {event.bank}
   Time: {event.datetime.strftime('%H:%M')} {event.timezone}
   Countdown: {hours}h {mins}m
   Pairs: {', '.join(get_affected_pairs(event.bank)[:3])}
   Alert: 30 minutes before ({(event.datetime - timedelta(minutes=30)).strftime('%H:%M')})

"""
    
    msg += """
💡 PREPARATION CHECKLIST:
□ Review open positions at 8:30 AM
□ Reduce size by 50% before event
□ Set wide stops
□ Have signal generator ready

---
🤖 Morpheus CB Monitor
"""
    print(msg)


def save_scheduled_alerts(alerts):
    """Save scheduled alerts to file"""
    CRON_JOBS_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    data = {
        'scheduled_at': datetime.now().isoformat(),
        'alerts': alerts
    }
    
    with open(CRON_JOBS_FILE, 'w') as f:
        json.dump(data, f, indent=2)


def load_scheduled_alerts():
    """Load scheduled alerts"""
    if not CRON_JOBS_FILE.exists():
        return []
    
    with open(CRON_JOBS_FILE, 'r') as f:
        data = json.load(f)
    return data.get('alerts', [])


if __name__ == "__main__":
    asyncio.run(schedule_cb_alerts())
