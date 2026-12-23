"""Typical days a food keeps in the fridge once bought/opened. Rough guide values, not food-safety advice.

The user can always type their own date; this only pre-fills it so adding an item takes one tap.
"""
from .textnorm import mentions

# (keywords, days, label). First match wins, so specific entries come first.
SHELF_DAYS = [
    (["دجاج", "فراخ"], 2, "دجاج نيء"),
    (["لحم", "كباب", "مفروم"], 2, "لحم نيء"),
    (["سمك", "روبيان", "جمبري"], 1, "سمك"),
    (["حليب"], 5, "حليب مفتوح"),
    (["لبن", "زبادي", "روب"], 7, "لبن / زبادي"),
    (["جبن", "جبنه"], 10, "جبن"),
    (["بيض"], 21, "بيض"),
    (["خبز", "صامولي", "توست"], 3, "خبز"),
    (["طماطم", "بندوره"], 5, "طماطم"),
    (["خيار"], 5, "خيار"),
    (["خس", "جرجير"], 3, "ورقيات"),
    (["بطاطس", "بطاط"], 14, "بطاطس"),
    (["بصل"], 21, "بصل"),
    (["جزر"], 14, "جزر"),
    (["كوسه", "كوسا", "باذنجان", "فلفل"], 6, "خضار"),
    (["موز"], 4, "موز"),
    (["تفاح"], 14, "تفاح"),
    (["فراوله", "توت"], 3, "توت"),
    (["رز", "ارز"], 4, "رز مطبوخ"),
    (["شوربه", "مرق"], 3, "شوربة"),
]
DEFAULT_DAYS = 4


def suggest_days(name: str) -> tuple[int, str | None]:
    """Return (days, matched label or None). Unknown foods get a short default."""
    for keywords, days, label in SHELF_DAYS:
        if any(mentions(name, k) for k in keywords):
            return days, label
    return DEFAULT_DAYS, None
