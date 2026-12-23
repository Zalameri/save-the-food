"""How urgent is an item? Pure functions so they are easy to test."""
from datetime import date, datetime

LEVELS = ["expired", "today", "soon", "week", "fine"]
LABELS_AR = {
    "expired": "منتهي",
    "today": "ينتهي اليوم",
    "soon": "قريب",
    "week": "هذا الأسبوع",
    "fine": "بخير",
}


def parse_day(text: str) -> date:
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError("التاريخ لازم يكون بصيغة YYYY-MM-DD") from None


def days_left(expires_on: str, today: date) -> int:
    return (parse_day(expires_on) - today).days


def level(days: int) -> str:
    if days < 0:
        return "expired"
    if days == 0:
        return "today"
    if days <= 2:
        return "soon"
    if days <= 7:
        return "week"
    return "fine"


def describe(days: int) -> str:
    if days < 0:
        n = -days
        return "منتهي من يوم" if n == 1 else f"منتهي من {n} أيام"
    if days == 0:
        return "ينتهي اليوم"
    if days == 1:
        return "ينتهي بكرة"
    if days == 2:
        return "يبقى يومين"
    return f"يبقى {days} أيام"
