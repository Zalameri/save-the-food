"""Tiny JSON API + static files with the standard library. One process, one SQLite file."""
import json
import os
import sys
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import recipes, shelf, store, urgency

WEB = Path(__file__).parent / "web"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".png": "image/png",
         ".webmanifest": "application/manifest+json"}
MAX_BODY = 4096
MAX_NAME = 60
DEMO = [("دجاج", 0), ("طماطم", 1), ("بيض", 12), ("بصل", 15), ("لبن", 2), ("خيار", 3), ("جبن", 6), ("خبز", -1), ("موز", 2)]


def item_json(row, today):
    d = urgency.days_left(row["expires_on"], today)
    level = urgency.level(d)
    item = {"id": row["id"], "name": row["name"], "expiresOn": row["expires_on"], "days": d,
            "level": level, "text": urgency.describe(d), "demo": bool(row["demo"])}
    if level in ("today", "soon"):  # only worth showing when it is about to go off (never for expired food)
        tip = shelf.freeze_tip(row["name"])
        if tip:
            item["freezeTip"] = tip
    return item


class App:
    def __init__(self, db, today_fn=date.today):
        self.db, self.today_fn = db, today_fn

    def state(self):
        today = self.today_fn()
        rows = store.active_items(self.db)
        items = sorted((item_json(r, today) for r in rows), key=lambda i: (i["days"], i["id"]))
        return {"today": today.isoformat(), "items": items, "stats": store.counts(self.db),
                "week": store.counts_since(self.db, today - timedelta(days=6)),
                "recipes": recipes.suggest(rows, today)}

    def _check_range(self, exp, today):
        if exp < today - timedelta(days=365) or exp > today + timedelta(days=3650):
            raise ValueError("التاريخ بعيد جدا")

    def add(self, body):
        name = " ".join(str(body.get("name", "")).split())
        if not name or len(name) > MAX_NAME:
            raise ValueError("اكتبي اسم الأكل (حتى 60 حرف)")
        today = self.today_fn()
        if body.get("expiresOn"):
            exp = urgency.parse_day(str(body["expiresOn"]))
        else:
            exp = today + timedelta(days=shelf.suggest_days(name)[0])
        self._check_range(exp, today)
        store.add_item(self.db, name, exp.isoformat(), today)
        return self.state()

    def close(self, item_id, status):
        if not store.close_item(self.db, item_id, status, self.today_fn()):
            raise LookupError("ما لقيت هالعنصر")
        return self.state()

    def undo(self, item_id):
        if not store.reopen_item(self.db, item_id):
            raise LookupError("ما لقيت هالعنصر")
        return self.state()

    def set_expiry(self, item_id, body):
        exp = urgency.parse_day(str(body.get("expiresOn", "")))
        self._check_range(exp, self.today_fn())
        if not store.set_expiry(self.db, item_id, exp.isoformat()):
            raise LookupError("ما لقيت هالعنصر")
        return self.state()

    def cook(self, body):
        """"I cooked this": close the recipe's ingredients as eaten in one go. Unknown or closed ids are skipped."""
        ids = body.get("ids")
        if (not isinstance(ids, list) or not 1 <= len(ids) <= 20
                or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)):
            raise ValueError("قائمة العناصر غير صالحة")
        today = self.today_fn()
        done = [i for i in dict.fromkeys(ids) if store.close_item(self.db, i, "eaten", today)]
        if not done:
            raise LookupError("ما لقيت عناصر لهالوصفة")
        state = self.state()
        state["closedIds"] = done
        return state

    def demo(self):
        today = self.today_fn()
        for name, offset in DEMO:
            store.add_item(self.db, name, (today + timedelta(days=offset)).isoformat(), today, demo=True)
        return self.state()

    def clear_demo(self):
        store.clear_demo(self.db)
        return self.state()

    def suggest_days(self, name):
        days, label = shelf.suggest_days(name)
        return {"days": days, "label": label, "expiresOn": (self.today_fn() + timedelta(days=days)).isoformat()}


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _send(self, code, payload, ctype="application/json; charset=utf-8", extra=None):
            data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                raise ValueError("الطلب كبير")
            if not n:
                return {}
            try:
                data = json.loads(self.rfile.read(n))
            except json.JSONDecodeError:
                raise ValueError("JSON غير صالح") from None
            if not isinstance(data, dict):
                raise ValueError("JSON غير صالح")
            return data

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/state":
                return self._send(200, app.state())
            if path == "/api/shelf":
                name = parse_qs(urlparse(self.path).query).get("name", [""])[0]
                return self._send(200, app.suggest_days(name))
            if path == "/":
                path = "/index.html"
            target = (WEB / path.lstrip("/")).resolve()
            if WEB.resolve() not in target.parents or not target.is_file():
                return self._send(404, {"error": "غير موجود"})
            extra = {"Cache-Control": "no-cache"} if target.name == "sw.js" else None
            self._send(200, target.read_bytes(), TYPES.get(target.suffix, "application/octet-stream"), extra)

        def do_POST(self):
            path = urlparse(self.path).path
            try:
                body = self._body()
                if path == "/api/items":
                    return self._send(201, app.add(body))
                if path == "/api/recipes/cook":
                    return self._send(200, app.cook(body))
                if path == "/api/demo":
                    return self._send(200, app.demo())
                if path == "/api/demo/clear":
                    return self._send(200, app.clear_demo())
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[:2] == ["api", "items"] and parts[3] in store.CLOSED:
                    return self._send(200, app.close(int(parts[2]), parts[3]))
                if len(parts) == 4 and parts[:2] == ["api", "items"] and parts[3] == "undo":
                    return self._send(200, app.undo(int(parts[2])))
                if len(parts) == 4 and parts[:2] == ["api", "items"] and parts[3] == "expiry":
                    return self._send(200, app.set_expiry(int(parts[2]), body))
                self._send(404, {"error": "غير موجود"})
            except LookupError as e:
                self._send(404, {"error": str(e)})
            except ValueError as e:
                self._send(400, {"error": str(e)})

    return Handler


def serve(db_path: str, host: str, port: int):
    db = store.connect(db_path)
    httpd = ThreadingHTTPServer((host, port), make_handler(App(db)))
    print(f"Save the Food on http://{host}:{port}  (database: {db_path})", flush=True)
    httpd.serve_forever()


def main():
    serve(os.environ.get("SAVEFOOD_DB", "savefood.db"), os.environ.get("HOST", "127.0.0.1"),
          int(os.environ.get("PORT", "8080")))


if __name__ == "__main__":
    sys.exit(main())
