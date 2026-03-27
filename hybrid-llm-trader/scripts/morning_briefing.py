#!/usr/bin/env python3
"""
Morning Trading Briefing Generator
Covers: forex, gold, crypto, indices + central bank events + overnight news sentiment
Run daily before market open (7:30 AM EST recommended)
"""

import asyncio
import json
import sys
import os
from datetime import datetime, date
from pathlib import Path

# ── Simple fetch without external deps ──────────────────────────────────────
def fetch(url: str) -> dict | None:
    try:
        import urllib.request
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except Exception:
        return None

# ── Market data ─────────────────────────────────────────────────────────────
def get_forex():
    """Major pairs via frankfurter.app (free, no key)"""
    data = fetch("https://api.frankfurter.app/latest?from=EUR&to=USD,GBP,JPY,CAD,AUD,CHF")
    if not data:
        return {}
    rates = data.get("rates", {})
    return {
        "EUR/USD": round(1 / rates.get("USD", 1), 5),
        "GBP/USD": round(rates.get("GBP", 1) / rates.get("USD", 1), 5),
        "USD/JPY": round(rates.get("JPY", 1), 3),
        "USD/CAD": round(rates.get("CAD", 1), 3),
        "AUD/USD": round(rates.get("AUD", 1), 3),
        "USD/CHF": round(rates.get("CHF", 1), 3),
    }

def get_gold():
    """Gold via GoldAPI.io free tier (or stub)"""
    key = os.environ.get("GOLDAPI_KEY", "")
    if not key:
        return {"price": None, "note": "Set GOLDAPI_KEY env var for live gold price"}
    data = fetch(f"https://www.goldapi.io/api/XAU/USD?access_token={key}")
    if data and "price" in data:
        return {"price": data["price"], "currency": "USD", "unit": "oz"}
    return {"price": None, "note": "Could not fetch gold price"}

def get_crypto():
    """Crypto via CoinGecko free API"""
    data = fetch("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd&include_24hr_change=true")
    if not data:
        return {}
    return {
        "BTC/USD": {"price": data.get("bitcoin", {}).get("usd"), "change_24h": data.get("bitcoin", {}).get("usd_24h_change")},
        "ETH/USD": {"price": data.get("ethereum", {}).get("usd"), "change_24h": data.get("ethereum", {}).get("usd_24h_change")},
    }

def get_indices():
    """US indices via YAHOO finance (no key)"""
    tickers = {"^GSPC": "S&P 500", "^DJI": "Dow Jones", "^IXIC": "NASDAQ"}
    result = {}
    for sym, name in tickers.items():
        # Use query1.finance.yahoo.com v8
        data = fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range=2d")
        if data and "chart" in data and "result" in data["chart"] and data["chart"]["result"]:
            try:
                meta = data["chart"]["result"][0]["meta"]
                price = meta.get("regularMarketPrice")
                prev = meta.get("previousClose") or meta.get("chartPreviousClose")
                chg = ((price - prev) / prev * 100) if price and prev else 0
                result[name] = {"price": price, "change_pct": round(chg, 2)}
            except Exception:
                result[name] = {"price": None, "change_pct": None}
        else:
            result[name] = {"price": None, "change_pct": None}
    return result

# ── Central bank events ─────────────────────────────────────────────────────
def get_cb_events():
    """Return today's CB events from stored schedule"""
    today = date.today().isoformat()
    schedule_file = Path.home() / ".openclaw/workspace/hybrid-llm-trader/hybrid-llm-trader/data/cb_schedule.json"
    if schedule_file.exists():
        try:
            with open(schedule_file) as f:
                schedule = json.load(f)
            today_events = [e for e in schedule.get("events", []) if e.get("date") == today]
            return today_events
        except Exception:
            pass
    return []

# ── Main ────────────────────────────────────────────────────────────────────
def generate():
    today = datetime.now().strftime("%A, %B %d, %Y")
    lines = [
        "=" * 60,
        f"📊 TRADING BRIEFING — {today}",
        "=" * 60,
        "",
    ]

    # Forex
    forex = get_forex()
    if forex:
        lines.append("💱 FOREX")
        lines.append("-" * 40)
        for pair, rate in forex.items():
            if rate:
                lines.append(f"  {pair:<10} {rate}")
            else:
                lines.append(f"  {pair:<10} N/A")
        lines.append("")

    # Gold
    gold = get_gold()
    lines.append("🥇 GOLD")
    lines.append("-" * 40)
    if gold.get("price"):
        lines.append(f"  XAU/USD   ${gold['price']:,.2f}/oz")
    else:
        lines.append(f"  {gold.get('note', 'Unavailable')}")
    lines.append("")

    # Crypto
    crypto = get_crypto()
    if crypto:
        lines.append("🪙 CRYPTO")
        lines.append("-" * 40)
        for pair, data in crypto.items():
            if data.get("price"):
                chg = data.get("change_24h", 0)
                arrow = "🔴" if chg < 0 else "🟢"
                lines.append(f"  {pair:<10} ${data['price']:,.0f}  {arrow} {chg:+.2f}%")
            else:
                lines.append(f"  {pair:<10} N/A")
        lines.append("")

    # Indices
    indices = get_indices()
    if indices:
        lines.append("📈 INDICES")
        lines.append("-" * 40)
        for name, data in indices.items():
            if data.get("price"):
                chg = data.get("change_pct", 0)
                arrow = "🔴" if chg < 0 else "🟢"
                lines.append(f"  {name:<12} {data['price']:,.2f}  {arrow} {chg:+.2f}%")
            else:
                lines.append(f"  {name:<12} N/A")
        lines.append("")

    # Central bank events
    events = get_cb_events()
    lines.append("🏦 CENTRAL BANK EVENTS (Today)")
    lines.append("-" * 40)
    if events:
        for e in events:
            lines.append(f"  • [{e.get('time','--:--')}] {e.get('country','--')} {e.get('event','--')}")
            if e.get('impact'):
                lines.append(f"    Impact: {e['impact']}")
    else:
        lines.append("  No scheduled events today ✅")
    lines.append("")

    # Key levels / notes placeholder
    lines += [
        "📋 SESSION NOTES",
        "-" * 40,
        "  [Edit this section with your notes before market open]",
        "",
        "=" * 60,
        f"Generated: {datetime.now().strftime('%H:%M:%S %Z')}",
        "=" * 60,
    ]

    report = "\n".join(lines)
    print(report)
    return report

if __name__ == "__main__":
    generate()
