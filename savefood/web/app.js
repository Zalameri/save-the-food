'use strict';
// User text is only ever written with textContent, so a food name can never run as code.
const QUICK = ['دجاج', 'حليب', 'بيض', 'طماطم', 'خيار', 'لبن', 'خبز', 'جبن'];
const $ = (id) => document.getElementById(id);

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}

async function api(method, path, body) {
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (e) {
    throw new Error('ما فيه اتصال بالخادم. شغّلي التطبيق من جديد أو تأكدي من الشبكة.');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || 'صار خطأ');
  return data;
}

// Plain-text message listing food that expires today or within 2 days (no network call; the user chooses where to send it).
function shareText(items) {
  const soon = items.filter((i) => i.level === 'today' || i.level === 'soon');
  if (!soon.length) return '';
  const lines = soon.map((i) => `• ${i.name} (${i.text})`);
  return ['عندي أكل بيخرب قريب، تبين منه؟', ...lines].join('\n');
}

async function shareList() {
  const text = shareText(lastItems);
  if (!text) return;
  if (navigator.share) {
    try { await navigator.share({ text }); } catch (e) { /* user closed the share sheet */ }
  } else {
    window.open('https://wa.me/?text=' + encodeURIComponent(text), '_blank', 'noopener');
  }
}

let lastItems = [];

function say(text) { $('msg').textContent = text || ''; }

function renderItems(state) {
  const ul = $('items');
  ul.replaceChildren();
  for (const it of state.items) {
    const li = el('li', 'item ' + it.level);
    li.dataset.id = it.id;
    const top = el('div', 'top');
    top.append(el('span', 'nm', it.name), el('span', 'badge', it.text));
    const acts = el('div', 'acts');
    for (const [status, label, cls] of [['eaten', 'أكلته ✓', ''], ['shared', 'شاركته', ''], ['wasted', 'رميته', 'bad']]) {
      const b = el('button', cls, label);
      b.type = 'button';
      b.dataset.status = status;
      b.addEventListener('click', () => act(it.id, status));
      acts.append(b);
    }
    const edit = el('button', 'link', 'عدّلي التاريخ');
    edit.type = 'button';
    edit.dataset.edit = '1';
    edit.addEventListener('click', () => editDate(li, it));
    acts.append(edit);
    li.append(top, el('div', 'hint', 'ينتهي ' + it.expiresOn));
    if (it.freezeTip) li.append(el('div', 'hint freeze', '❄️ ' + it.freezeTip));
    li.append(acts);
    ul.append(li);
  }
  $('empty').hidden = state.items.length > 0;
}

function renderRecipes(state) {
  const box = $('recipes');
  box.replaceChildren();
  for (const r of state.recipes) {
    const card = el('article', 'recipe');
    card.append(el('h3', '', r.name), el('p', 'meta', `${r.minutes} دقيقة · تستخدمين: ${r.uses.join('، ')}`));
    if (r.missing.length) card.append(el('p', 'miss', 'ناقص: ' + r.missing.join('، ')));
    const d = el('details');
    d.append(el('summary', '', 'الخطوات'));
    const ol = el('ol');
    for (const s of r.steps) ol.append(el('li', '', s));
    d.append(ol);
    card.append(d);
    const cook = el('button', 'primary cook', 'طبختها ✓ (سجّلي المكوّنات كمأكولة)');
    cook.type = 'button';
    cook.addEventListener('click', () => cookRecipe(r));
    card.append(cook);
    box.append(card);
  }
  $('recipes-sec').hidden = state.recipes.length === 0;
}

function render(state) {
  lastItems = state.items;
  const urgent = state.items.filter((i) => ['expired', 'today', 'soon'].includes(i.level));
  const expired = state.items.filter((i) => i.level === 'expired').length;
  let s = 'ثلاجتك فاضية، أضيفي أول عنصر.';
  if (state.items.length) {
    s = urgent.length - expired > 0
      ? `${urgent.length - expired} عناصر تنتهي خلال يومين، لا تنسين تستهلكينها.`
      : 'ما فيه شي يخرب خلال يومين 👌';
    if (expired) s += ` وفيه ${expired} منتهي، افحصيه وتخلصي منه إذا خرب.`;
  }
  $('summary').textContent = s;
  renderItems(state);
  renderRecipes(state);
  $('share').hidden = !state.items.some((i) => i.level === 'today' || i.level === 'soon');
  const st = state.stats;
  const saved = st.eaten + st.shared;
  $('stats').textContent = saved + st.wasted === 0
    ? 'بتظهر هنا حصيلتك لما تقفلين أول عنصر.'
    : `استفدتي من ${saved} عنصر (${st.eaten} أكلتيه و${st.shared} شاركتيه)، ورميتي ${st.wasted}.`;
  const wk = state.week || { eaten: 0, shared: 0, wasted: 0 };
  const wkSaved = wk.eaten + wk.shared;
  $('week').textContent = wkSaved + wk.wasted === 0 ? ''
    : wk.wasted === 0 ? `آخر 7 أيام: استفدتي من ${wkSaved} عنصر وما رميتي شي 👏`
    : `آخر 7 أيام: استفدتي من ${wkSaved} ورميتي ${wk.wasted}.`;
  $('clear-demo').hidden = !state.items.some((i) => i.demo);
}

async function load() {
  try { render(await api('GET', '/api/state')); }
  catch (e) { $('summary').textContent = e.message; }
}

const WORDS = { eaten: 'أكلته', shared: 'شاركته', wasted: 'رميته' };

function offerUndo(id, name, status) {
  const box = $('undo');
  box.replaceChildren(el('span', '', `سجّلت «${name}» كـ ${WORDS[status]}. `));
  const b = el('button', 'link', 'تراجعي');
  b.type = 'button';
  b.addEventListener('click', async () => {
    box.replaceChildren();
    try { render(await api('POST', `/api/items/${id}/undo`)); } catch (e) { say(e.message); }
  });
  box.append(b);
}

async function act(id, status) {
  say('');
  const name = (document.querySelector(`.item[data-id="${id}"] .nm`) || {}).textContent || 'العنصر';
  try {
    render(await api('POST', `/api/items/${id}/${status}`));
    offerUndo(id, name, status);
  } catch (e) { say(e.message); }
}

async function cookRecipe(r) {
  say('');
  try {
    const st = await api('POST', '/api/recipes/cook', { ids: r.usesIds });
    render(st);
    const box = $('undo');
    box.replaceChildren(el('span', '', `سجّلت مكوّنات «${r.name}» كمأكولة. `));
    const b = el('button', 'link', 'تراجعي');
    b.type = 'button';
    b.addEventListener('click', async () => {
      box.replaceChildren();
      try {
        let last;
        for (const id of st.closedIds) last = await api('POST', `/api/items/${id}/undo`);
        render(last);
      } catch (e) { say(e.message); }
    });
    box.append(b);
  } catch (e) { say(e.message); }
}

function editDate(li, it) {
  if (li.querySelector('.edit-row')) return;
  const row = el('div', 'edit-row');
  const input = el('input');
  input.type = 'date';
  input.value = it.expiresOn;
  input.setAttribute('aria-label', 'تاريخ الانتهاء الجديد');
  const save = el('button', 'primary', 'حفظ');
  save.type = 'button';
  save.addEventListener('click', async () => {
    say('');
    try { render(await api('POST', `/api/items/${it.id}/expiry`, { expiresOn: input.value })); }
    catch (e) { say(e.message); }
  });
  row.append(input, save);
  li.append(row);
  input.focus();
}

async function suggestDate() {
  const name = $('name').value.trim();
  if (!name) { $('hint').textContent = ''; return; }
  try {
    const s = await api('GET', '/api/shelf?name=' + encodeURIComponent(name));
    $('date').value = s.expiresOn;
    $('hint').textContent = s.label
      ? `المعتاد لـ${s.label}: ${s.days} أيام. عدّلي التاريخ إذا يختلف.`
      : `ما أعرف هالأكل، اقترحت ${s.days} أيام. عدّلي التاريخ من العبوة.`;
  } catch (e) { /* offline: keep the date the user typed */ }
}

async function add(name, date) {
  say('');
  try {
    render(await api('POST', '/api/items', date ? { name, expiresOn: date } : { name }));
    $('name').value = '';
    $('hint').textContent = '';
  } catch (e) { say(e.message); }
}

function init() {
  for (const q of QUICK) {
    const b = el('button', '', '+ ' + q);
    b.type = 'button';
    b.addEventListener('click', () => add(q));
    $('chips').append(b);
  }
  $('name').addEventListener('change', suggestDate);
  $('name').addEventListener('blur', suggestDate);
  $('add-form').addEventListener('submit', (e) => {
    e.preventDefault();
    add($('name').value.trim(), $('date').value);
  });
  $('share-btn').addEventListener('click', shareList);
  $('demo').addEventListener('click', async () => { try { render(await api('POST', '/api/demo')); } catch (e) { say(e.message); } });
  $('clear-demo').addEventListener('click', async () => { try { render(await api('POST', '/api/demo/clear')); } catch (e) { say(e.message); } });
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
  load();
}
init();
