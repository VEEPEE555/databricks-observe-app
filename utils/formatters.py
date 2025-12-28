"""Formatting utilities for display purposes."""

from typing import Union


def format_currency(value: Union[int, float], currency: str = "USD") -> str:
    """Format a number as currency.

    Args:
        value: Numeric value to format
        currency: Currency code (default: USD)

    Returns:
        Formatted currency string
    """
    if value is None:
        return "$0.00"

    if currency == "USD":
        return f"${value:,.2f}"
    else:
        return f"{value:,.2f} {currency}"


def format_number(value: Union[int, float], decimals: int = 2) -> str:
    """Format a number with thousands separators.

    Args:
        value: Numeric value to format
        decimals: Number of decimal places

    Returns:
        Formatted number string
    """
    if value is None:
        return "0"

    if decimals == 0:
        return f"{int(value):,}"
    else:
        return f"{value:,.{decimals}f}"


def format_duration(milliseconds: Union[int, float]) -> str:
    """Format duration from milliseconds to human-readable string.

    Args:
        milliseconds: Duration in milliseconds

    Returns:
        Formatted duration string (e.g., "2h 30m 15s")
    """
    if milliseconds is None or milliseconds < 0:
        return "0s"

    seconds = milliseconds / 1000
    minutes = seconds / 60
    hours = minutes / 60
    days = hours / 24

    if days >= 1:
        return f"{int(days)}d {int(hours % 24)}h {int(minutes % 60)}m"
    elif hours >= 1:
        return f"{int(hours)}h {int(minutes % 60)}m {int(seconds % 60)}s"
    elif minutes >= 1:
        return f"{int(minutes)}m {int(seconds % 60)}s"
    else:
        return f"{seconds:.1f}s"


def format_bytes(bytes_value: Union[int, float]) -> str:
    """Format bytes to human-readable size.

    Args:
        bytes_value: Size in bytes

    Returns:
        Formatted size string (e.g., "1.5 GB")
    """
    if bytes_value is None or bytes_value < 0:
        return "0 B"

    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    unit_index = 0
    value = float(bytes_value)

    while value >= 1024 and unit_index < len(units) - 1:
        value /= 1024
        unit_index += 1

    return f"{value:.2f} {units[unit_index]}"


def format_percentage(value: Union[int, float], decimals: int = 1) -> str:
    """Format a number as a percentage.

    Args:
        value: Numeric value (0-100)
        decimals: Number of decimal places

    Returns:
        Formatted percentage string
    """
    if value is None:
        return "0%"

    return f"{value:.{decimals}f}%"


def format_dbu(dbu_value: Union[int, float]) -> str:
    """Format DBU value with appropriate precision.

    Args:
        dbu_value: DBU value

    Returns:
        Formatted DBU string
    """
    if dbu_value is None:
        return "0 DBUs"

    if dbu_value >= 1000:
        return f"{dbu_value:,.0f} DBUs"
    else:
        return f"{dbu_value:.2f} DBUs"


def truncate_string(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """Truncate a string to a maximum length.

    Args:
        text: String to truncate
        max_length: Maximum length before truncation
        suffix: Suffix to append when truncated

    Returns:
        Truncated string
    """
    if text is None:
        return ""

    if len(text) <= max_length:
        return text

    return text[:max_length - len(suffix)] + suffix
