#!/usr/bin/env python3
"""Quick sanity check for central bank event feed."""
import asyncio
import sys
from datetime import datetime

sys.path.insert(0, '/home/ali/.openclaw/workspace/hybrid-llm-trader/hybrid-llm-trader')
from central_bank_monitor import CentralBankMonitor


async def main():
    monitor = CentralBankMonitor()
    events = await monitor.get_upcoming_events(30)
    now = datetime.now()

    print(f"Now: {now.isoformat(timespec='minutes')}")
    print(f"Upcoming events in next 30 days: {len(events)}")

    stale = [e for e in events if e.datetime < now]
    if stale:
        print("STALE EVENTS FOUND:")
        for e in stale[:10]:
            print(f"- {e.bank} {e.datetime.isoformat()} {e.timezone}")
        raise SystemExit(1)

    if events:
        first = events[0]
        print(f"Next: {first.bank} | {first.datetime.isoformat()} | {first.timezone}")
    else:
        print("No events found.")


if __name__ == '__main__':
    asyncio.run(main())
