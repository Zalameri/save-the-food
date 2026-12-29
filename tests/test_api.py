import json
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path

from savefood import server, store

TODAY = date(2026, 12, 23)
WEB = Path(server.__file__).parent / "web"


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = store.connect(":memory:")
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(server.App(db, lambda: TODAY)))
        cls.base = f"http://127.0.0.1:{cls.httpd.server_port}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def js(self, method, path, body=None):
        code, _, raw = self.call(method, path, body)
        return code, json.loads(raw)

    def setUp(self):
        self.call("POST", "/api/demo/clear")
        code, st = self.js("GET", "/api/state")
        for it in st["items"]:
            self.js("POST", f"/api/items/{it['id']}/wasted")

    def test_add_uses_shelf_life_when_no_date_given(self):
        code, st = self.js("POST", "/api/items", {"name": "دجاج"})
        self.assertEqual(code, 201)
        item = st["items"][0]
        self.assertEqual((item["expiresOn"], item["days"], item["level"]), ("2026-12-25", 2, "soon"))

    def test_freeze_tip_only_for_freezable_food_that_is_about_to_go_off(self):
        _, st = self.js("POST", "/api/items", {"name": "دجاج"})  # 2 days left: soon
        self.assertIn("جمّد", st["items"][0]["freezeTip"])
        _, st = self.js("POST", "/api/items", {"name": "دجاج", "expiresOn": "2026-12-30"})  # 7 days: not urgent
        self.assertNotIn("freezeTip", [i for i in st["items"] if i["days"] == 7][0])
        _, st = self.js("POST", "/api/items", {"name": "خبز", "expiresOn": "2026-12-20"})  # already expired
        self.assertNotIn("freezeTip", [i for i in st["items"] if i["days"] < 0][0])
        _, st = self.js("POST", "/api/items", {"name": "خيار", "expiresOn": "2026-12-24"})  # not freezable
        self.assertNotIn("freezeTip", [i for i in st["items"] if i["name"] == "خيار"][0])

    def test_undo_restores_a_closed_item_and_fixes_the_tally(self):
        _, st = self.js("POST", "/api/items", {"name": "خيار"})
        iid = st["items"][0]["id"]
        before = st["stats"]["wasted"]
        _, st = self.js("POST", f"/api/items/{iid}/wasted")
        self.assertEqual((len(st["items"]), st["stats"]["wasted"]), (0, before + 1))
        code, st = self.js("POST", f"/api/items/{iid}/undo")
        self.assertEqual((code, len(st["items"]), st["stats"]["wasted"]), (200, 1, before))
        code, _ = self.js("POST", f"/api/items/{iid}/undo")  # already active: nothing to undo
        self.assertEqual(code, 404)

    def test_cook_closes_the_recipe_ingredients_as_eaten(self):
        for n in ("بيض", "طماطم", "بصل"):
            self.js("POST", "/api/items", {"name": n, "expiresOn": "2026-12-24"})
        _, st = self.js("GET", "/api/state")
        recipe = next(r for r in st["recipes"] if r["name"] == "شكشوكة")
        self.assertEqual(len(recipe["usesIds"]), 3)
        before = st["stats"]["eaten"]
        code, st = self.js("POST", "/api/recipes/cook", {"ids": recipe["usesIds"]})
        self.assertEqual((code, st["stats"]["eaten"]), (200, before + 3))
        self.assertEqual(sorted(st["closedIds"]), sorted(recipe["usesIds"]))
        self.assertFalse([i for i in st["items"] if i["id"] in recipe["usesIds"]])
        code, _ = self.js("POST", "/api/recipes/cook", {"ids": recipe["usesIds"]})  # already closed
        self.assertEqual(code, 404)

    def test_cook_rejects_bad_input(self):
        for body in ({}, {"ids": []}, {"ids": "1"}, {"ids": [True]}, {"ids": ["1"]}, {"ids": list(range(21))}):
            code, _ = self.js("POST", "/api/recipes/cook", body)
            self.assertEqual(code, 400, body)

    def test_set_expiry_changes_the_date_and_validates(self):
        _, st = self.js("POST", "/api/items", {"name": "جبن"})
        iid = st["items"][0]["id"]
        code, st = self.js("POST", f"/api/items/{iid}/expiry", {"expiresOn": "2026-12-30"})
        self.assertEqual((code, st["items"][0]["days"]), (200, 7))
        for bad in ({}, {"expiresOn": "غلط"}, {"expiresOn": "2999-01-01"}):
            code, _ = self.js("POST", f"/api/items/{iid}/expiry", bad)
            self.assertEqual(code, 400, bad)
        self.js("POST", f"/api/items/{iid}/eaten")
        code, _ = self.js("POST", f"/api/items/{iid}/expiry", {"expiresOn": "2026-12-31"})
        self.assertEqual(code, 404)  # a closed item cannot be edited

    def test_add_validates_input(self):
        for bad in ({}, {"name": "  "}, {"name": "x" * 61}, {"name": "حليب", "expiresOn": "غلط"},
                    {"name": "حليب", "expiresOn": "2999-01-01"}):
            code, body = self.js("POST", "/api/items", bad)
            self.assertEqual(code, 400, bad)
            self.assertIn("error", body)

    def test_invalid_json_and_big_body(self):
        req = urllib.request.Request(self.base + "/api/items", data=b"{not json", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(req)
        self.assertEqual(cm.exception.code, 400)
        code, _ = self.js("POST", "/api/items", {"name": "a", "pad": "x" * 5000})
        self.assertEqual(code, 400)

    def test_close_item_updates_stats_and_removes_it(self):
        _, st = self.js("POST", "/api/items", {"name": "لبن"})
        before = st["stats"]["eaten"]
        iid = st["items"][0]["id"]
        code, st = self.js("POST", f"/api/items/{iid}/eaten")
        self.assertEqual(code, 200)
        self.assertEqual(st["stats"]["eaten"], before + 1)
        self.assertEqual(st["items"], [])
        code, _ = self.js("POST", f"/api/items/{iid}/eaten")
        self.assertEqual(code, 404)

    def test_week_summary_counts_only_last_seven_days_and_skips_demo(self):
        from datetime import timedelta
        mem = store.connect(":memory:")
        for name, closed, status, demo in [
            ("a", TODAY, "eaten", False), ("b", TODAY - timedelta(days=6), "wasted", False),
            ("c", TODAY - timedelta(days=7), "wasted", False), ("d", TODAY, "shared", True)]:
            i = store.add_item(mem, name, TODAY.isoformat(), TODAY - timedelta(days=9), demo=demo)
            store.close_item(mem, i, status, closed)
        week = store.counts_since(mem, TODAY - timedelta(days=6))
        self.assertEqual(week, {"eaten": 1, "shared": 0, "wasted": 1})
        _, st = self.js("POST", "/api/items", {"name": "لبن"})
        _, st = self.js("POST", f"/api/items/{st['items'][0]['id']}/eaten")
        self.assertIn("week", st)
        self.assertGreaterEqual(st["week"]["eaten"], 1)

    def test_unknown_action_is_404(self):
        self.assertEqual(self.js("POST", "/api/items/1/explode")[0], 404)

    def test_demo_gives_recipes_and_clears(self):
        code, st = self.js("POST", "/api/demo")
        self.assertEqual(code, 200)
        self.assertTrue(st["recipes"])
        self.assertTrue(any(i["level"] == "expired" for i in st["items"]))
        self.assertEqual([i["days"] for i in st["items"]], sorted(i["days"] for i in st["items"]))
        _, st = self.js("POST", "/api/demo/clear")
        self.assertEqual(st["items"], [])

    def test_shelf_endpoint_handles_arabic_query(self):
        code, body = self.js("GET", "/api/shelf?name=%D8%AD%D9%84%D9%8A%D8%A8")
        self.assertEqual((code, body["days"], body["expiresOn"]), (200, 5, "2026-12-28"))

    def test_static_files_and_no_path_traversal(self):
        code, headers, raw = self.call("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.call("GET", "/../savefood/store.py")[0], 404)
        self.assertEqual(self.call("GET", "/%2e%2e/savefood/store.py")[0], 404)

    def test_manifest_icons_and_service_worker_shell(self):
        code, headers, raw = self.call("GET", "/manifest.webmanifest")
        m = json.loads(raw)
        self.assertEqual((code, m["display"], m["dir"], m["lang"]), (200, "standalone", "rtl", "ar"))
        sizes = {i["sizes"] for i in m["icons"]}
        self.assertTrue({"192x192", "512x512"} <= sizes)
        for i in m["icons"]:
            self.assertEqual(self.call("GET", "/" + i["src"].lstrip("/"))[0], 200, i["src"])
        # every file the service worker pre-caches must really be served
        sw = self.call("GET", "/sw.js")[2].decode()
        shell = json.loads(sw.split("SHELL = ")[1].split(";")[0].replace("'", '"'))
        for path in shell:
            self.assertEqual(self.call("GET", path)[0], 200, path)

    def test_html_has_no_inline_script_and_escapes_via_textcontent(self):
        html = (WEB / "index.html").read_text()
        self.assertNotIn("<script>", html)  # scripts are external, so a strict CSP is possible
        js = (WEB / "app.js").read_text()
        self.assertNotIn("innerHTML", js)  # item names are user input: only textContent is used


if __name__ == "__main__":
    unittest.main()
