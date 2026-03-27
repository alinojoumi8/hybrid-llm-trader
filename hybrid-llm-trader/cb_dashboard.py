"""
Central Bank Dashboard
Visual web dashboard for upcoming CB events and signals
"""
import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

from central_bank_monitor import CentralBankMonitor, CentralBankEvent
from cb_event_countdown import CBEventCountdown


class CBDashboard:
    """
    HTML Dashboard Generator for Central Bank Events
    
    Creates a visual web dashboard showing:
    - Upcoming events timeline
    - Event countdown timers
    - Affected currency pairs
    - Risk status indicators
    - Historical performance (if available)
    """
    
    def __init__(self):
        self.monitor = CentralBankMonitor()
        self.output_dir = Path('./dashboard')
        self.output_dir.mkdir(exist_ok=True)
    
    async def generate_dashboard(self) -> str:
        """Generate HTML dashboard"""
        
        # Get data
        events = await self.monitor.get_upcoming_events(90)
        next_event = events[0] if events else None
        
        # Calculate countdown
        countdown = CBEventCountdown()
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Central Bank Monitor Dashboard</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            min-height: 100vh;
            color: #fff;
            padding: 20px;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}
        
        header {{
            text-align: center;
            padding: 30px 0;
            border-bottom: 2px solid rgba(255,255,255,0.2);
            margin-bottom: 30px;
        }}
        
        header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }}
        
        header .subtitle {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        
        .stat-card {{
            background: rgba(255,255,255,0.1);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 20px;
            text-align: center;
            border: 1px solid rgba(255,255,255,0.2);
            transition: transform 0.3s;
        }}
        
        .stat-card:hover {{
            transform: translateY(-5px);
        }}
        
        .stat-card .number {{
            font-size: 2.5em;
            font-weight: bold;
            color: #4CAF50;
        }}
        
        .stat-card .label {{
            font-size: 0.9em;
            opacity: 0.8;
            margin-top: 5px;
        }}
        
        .next-event {{
            background: rgba(255,255,255,0.15);
            border-radius: 20px;
            padding: 30px;
            margin-bottom: 30px;
            border: 2px solid #FFD700;
        }}
        
        .next-event h2 {{
            font-size: 1.8em;
            margin-bottom: 20px;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        .countdown {{
            font-size: 3em;
            font-weight: bold;
            text-align: center;
            margin: 20px 0;
            color: #FFD700;
            text-shadow: 0 0 20px rgba(255,215,0,0.5);
        }}
        
        .event-details {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }}
        
        .detail-box {{
            background: rgba(0,0,0,0.2);
            padding: 15px;
            border-radius: 10px;
        }}
        
        .detail-box h3 {{
            font-size: 0.9em;
            opacity: 0.7;
            margin-bottom: 5px;
        }}
        
        .detail-box .value {{
            font-size: 1.3em;
            font-weight: bold;
        }}
        
        .timeline {{
            background: rgba(255,255,255,0.1);
            border-radius: 20px;
            padding: 30px;
        }}
        
        .timeline h2 {{
            font-size: 1.8em;
            margin-bottom: 20px;
        }}
        
        .event-item {{
            display: flex;
            align-items: center;
            padding: 15px;
            margin-bottom: 10px;
            background: rgba(255,255,255,0.05);
            border-radius: 10px;
            border-left: 4px solid #4CAF50;
            transition: all 0.3s;
        }}
        
        .event-item:hover {{
            background: rgba(255,255,255,0.1);
            transform: translateX(5px);
        }}
        
        .event-item.high-impact {{
            border-left-color: #f44336;
        }}
        
        .event-date {{
            min-width: 120px;
            font-weight: bold;
        }}
        
        .event-bank {{
            min-width: 80px;
            font-size: 1.2em;
        }}
        
        .event-type {{
            flex: 1;
            opacity: 0.9;
        }}
        
        .event-pairs {{
            font-size: 0.85em;
            opacity: 0.7;
        }}
        
        .impact-badge {{
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.8em;
            font-weight: bold;
            text-transform: uppercase;
        }}
        
        .impact-high {{
            background: #f44336;
        }}
        
        .bank-colors {{
            FOMC: #1e88e5;
            ECB: #43a047;
            BoE: #e53935;
            BoJ: #fb8c00;
            RBA: #8e24aa;
            BoC: #00acc1;
            SNB: #f4511e;
        }}
        
        footer {{
            text-align: center;
            padding: 30px;
            opacity: 0.7;
            font-size: 0.9em;
        }}
        
        .refresh-time {{
            text-align: center;
            opacity: 0.6;
            margin-bottom: 20px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🏦 Central Bank Monitor</h1>
            <p class="subtitle">Real-time tracking of FOMC, ECB, BoE, BoJ, RBA, BoC, SNB</p>
        </header>
        
        <div class="refresh-time">
            Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S EST')}
        </div>
        
        <div class="stats-grid">
            <div class="stat-card">
                <div class="number">{len(events)}</div>
                <div class="label">Upcoming Events<br>(Next 90 Days)</div>
            </div>
            <div class="stat-card">
                <div class="number">{len([e for e in events if e.bank == 'FOMC'])}</div>
                <div class="label">FOMC Meetings</div>
            </div>
            <div class="stat-card">
                <div class="number">{len([e for e in events if e.bank == 'ECB'])}</div>
                <div class="label">ECB Meetings</div>
            </div>
            <div class="stat-card">
                <div class="number">7</div>
                <div class="label">Central Banks<br>Monitored</div>
            </div>
        </div>
        
        {self._generate_next_event_html(next_event, countdown) if next_event else ''}
        
        <div class="timeline">
            <h2>📅 Upcoming Events Timeline</h2>
            {self._generate_timeline_html(events[:15])}
        </div>
        
        <footer>
            <p>🤖 Generated by Morpheus Central Bank Monitor</p>
            <p>Data updates every 15 minutes | Trading signals generated post-event</p>
        </footer>
    </div>
    
    <script>
        // Auto-refresh every 5 minutes
        setTimeout(function() {{
            location.reload();
        }}, 300000);
    </script>
</body>
</html>"""
        
        # Save file
        filepath = self.output_dir / 'cb_dashboard.html'
        with open(filepath, 'w') as f:
            f.write(html)
        
        return str(filepath)
    
    def _generate_next_event_html(self, event: CentralBankEvent, countdown) -> str:
        """Generate HTML for next event section"""
        minutes = countdown._minutes_until_event(event)
        hours = int(minutes // 60)
        mins = int(minutes % 60)
        days = int(hours // 24)
        remaining_hours = int(hours % 24)
        
        pairs = self.monitor.signal_generator.pair_mappings.get(event.bank, ['EURUSD'])
        
        countdown_str = f""
        if days > 0:
            countdown_str = f"{days}d {remaining_hours}h {mins}m"
        else:
            countdown_str = f"{hours}h {mins}m"
        
        return f"""
        <div class="next-event">
            <h2>🎯 Next Event</h2>
            <div class="countdown">{countdown_str}</div>
            <div class="event-details">
                <div class="detail-box">
                    <h3>Central Bank</h3>
                    <div class="value">{event.bank}</div>
                </div>
                <div class="detail-box">
                    <h3>Date & Time</h3>
                    <div class="value">{event.datetime.strftime('%b %d, %H:%M')} {event.timezone}</div>
                </div>
                <div class="detail-box">
                    <h3>Event Type</h3>
                    <div class="value">{event.event_type.value.replace('_', ' ').title()}</div>
                </div>
                <div class="detail-box">
                    <h3>Impact Level</h3>
                    <div class="value" style="color: #f44336;">{event.impact_forecast.upper()}</div>
                </div>
                <div class="detail-box" style="grid-column: 1 / -1;">
                    <h3>Affected Pairs</h3>
                    <div class="value">{', '.join(pairs)}</div>
                </div>
            </div>
        </div>
        """
    
    def _generate_timeline_html(self, events: list) -> str:
        """Generate HTML for timeline"""
        html = ""
        
        for event in events:
            pairs = self.monitor.signal_generator.pair_mappings.get(event.bank, ['EURUSD'])
            pairs_str = ', '.join(pairs[:3]) + ('...' if len(pairs) > 3 else '')
            
            impact_class = 'high-impact' if event.impact_forecast == 'high' else ''
            
            html += f"""
            <div class="event-item {impact_class}">
                <div class="event-date">{event.datetime.strftime('%b %d')}</div>
                <div class="event-bank">{event.bank}</div>
                <div class="event-type">{event.event_type.value.replace('_', ' ').title()}</div>
                <div class="event-pairs">{pairs_str}</div>
                <span class="impact-badge impact-{event.impact_forecast}">{event.impact_forecast}</span>
            </div>
            """
        
        return html


async def main():
    """Generate dashboard"""
    dashboard = CBDashboard()
    filepath = await dashboard.generate_dashboard()
    print(f"✅ Dashboard generated: {filepath}")
    
    # Print file path for opening
    print(f"\nOpen in browser: file://{filepath}")


if __name__ == "__main__":
    asyncio.run(main())
