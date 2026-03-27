"""
Utility functions
"""
import json
from datetime import datetime, date
from typing import Any


class DateTimeEncoder(json.JSONEncoder):
    """JSON encoder that handles datetime objects"""
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, date):
            return obj.isoformat()
        return super().default(obj)


def format_currency(value: float, currency: str = "USD") -> str:
    """Format a value as currency"""
    if currency == "USD":
        return f"${value:,.2f}"
    return f"{value:,.2f} {currency}"


def format_percentage(value: float, decimals: int = 2) -> str:
    """Format a value as percentage"""
    return f"{value:.{decimals}f}%"


def truncate_string(s: str, max_length: int = 100) -> str:
    """Truncate a string with ellipsis"""
    if len(s) <= max_length:
        return s
    return s[:max_length - 3] + "..."


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safely divide two numbers"""
    if denominator == 0:
        return default
    return numerator / denominator
