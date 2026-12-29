# Save the Food (لا تهدرين الأكل)

An Arabic-first, installable web app that answers two questions about your fridge: **what is about to go off?** and
**what can I cook with it today?**

![Fridge list on a phone](docs/phone-list.png) ![Recipe ideas](docs/phone-recipes.png)

(Screenshots are taken from the running app with the built-in demo data by `npm run screenshots`.)

## What it does
- Add food in one tap (quick buttons) or by name. The expiry date is pre-filled from a small table of typical fridge
  days (for example raw chicken 2 days, milk 5 days); you can always type the date from the package.
- The list is sorted by urgency and colour-coded: expired, today, within 2 days, this week, fine.
- **Recipe ideas** ("وش أطبخ اليوم؟"): 30 home recipes (including ideas for leafy greens, fruit, mushrooms, cabbage family and pantry staples such as tuna, foul and chickpeas) are scored by how much of what you have they use up, weighting
  items that expire first. Recipes need at least half of their main ingredients and at least one item expiring within a
  week. Expired food is never suggested. Missing ingredients are listed.
- Mark an item as eaten, shared or thrown away; the tally shows how much you used instead of wasting. A mis-tap can be
  undone ("تراجعي"), and the expiry date of an item can be edited after you read the package.
- **"I cooked it" button** on every recipe: one tap marks the ingredients it used as eaten (with undo), so the list and
  the tally stay true without closing each item by hand.
- **Freezing tip**: chicken, meat, bread, bananas, berries, rice and soup that expire today or within 2 days show a
  short "freeze it" hint (a general tip, not a food-safety guarantee).
- **Last 7 days.** The tally card also shows what was eaten, shared or thrown away in the last 7 days (demo items are not counted).
- Gentle pointer to share food that you cannot finish (neighbours, family, a local food-saving charity), with a button that
  builds a short message listing what expires within 2 days and opens the phone's share sheet (or WhatsApp on a computer). Nothing is sent by the app itself.
- Demo mode with seed data; works offline once opened (service worker); installable as a PWA.

The smart part is deliberately local and explainable: Arabic text normalisation (diacritics, alef/ta marbuta variants,
the article "ال", simple endings) plus a transparent scoring rule. There is **no AI model and no API key**; an optional
AI recipe step may come later with this scorer as its fallback.

## Not medical or food-safety advice
Suggested dates are rough guide values. Always check the date on the package and use your own judgement (look and smell).

## Run it
Needs Python 3.10+ only (standard library, no packages).

```bash
python3 -m savefood            # http://127.0.0.1:8080 , data in ./savefood.db
PORT=9000 SAVEFOOD_DB=/tmp/x.db python3 -m savefood
```

### Install on your phone
Open the address on your phone (same network, or host it somewhere with HTTPS; browsers require HTTPS for installing
except on localhost). Android: menu → *Add to Home screen*. iPhone: Share → *Add to Home Screen*.

## Tests
```bash
python3 -m unittest discover -s tests -v     # 48 unit and API tests, no dependencies
npm ci && npx playwright install chromium && npm run e2e   # browser test at 360 px width
```
The browser test runs the real server with a throw-away database and checks: demo data, urgent items first, no sideways
scrolling at 360 px, one-tap add, shelf-life date suggestion, a hostile food name stays plain text (no script runs),
a freezing tip for urgent food, and the app shell opens offline. CI (`.github/workflows/ci.yml`) runs both.

## How it is built
```
savefood/
  textnorm.py   Arabic normalisation + whole-word matching
  shelf.py      typical fridge days per food (pre-fills the date) + freezing tips
  urgency.py    days left -> level and Arabic text
  recipes.py    recipe table + scoring (weights: today 4, soon 3, week 1.5, fine 1; +2 if nothing to buy)
  store.py      SQLite (parameterised queries, idempotent schema)
  server.py     JSON API + static files (http.server)
  web/          index.html, app.js (textContent only), style.css, sw.js, manifest, icons
```
API: `GET /api/state`, `GET /api/shelf?name=`, `POST /api/items`, `POST /api/items/<id>/<eaten|shared|wasted>`,
`POST /api/items/<id>/undo`, `POST /api/recipes/cook` (`{"ids": [..]}`, at most 20 ids), `POST /api/items/<id>/expiry` (`{"expiresOn": "YYYY-MM-DD"}`), `POST /api/demo`, `POST /api/demo/clear`. Input is validated (name length, ISO dates, body size 4 KB); responses carry
a Content-Security-Policy and `nosniff`.

## Limits (honest)
- Single user, no login: the data file belongs to whoever runs the server. Do not expose it to the internet as is.
- Recipe and shelf-life tables are small and hand-written; matching is by simple word rules.
- Dates are the server's local date.
