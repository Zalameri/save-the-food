"""Typical days a food keeps in the fridge once bought/opened. Rough guide values, not food-safety advice.

The user can always type their own date; this only pre-fills it so adding an item takes one tap.
"""
from .textnorm import mentions

# (keywords, days, label). First match wins, so specific entries come first.
SHELF_DAYS = [
    # Cooked dishes first: "كبسة دجاج" is a cooked dish, not raw chicken.
    (["كبسه", "مندي", "برياني", "مجبوس", "مظبي", "مطبق", "هريس", "سمبوسه", "شاورما",
      "مشوي", "مقلي", "مطبوخ", "مسلوق", "مشاوي", "بروست", "شيش", "طاووق", "بيتزا", "برجر",
      "ورق عنب", "محشي"], 3, "أكل مطبوخ"),
    # Dry milk powder is a pantry item, not a fridge item: it must not match "حليب مفتوح".
    (["مجفف", "بودره"], 30, "مسحوق جاف (يُحفظ في مكان جاف)"),
    (["عصير"], 5, "عصير مفتوح"),
    (["دجاج", "فراخ"], 2, "دجاج نيء"),
    (["لحم", "كباب", "مفروم", "ستيك", "كبده", "ضان", "غنم"], 2, "لحم نيء"),
    (["سمك", "روبيان", "جمبري", "سلمون", "هامور"], 1, "سمك"),
    (["تونه"], 3, "معلبات مفتوحة"),
    (["نقانق", "هوت دوج", "مرتديلا", "سلامي"], 7, "لحوم مصنّعة"),
    (["حليب"], 5, "حليب مفتوح"),
    (["لبن", "زبادي", "روب"], 7, "لبن / زبادي"),
    (["جبن", "جبنه"], 10, "جبن"),
    (["بيض"], 21, "بيض"),
    (["خبز", "عيش", "صامولي", "توست"], 3, "خبز"),
    (["طماطم", "بندوره"], 5, "طماطم"),
    (["خيار"], 5, "خيار"),
    (["خس", "جرجير"], 3, "ورقيات"),
    (["بطاطس", "بطاط"], 14, "بطاطس"),
    (["بصل"], 21, "بصل"),
    (["جزر"], 14, "جزر"),
    (["كوسه", "كوسا", "باذنجان", "فلفل", "بامي", "فاصوليا", "ذره"], 6, "خضار"),
    (["موز"], 4, "موز"),
    (["تفاح"], 14, "تفاح"),
    (["فراوله", "توت"], 3, "توت"),
    (["رز", "ارز"], 4, "رز مطبوخ"),
    (["شوربه", "مرق"], 3, "شوربة"),
    (["بقدونس", "نعناع", "كزبره", "سبانخ", "ملوخيه"], 4, "أعشاب وورقيات"),
    (["برتقال", "ليمون", "جريب"], 14, "حمضيات"),
    (["عنب", "رمان"], 7, "فاكهة"),
    (["بطيخ", "شمام"], 4, "بطيخ مقطّع"),
    (["فطر", "مشروم"], 5, "فطر"),
    (["بروكلي", "قرنبيط", "كرنب", "ملفوف"], 6, "خضار ورقية ثقيلة"),
    (["زبده", "قشطه"], 14, "زبدة / قشطة"),
]
DEFAULT_DAYS = 4


def suggest_days(name: str) -> tuple[int, str | None]:
    """Return (days, matched label or None). Unknown foods get a short default."""
    for keywords, days, label in SHELF_DAYS:
        if any(mentions(name, k) for k in keywords):
            return days, label
    return DEFAULT_DAYS, None


# Foods that are commonly frozen at home to avoid waste. A general tip only, never a food-safety guarantee.
FREEZABLE = [
    (["دجاج", "فراخ", "لحم", "كباب", "مفروم"], "جمّديه قبل ما ينتهي، وذوّبيه في الثلاجة مو على الطاولة"),
    (["خبز", "عيش", "صامولي", "توست"], "جمّدي الشرايح وطلّعي اللي تحتاجينه"),
    (["موز"], "قشّريه وجمّديه، يصلح للعصير والكيك"),
    (["فراوله", "توت"], "جمّديه قطع، يصلح للعصير"),
    (["رز", "ارز", "شوربه", "مرق"], "جمّديه في علب صغيرة وهو بارد"),
]


def freeze_tip(name: str) -> str | None:
    """A short Arabic freezing tip for foods that freeze well, else None."""
    for keywords, tip in FREEZABLE:
        if any(mentions(name, k) for k in keywords):
            return tip
    return None
