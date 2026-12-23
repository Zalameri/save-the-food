"""Pick home recipes that use up what is about to expire. Local rules only: no network, no API key.

Each recipe lists its main ingredients (a group = any of these words). Salt, oil and common spices are assumed
to be in the kitchen and are not listed. The score favours recipes that use items that expire first.
"""
from dataclasses import dataclass
from datetime import date

from .textnorm import mentions
from .urgency import days_left, level

WEIGHT = {"today": 4.0, "soon": 3.0, "week": 1.5, "fine": 1.0}


@dataclass(frozen=True)
class Recipe:
    name: str
    minutes: int
    ingredients: tuple[tuple[str, tuple[str, ...]], ...]  # (label, any-of keywords)
    steps: tuple[str, ...]


def _r(name, minutes, ingredients, steps):
    return Recipe(name, minutes, tuple((lab, tuple(kw)) for lab, kw in ingredients), tuple(steps))


RECIPES = [
    _r("شكشوكة", 15, [("طماطم", ["طماطم", "بندوره"]), ("بيض", ["بيض"]), ("بصل", ["بصل"])],
       ["قطّعي البصل وحمّريه بالزيت.", "أضيفي الطماطم المقطعة واتركيها تتسبك 8 دقائق.",
        "اكسري البيض فوقها وغطّي القدر حتى يستوي."]),
    _r("أومليت خضار", 10, [("بيض", ["بيض"]), ("خضار", ["فلفل", "طماطم", "كوسه", "كوسا", "جبن", "جبنه"])],
       ["اخفقي البيض مع الملح.", "قطّعي الخضار وقلّبيها دقيقتين.", "صبّي البيض عليها واطويه عند الاستواء."]),
    _r("دجاج مشوي بالخضار", 40, [("دجاج", ["دجاج", "فراخ"]), ("خضار", ["بطاطس", "جزر", "بصل", "كوسه", "كوسا", "فلفل"])],
       ["تبّلي الدجاج بالملح والبهارات والزيت.", "رتّبيه في صينية مع الخضار المقطعة.",
        "ادخليه الفرن 200° حوالي 35 دقيقة."]),
    _r("أرز بالدجاج", 35, [("دجاج", ["دجاج", "فراخ"]), ("رز", ["رز", "ارز"]), ("بصل", ["بصل"])],
       ["حمّري البصل ثم الدجاج المقطع.", "أضيفي الأرز المغسول وضعفه ماء.", "اتركيه على نار هادئة حتى ينشف الماء."]),
    _r("شوربة خضار", 30, [("خضار", ["جزر", "بطاطس", "كوسه", "كوسا", "طماطم", "بصل"])],
       ["قطّعي الخضار وحمّري البصل.", "أضيفي ماء وملح وبهارات واتركيها تغلي 20 دقيقة.", "اهرسيها إن حبيتي ناعمة."]),
    _r("بطاطس مقلية بالفرن", 30, [("بطاطس", ["بطاطس", "بطاط"])],
       ["قطّعي البطاطس شرائح وتبّليها بالزيت والملح.", "ادخليها الفرن 220° حتى تحمر مع التقليب مرة."]),
    _r("سلطة خيار ولبن", 5, [("خيار", ["خيار"]), ("لبن", ["لبن", "زبادي", "روب"])],
       ["قطّعي الخيار مكعبات.", "اخلطيه مع اللبن وفص ثوم ونعناع وملح."]),
    _r("ساندويتش جبن مشوي", 8, [("جبن", ["جبن", "جبنه"]), ("خبز", ["خبز", "صامولي", "توست"])],
       ["ضعي الجبن بين شريحتي خبز.", "اشويه على المقلاة دقيقتين لكل وجه."]),
    _r("فرنش توست", 10, [("خبز", ["خبز", "صامولي", "توست"]), ("بيض", ["بيض"]), ("حليب", ["حليب"])],
       ["اخفقي البيض مع الحليب.", "انقعي الخبز فيه ثم اقليه بقليل من الزبدة حتى يحمر."]),
    _r("كيك الموز", 45, [("موز", ["موز"]), ("بيض", ["بيض"])],
       ["اهرسي الموز واخلطيه مع البيض والسكر والطحين وملعقة بيكنج باودر.", "اخبزيه في 175° حوالي 35 دقيقة."]),
    _r("سموذي موز وحليب", 5, [("موز", ["موز"]), ("حليب", ["حليب", "لبن", "زبادي"])],
       ["ضعي الموز والحليب في الخلاط دقيقة واحدة.", "قدّميه بارد."]),
    _r("كباب لحم بالفرن", 35, [("لحم", ["لحم", "كباب", "مفروم"]), ("بصل", ["بصل"])],
       ["اخلطي اللحم المفروم مع البصل المبشور والبهارات.", "شكّليه أصابع وادخليه الفرن 200° حوالي 20 دقيقة."]),
    _r("سمك مقلي مع الليمون", 20, [("سمك", ["سمك", "روبيان", "جمبري"])],
       ["تبّلي السمك بالملح والكمون والليمون.", "اقليه 4 دقائق لكل وجه."]),
    _r("كوسة محشي بالجبن", 30, [("كوسه", ["كوسه", "كوسا", "باذنجان"]), ("جبن", ["جبن", "جبنه"])],
       ["افرغي الكوسة من الوسط واحشيها بالجبن.", "ادخليها الفرن 190° حوالي 20 دقيقة."]),
]


def classify(items, today: date):
    """Split active items into (usable with urgency info, expired)."""
    usable, expired = [], []
    for it in items:
        d = days_left(it["expires_on"], today)
        info = {"id": it["id"], "name": it["name"], "days": d, "level": level(d)}
        (expired if d < 0 else usable).append(info)
    return usable, expired


def suggest(items, today: date, limit: int = 3) -> list[dict]:
    """Best recipes that use at least one item expiring within a week, and at least half of the main ingredients."""
    usable, _ = classify(items, today)
    out = []
    for r in RECIPES:
        used, missing, score, urgent = [], [], 0.0, False
        for label, keywords in r.ingredients:
            hit = next((u for u in usable if any(mentions(u["name"], k) for k in keywords)), None)
            if hit is None:
                missing.append(label)
                continue
            used.append(hit["name"])
            score += WEIGHT[hit["level"]]
            urgent = urgent or hit["level"] in ("today", "soon", "week")
        total = len(r.ingredients)
        if not urgent or len(used) * 2 < total:
            continue
        score += 2.0 if not missing else 0.0  # nothing to buy is a big plus
        out.append({
            "name": r.name, "minutes": r.minutes, "uses": used, "missing": missing,
            "steps": list(r.steps), "score": round(score, 2),
        })
    out.sort(key=lambda x: (-x["score"], x["minutes"], x["name"]))
    return out[:limit]
