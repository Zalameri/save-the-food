import unittest
from datetime import date

from savefood import recipes, shelf, store, urgency
from savefood.textnorm import mentions, normalize

TODAY = date(2026, 12, 23)


def rows(*pairs):
    db = store.connect(":memory:")
    for name, offset in pairs:
        d = date.fromordinal(TODAY.toordinal() + offset)
        store.add_item(db, name, d.isoformat(), TODAY)
    return db, store.active_items(db)


class TextTests(unittest.TestCase):
    def test_normalize_removes_diacritics_and_unifies_letters(self):
        self.assertEqual(normalize("طَماطِم"), "طماطم")
        self.assertEqual(normalize("أرز"), normalize("ارز"))
        self.assertEqual(normalize("جبنة"), normalize("جبنه"))

    def test_mentions_ignores_article_and_matches_whole_words(self):
        self.assertTrue(mentions("الطماطم", "طماطم"))
        self.assertTrue(mentions("طماطم كرزية", "طماطم"))
        self.assertTrue(mentions("بصلة", "بصل"))  # single item ending
        self.assertFalse(mentions("لبنان", "لبن"))  # a different word
        self.assertFalse(mentions("خسارة", "خس"))
        self.assertTrue(mentions("Tomato", "tomato"))


class ShelfTests(unittest.TestCase):
    def test_known_and_unknown_foods(self):
        self.assertEqual(shelf.suggest_days("دجاج مبرد"), (2, "دجاج نيء"))
        self.assertEqual(shelf.suggest_days("الحليب"), (5, "حليب مفتوح"))
        self.assertEqual(shelf.suggest_days("شي غريب"), (shelf.DEFAULT_DAYS, None))

    def test_cooked_words_override_raw_meat_and_fish(self):
        # "دجاج مشوي" / "سمك مقلي" are cooked leftovers (3 days), not raw chicken (2) or raw fish (1).
        for name in ["دجاج مشوي", "لحم مقلي", "سمك مشوي", "شيش طاووق", "برجر لحم", "بيتزا"]:
            self.assertEqual(shelf.suggest_days(name), (3, "أكل مطبوخ"), name)
        # The raw entries still work.
        self.assertEqual(shelf.suggest_days("دجاج نيء"), (2, "دجاج نيء"))
        self.assertEqual(shelf.suggest_days("سمك"), (1, "سمك"))

    def test_eish_is_bread(self):
        self.assertEqual(shelf.suggest_days("عيش"), (3, "خبز"))
        self.assertIsNotNone(shelf.freeze_tip("عيش"))

    def test_cooked_dishes_are_not_treated_as_raw_meat(self):
        # "كبسة دجاج" is a cooked dish; it must not match the raw chicken entry.
        self.assertEqual(shelf.suggest_days("كبسة دجاج"), (3, "أكل مطبوخ"))
        self.assertEqual(shelf.suggest_days("مندي لحم"), (3, "أكل مطبوخ"))

    def test_more_saudi_fridge_foods_have_their_own_entry(self):
        # Found by probing 50 common foods: these used to fall to the 4-day default or to a wrong entry.
        self.assertEqual(shelf.suggest_days("ورق عنب"), (3, "أكل مطبوخ"))  # was "fruit", 7 days
        self.assertEqual(shelf.suggest_days("سلمون"), (1, "سمك"))
        self.assertEqual(shelf.suggest_days("ستيك"), (2, "لحم نيء"))
        self.assertEqual(shelf.suggest_days("كبدة"), (2, "لحم نيء"))
        self.assertEqual(shelf.suggest_days("نقانق"), (7, "لحوم مصنّعة"))
        self.assertEqual(shelf.suggest_days("تونة مفتوحة"), (3, "معلبات مفتوحة"))
        self.assertEqual(shelf.suggest_days("بامية"), (6, "خضار"))
        self.assertEqual(shelf.suggest_days("عنب"), (7, "فاكهة"))  # real grapes are unchanged

    def test_dry_milk_is_not_opened_fresh_milk(self):
        self.assertEqual(shelf.suggest_days("حليب مجفف")[0], 30)
        self.assertEqual(shelf.suggest_days("حليب بودرة")[0], 30)
        self.assertEqual(shelf.suggest_days("حليب"), (5, "حليب مفتوح"))

    def test_juice_is_not_treated_as_whole_fruit(self):
        self.assertEqual(shelf.suggest_days("عصير برتقال"), (5, "عصير مفتوح"))
        self.assertEqual(shelf.suggest_days("برتقال"), (14, "حمضيات"))

    def test_pickles_and_ready_food_do_not_match_the_fresh_ingredient(self):
        self.assertEqual(shelf.suggest_days("خيار مخلل")[0], 30)  # was fresh cucumber, 5 days
        self.assertEqual(shelf.suggest_days("خيار"), (5, "خيار"))
        self.assertEqual(shelf.suggest_days("ساندويتش دجاج")[0], 3)  # was raw chicken, 2 days
        self.assertEqual(shelf.suggest_days("كيك موز")[0], 3)  # was fresh banana, 4 days
        self.assertEqual(shelf.suggest_days("موز"), (4, "موز"))
        self.assertEqual(shelf.suggest_days("سلطة")[0], 2)

    def test_common_foods_that_used_to_get_the_default(self):
        for name, days in [("حلوم", 10), ("تمر", 30), ("ثوم", 21), ("مانجو", 5), ("حبحب", 4), ("مايونيز", 30)]:
            self.assertEqual(shelf.suggest_days(name)[0], days, name)
            self.assertIsNotNone(shelf.suggest_days(name)[1], name)


class FreezeTipTests(unittest.TestCase):
    def test_tip_for_freezable_foods_only(self):
        self.assertIn("جمّد", shelf.freeze_tip("الدجاج"))
        self.assertIn("جمّد", shelf.freeze_tip("موز"))
        self.assertIsNone(shelf.freeze_tip("خيار"))
        self.assertIsNone(shelf.freeze_tip("بيض"))


class UrgencyTests(unittest.TestCase):
    def test_levels_at_the_boundaries(self):
        got = [urgency.level(d) for d in (-1, 0, 1, 2, 3, 7, 8)]
        self.assertEqual(got, ["expired", "today", "soon", "soon", "week", "week", "fine"])

    def test_describe_in_arabic(self):
        self.assertEqual(urgency.describe(0), "ينتهي اليوم")
        self.assertEqual(urgency.describe(1), "ينتهي بكرة")
        self.assertEqual(urgency.describe(-3), "منتهي من 3 أيام")

    def test_bad_date_is_rejected(self):
        with self.assertRaises(ValueError):
            urgency.parse_day("23/12/2026")


class StoreTests(unittest.TestCase):
    def test_active_items_sorted_by_expiry(self):
        _, r = rows(("لبن", 5), ("دجاج", 0), ("بيض", 12))
        self.assertEqual([x["name"] for x in r], ["دجاج", "لبن", "بيض"])

    def test_close_item_once_and_count(self):
        db, r = rows(("لبن", 1))
        self.assertTrue(store.close_item(db, r[0]["id"], "eaten", TODAY))
        self.assertFalse(store.close_item(db, r[0]["id"], "wasted", TODAY))  # already closed
        self.assertEqual(store.counts(db), {"eaten": 1, "shared": 0, "wasted": 0})
        self.assertEqual(store.active_items(db), [])

    def test_unknown_status_rejected(self):
        db, r = rows(("لبن", 1))
        with self.assertRaises(ValueError):
            store.close_item(db, r[0]["id"], "x'; DROP TABLE items;--", TODAY)

    def test_sql_in_name_is_stored_as_text(self):
        db = store.connect(":memory:")
        evil = "x'); DROP TABLE items;--"
        store.add_item(db, evil, "2026-12-30", TODAY)
        self.assertEqual(store.active_items(db)[0]["name"], evil)

    def test_schema_is_idempotent(self):
        db = store.connect(":memory:")
        db.executescript(store.SCHEMA)  # running it twice must not fail

    def test_clear_demo_only_removes_demo_rows(self):
        db = store.connect(":memory:")
        store.add_item(db, "حليب", "2026-12-30", TODAY)
        store.add_item(db, "دجاج", "2026-12-24", TODAY, demo=True)
        self.assertEqual(store.clear_demo(db), 1)
        self.assertEqual([r["name"] for r in store.active_items(db)], ["حليب"])


class RecipeTests(unittest.TestCase):
    def test_urgent_ingredients_drive_the_suggestion(self):
        _, r = rows(("طماطم", 1), ("بيض", 10), ("بصل", 14))
        top = recipes.suggest(r, TODAY)
        self.assertEqual(top[0]["name"], "شكشوكة")
        self.assertEqual(top[0]["missing"], [])

    def test_nothing_urgent_means_no_suggestion(self):
        _, r = rows(("طماطم", 20), ("بيض", 20), ("بصل", 20))
        self.assertEqual(recipes.suggest(r, TODAY), [])

    def test_expired_food_is_never_suggested(self):
        _, r = rows(("دجاج", -1), ("رز", 10), ("بصل", 10))
        names = [x["name"] for x in recipes.suggest(r, TODAY)]
        self.assertNotIn("أرز بالدجاج", names)
        usable, expired = recipes.classify(r, TODAY)
        self.assertEqual([e["name"] for e in expired], ["دجاج"])

    def test_missing_ingredient_is_listed_but_needs_half_the_main_ones(self):
        _, r = rows(("بيض", 1))
        top = recipes.suggest(r, TODAY, limit=10)
        names = {x["name"]: x for x in top}
        self.assertIn("أومليت خضار", names)  # eggs + any veg: 1 of 2 groups is enough
        self.assertNotIn("شكشوكة", names)  # only 1 of 3 groups
        self.assertEqual(names["أومليت خضار"]["missing"], ["خضار"])

    def test_more_urgent_item_ranks_higher(self):
        _, r = rows(("موز", 0), ("حليب", 20), ("خبز", 20), ("بيض", 20))
        top = recipes.suggest(r, TODAY, limit=10)
        self.assertIn(top[0]["name"], ("سموذي موز وحليب", "كيك الموز"))

    def test_new_recipes_cover_milk_and_pasta_leftovers(self):
        _, r = rows(("حليب", 1), ("رز", 10))
        names = [x["name"] for x in recipes.suggest(r, TODAY, limit=10)]
        self.assertIn("رز بالحليب", names)
        _, r = rows(("مكرونة", 2), ("طماطم", 2))
        top = recipes.suggest(r, TODAY, limit=10)
        pasta = next(x for x in top if x["name"] == "معكرونة بصلصة الطماطم")
        self.assertEqual(pasta["missing"], ["جبن"])

    def test_perishables_that_had_no_recipe_now_get_one(self):
        # Leafy greens, mushrooms, cabbage family and fruit used to get no idea at all.
        cases = [
            (("خس", 1), ("خيار", 5), "سلطة خضراء بالليمون"),
            (("سبانخ", 1), ("بيض", 5), "سبانخ بالبيض"),
            (("فراولة", 1), ("حليب", 5), "سموذي فواكه"),
            (("تفاح", 2), ("ليمون", 9), "سلطة فواكه"),
            (("فطر", 1), ("بصل", 4), "فطر مقلي بالثوم"),
            (("بروكلي", 2), ("جبن", 6), "قرنبيط أو بروكلي بالفرن"),
        ]
        for a, b, expected in cases:
            _, r = rows(a, b)
            names = [x["name"] for x in recipes.suggest(r, TODAY, limit=20)]
            self.assertIn(expected, names, (a, b))

    def test_pantry_staples_tuna_foul_hummus_get_recipes(self):
        cases = [
            (("تونة", 2), ("خيار", 4), "سلطة تونة"),
            (("فول", 1), ("طماطم", 3), "فول بالطماطم والليمون"),
            (("حمص", 2), ("ليمون", 6), "حمص بالليمون والثوم"),
        ]
        for a, b, expected in cases:
            _, r = rows(a, b)
            hit = next((x for x in recipes.suggest(r, TODAY, limit=20) if x["name"] == expected), None)
            self.assertIsNotNone(hit, (a, b))
            self.assertLessEqual(len(hit["missing"]), 1)
        # A lemon alone must not trigger the foul or hummus recipes.
        _, r = rows(("ليمون", 1))
        names = [x["name"] for x in recipes.suggest(r, TODAY, limit=20)]
        self.assertNotIn("فول بالطماطم والليمون", names)
        self.assertNotIn("حمص بالليمون والثوم", names)

    def test_expired_greens_are_not_suggested(self):
        _, r = rows(("خس", -1), ("خيار", 5))
        for x in recipes.suggest(r, TODAY, limit=20):
            self.assertNotIn("خس", x["uses"])

    def test_recipe_names_are_unique(self):
        names = [rc.name for rc in recipes.RECIPES]
        self.assertEqual(len(names), len(set(names)))

    def test_every_recipe_has_steps_and_ingredients(self):
        for rc in recipes.RECIPES:
            self.assertTrue(rc.steps and rc.ingredients and rc.minutes > 0, rc.name)


if __name__ == "__main__":
    unittest.main()
