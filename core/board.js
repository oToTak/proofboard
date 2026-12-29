"use strict";
/* Дошка-метро: одне полотно, посередині задачі, довкола архів кожного напрямку. Де що стоїть, рахує map.js; тут малювання,
   камера й панель. Дані приходять лише через Board.start(root, дані, що вміє сторінка) і Board.update(дані): README.md.
   Дошка сама нікуди не ходить і нічого не зберігає. Людські тексти вставляються лише як текст (textContent), розмітку з них
   виконати не можна. */
const Board = (() => {
const {DIRS, DIR, layout, dayKey, texted, chains, strong, hit, W, H, AVE, TIP, THICK, REC_H, SIDE_W, HEAD, BAND, RING_R} = BoardMap;

// Усі слова дошки. Сторінка міняє будь-які з них: options.texts
const many = (n, one, few, lot) =>
  n % 10 === 1 && n % 100 !== 11 ? one : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? few : lot;
const TEXTS = {
  locale: "uk-UA", board: "Дошка задач", whole: "Уся дошка", panel: "Повний текст", close: "Закрити", byPerson: "Фільтр за людиною", byDir: "Фільтр за напрямком",
  states: {open: "не почато", now: "у роботі", done: "виконано"}, nowMore: ", на картці хто",
  task: "",  // слово в легенді про картки-задачі (form: "task"); порожнє: рядка нема
  lists: {now: "У роботі", open: "Попереду", done: "Виконано"}, inArchive: "В архіві", you: " (ти)", nobody: "без виконавця",
  waiting: "Чекають на інших", awaited: "На них чекають інші", anyOrder: "Порядок байдужий", noTies: "Сильних зв'язків назовні нема.",
  first: "спершу", then: "потім", before: "Спершу ці", after: "Потім ці, чекають на неї", tied: "Пов'язані, порядок байдужий", loose: "Трохи пов'язані, на дошці крапками",
  ideas: "Ще не задачі", ideasLead: "Пункти напрямку, з яких ще не зробили задач.",
  archive: "Архів", archived: " (в архіві)", look: "Глянь в архіві", owner: "Відповідальний", owners: "Відповідальні", mentions: "Де це ще згадано",
  history: n => `Історія: ${n} ${many(n, "задача", "задачі", "задач")} зі звітами`, live: n => "зараз на дошці: " + n, liveNow: "Зараз на дошці",
  report: "звіт", reports: "Звіти", noReport: "Звіту нема.", source: "Відкрити джерело", unclear: "неясно", photo: "Фото", photoLost: "фото не завантажилось",
  inbox: "Нерозібрані", inboxEmpty: "Усе розібрано. Сюди лягають звіти, для яких не знайшлось картки.",
  whichCard: "До якої картки цей звіт?", willClose: "Обрана картка стане виконаною.", search: "Пошук картки", noCard: "Такої картки нема.", here: "зараз тут",
  failed: "Не вийшло. Спробуй ще раз.",
  course: {done: "знаєш", now: "розібрати", open: "попереду"}, youAreHere: "ти тут", courseWarn: "У файлі курсу помилка",
  topics: "Теми", deeds: "Що зробити",
  today: "Сьогодні", closedDay: n => "закрито " + n, noneToday: "Сьогодні ще нічого не закрито.", refused: "відмова",
  stations: n => `${n} ${many(n, "станція", "станції", "станцій")} · новіше праворуч`, waits: n => "чекає " + n,
  stopSkip: "",  // початок назви, який у підписі станції лише займає місце
  stopDone: "готово", stopNo: "не буду", legend: {you: "відповів ти (з відповіддю)", ses: "записала сесія", no: "не буду"},
};

/* ================= МАЛЮВАННЯ ================= */
const $ = id => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const NONE = {dir: null, person: null};
let PEOPLE = [], PERSON = new Map();
let data = null, current = null, laid = null;     // дані; розкладка; з яких даних вона зроблена
let filter = NONE;                                // фільтр напрямку чи людини
let page = null, trail = [];                      // що в панелі: {card}, {rec}, {slip} чи {ideas}; звідки туди прийшли
let options = {};                                 // що дав той, хто підключив дошку: README.md, «Підключити»
const nodes = new Map(), notes = new Map(), slipNodes = new Map();  // картка, запис, звіт → {box, near, far, face}
const labels = new Map(), ideas = new Map(), boxes = new Map(), grounds = new Map(), zones = new Map();  // zones: рамка блоку → {rect, name, at}
// архів днями (options.days): крапка картки, рядок дня; які дні розгорнуто чи згорнуто рукою
const dotNodes = new Map(), dayNodes = new Map(), dayOpen = new Map();
/* Шари полотна знизу вгору. Те, що змінюється з відстанню, лежить окремими шарами: near подробиці, far великі назви.
   Один шар гасне, другий проступає, тому жоден текст не переноситься по-новому й не переїжджає */
const planes = {};
// полотно, фільтри й панель усередині root
function build(root) {
  const box = (tag, id, ...kids) => { const e = el(tag); if (id) e.id = id; e.append(...kids); return e; };
  const all = box("button", "all", TEXTS.whole), key = box("div", "key"), map = box("main", "map", box("div", "world")), read = box("div", "read"), side = box("div", "side");
  const people = box("div", "people"), cats = box("div", "cats");
  all.type = "button";
  for (const s of ["open", "now", "done"]) {
    const row = el("span"), more = s === "now" && TEXTS.nowMore;
    row.append(el("i", s === "open" ? "" : s), TEXTS.states[s]);
    if (more) row.append(el("u", "", more));
    key.append(row);
  }
  if (TEXTS.task) { const row = el("span"); row.append(el("i", "k-task"), TEXTS.task); key.append(row); }
  if (options.days) key.classList.add("kinds");
  if (options.days) for (const [kind, text] of Object.entries(TEXTS.legend)) {  // чим різняться станції архіву
    const row = el("span");
    row.append(el("i", "k-" + kind), text);
    key.append(row);
  }
  map.setAttribute("aria-label", TEXTS.board); people.setAttribute("aria-label", TEXTS.byPerson); cats.setAttribute("aria-label", TEXTS.byDir);
  read.setAttribute("role", "dialog"); read.setAttribute("aria-label", TEXTS.panel);
  read.hidden = side.hidden = true;
  root.append(map, box("aside", "right", box("div", "panel", people, cats, key), side, box("div", "tools", all)), read);
  if (options.days) { const tip = box("div", "tip"); tip.hidden = true; root.append(tip); }
  for (const name of ["ground", "tracks", "files", "days", "cards", "near", "far", "faces", "heads"]) {
    const e = planes[name] = name === "ground" || name === "tracks" ? document.createElementNS(NS, "svg") : document.createElement("div");
    e.setAttribute("class", "plane " + name + (name === "files" || name === "cards" ? " boxes" : ""));
    $("world").append(e);
  }
  listen();
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}
let layerNow = null;
function shape(tag, cls, attrs) {
  const p = document.createElementNS(NS, tag);
  if (cls) p.setAttribute("class", cls);
  for (const k in attrs) p.setAttribute(k, attrs[k]);
  layerNow.append(p);
  return p;
}
function group(cls, draw) {
  const was = layerNow;
  layerNow = shape("g", cls, {});
  draw();
  layerNow = was;
}
const dOf = points => "M" + points.map(p => p[0] + " " + p[1]).join("L");
// ламана зі зрізаними (45°) або круглими кутами; cut: функція (кут) → розмір
function bend(points, cut, round) {
  let d = "M" + points[0].join(" ");
  for (let i = 1; i < points.length - 1; i++) {
    const [a, p, b] = [points[i - 1], points[i], points[i + 1]];
    const la = Math.hypot(p[0] - a[0], p[1] - a[1]), lb = Math.hypot(b[0] - p[0], b[1] - p[1]);
    const c = Math.min(cut(p), la / 2, lb / 2);
    const s = [p[0] + (a[0] - p[0]) / la * c, p[1] + (a[1] - p[1]) / la * c], e = [p[0] + (b[0] - p[0]) / lb * c, p[1] + (b[1] - p[1]) / lb * c];
    d += "L" + s.join(" ") + (round ? "Q" + p.join(" ") + " " : "L") + e.join(" ");
  }
  return d + "L" + points[points.length - 1].join(" ");
}

const cardOf = id => data.cards.find(c => c.id === id);
const recOf = id => texted(data).find(r => r.id === id);
const numOf = c => c.code.n + "." + c.code.step;
const codeOf = c => typeof c.code === "string" ? c.code : DIR.get(c.dir).mark + "\u00a0" + numOf(c);
// три стани, інших нема: open білий, now жовтий, done зелений. Що вони означають, кажуть тексти
const stateOf = c => c.status;
// колір напрямку і його світлі відтінки (color-mix знають не всі телефони)
const tints = new Map();
function tint(e, color) {
  if (!tints.has(color)) tints.set(color, [8, 13, 20].map(n => "rgb(" + [1, 3, 5].map(i => Math.round(255 - (255 - parseInt(color.slice(i, i + 2), 16)) * n / 100)).join() + ")"));
  e.style.setProperty("--own", color);
  tints.get(color).forEach((c, i) => e.style.setProperty("--own" + [8, 13, 20][i], c));
  return e;
}
const own = (e, dir) => tint(e, DIR.get(dir).color);
const slips = () => data.inbox || [], slipOf = id => slips().find(r => r.id === id);
const goes = (e, to) => { e.dataset.go = to; return e; };       // "card:id" чи "rec:id"
const tagOf = (text, dir) => own(el("span", "tag", text), dir);
const spotOf = id => current.days ? current.days.spots.get(id) : undefined;  // де в днях закрита картка
const codeTag = c => { const t = tagOf(codeOf(c), c.dir); if (!current.pos.has(c.id) && !spotOf(c.id)) t.classList.add("old"); return t; };  // колишній код: сірим контуром
const codeTab = (c, way) => { const t = own(el("span", "code", codeOf(c)), c.dir); if (way) t.dataset.way = way; return t; };  // way: слово поруч із кодом
const nameOf = who => PERSON.has(who) ? PERSON.get(who).name : "?";
const hue = id => typeof id === "number" ? id * 137 % 360 : [...String(id)].reduce((n, c) => (n * 31 + c.codePointAt(0)) % 360, 0);
function faceOf(who, tag = "i") {  // фото (person.photo), без фото ініціали на своєму кольорі
  const p = PERSON.get(who) || {id: 0, name: "?"}, f = el(tag, "face");
  if (p.photo) f.style.backgroundImage = `url("${p.photo}")`;
  else {
    f.textContent = p.name.trim().split(/\s+/).slice(0, 2).map(w => [...w][0] || "").join("").toUpperCase();
    f.classList.add("ini");
    f.style.backgroundColor = `hsl(${hue(p.id)},45%,38%)`;
  }
  f.title = p.name + (p.id === data.me ? TEXTS.you : "");
  return f;
}
const person = who => { const w = el("span", "who"); w.append(faceOf(who), nameOf(who)); return w; };
const day = (iso, time) => iso ? new Date(iso).toLocaleString(TEXTS.locale, {day: "numeric", month: "long", ...(time ? {hour: "2-digit", minute: "2-digit"} : {})}) : "";

/* ---------- ТЕКСТ ЗАПИСУ: Markdown. Підтримано: ## заголовок, 1. і - списки, > вірш, | таблиця |, **жирне**, ![підпис](адреса), [назва](адреса) де лежить.
   Своє: [[запис]] речення — клаптик, прив'язка до іншого запису; ! фраза — великим ---------- */
const bodies = new Map();
function bodyOf(text = "") {
  if (bodies.has(text)) return bodies.get(text);
  const out = [];
  let last = null, m;
  const put = (type, value, joins) => {
    if (joins && last && last.type === type) last.items.push(value); else out.push(last = {type, items: [value]});
  };
  let code = null;  // рядки між ``` беруться дослівно
  for (const line of text.split("\n")) {
    const s = line.trim(), rest = s.replace(/^\S+\s*/, "");
    if (s.startsWith("```")) { if (code) code = null; else out.push({type: "code", items: code = []}); last = null; }
    else if (code) code.push(line);
    else if (!s) last = null;
    else if (/^#+ /.test(s)) put("h", rest);
    else if (/^\d+\. /.test(s)) put("ol", rest, true);
    else if (/^[-*] /.test(s)) put("ul", rest, true);
    else if (s.startsWith(">")) put("verse", s.slice(1).trim(), true);
    else if (s.startsWith("! ")) put("phrase", rest);
    else if (s.startsWith("|")) { if (!/^[|\s:-]+$/.test(s)) put("table", s.replace(/^\||\|$/g, "").split("|").map(x => x.trim()), true); }
    else if (m = s.match(/^!\[(.*?)\]\((.*?)\)$/)) put("photo", m.slice(1));
    else if (m = s.match(/^\[\[(.+?)\]\]\s*(.*)$/)) put("clip", {to: m[1], text: m[2]});
    else if (m = s.match(/^\[(.+?)\]\((.*?)\)\s*(.*)$/)) put("outer", m.slice(1));
    else put("p", s);
  }
  bodies.set(text, out);
  return out;
}
const clipsOf = r => bodyOf(r.text).filter(b => b.type === "clip").map(b => b.items[0]).filter(q => recOf(q.to));
const touchesOf = r => [...new Set(clipsOf(r).map(q => recOf(q.to).dir))].filter(k => k !== r.dir);
// історія запису: закриті картки з дошки, що стали цим записом
const historyOf = r => data.cards.filter(c => c.record === r.id && !current.pos.has(c.id));
const hasPerson = (r, who) => (r.who || []).includes(who) || historyOf(r).some(s => s.who === who);

function rich(tag, cls, text) {  // **жирне** й адреси в тексті
  const e = el(tag, cls);
  text.split("**").forEach((s, i) => {
    const parts = s.split(/(https?:\/\/[^\s<>"]*[^\s<>".,;:!?)])/i).map((q, n) => n % 2 ? anchor(q, q) : q).filter(Boolean);
    if (i % 2) { const b = el("b"); b.append(...parts); e.append(b); } else e.append(...parts);
  });
  return e;
}
// текст, який копіюють: команда чи шлях. Адреси всередині лишаються посиланнями; увесь блок теж, коли сторінка вміє
// його відкрити (options.opener(текст) → href: напр. шлях на комп'ютері власника)
function copied(text) {
  const e = el("div", "copyable"), pre = el("pre"), b = el("button", "", "Копіювати"), href = options.opener && options.opener(text);
  if (href) { const a = el("a", "", text); a.href = href; pre.append(a); }  // без нової вкладки: своя схема лишила б порожню
  else pre.append(...text.split(/(https?:\/\/[^\s<>"]*[^\s<>".,;:!?)])/i).map((q, n) => n % 2 ? anchor(q, q) : q).filter(Boolean));
  b.type = "button";
  b.onclick = () => navigator.clipboard.writeText(text).then(() => { b.textContent = "Скопійовано"; }, () => getSelection().selectAllChildren(pre));
  e.append(pre, b);
  return e;
}
function anchor(href, text) {
  const a = el("a", "", text);
  a.href = href; a.target = "_blank"; a.rel = "noopener";
  return a;
}
// фото: що стоїть у дужках чи в report.photos, іде в options.picture. Картинок з інших сайтів дошка не вантажить, лише веде туди
function photo(text, src, small) {
  if (/^https?:/.test(src || "")) return outer(TEXTS.photo + ": " + text, src);
  const e = el("div", "photo" + (small ? " small" : ""));
  if (text) e.append(el("span", "", text));
  if (!src || !options.picture) return e;
  const img = el("img"), lost = () => img.replaceWith(el("span", "", TEXTS.photoLost));
  img.alt = text || TEXTS.photo;
  img.onclick = () => e.classList.toggle("big");
  e.prepend(img);
  options.picture(src).then(url => { if (url) img.src = url; else lost(); }, lost);
  return e;
}
function outer(name, href, where) {
  const e = /^https?:/.test(href) ? anchor(href) : el("div"), t = el("div", "", name);
  e.className = "outer";
  if (where) t.append(el("small", "", where));
  e.append(t);
  return e;
}
// звіт дослівно: хто, коли, текст, фото, посилання туди, звідки він
function reportBox(r) {
  const e = el("div", "report"), top = el("div", "top");
  if (r.who != null) top.append(person(r.who));
  top.append(el("small", "", day(r.when, true)));
  e.append(top);
  if (r.unclear) e.append(el("span", "unclear", TEXTS.unclear));
  if (r.text) e.append(rich("p", "said", r.text));
  if ((r.photos || []).length) { const row = el("div", "photos"); row.append(...r.photos.map(id => photo("", id, true))); e.append(row); }
  if (/^https?:/.test(r.link || "")) e.append(anchor(r.link, TEXTS.source + (r.kinds ? " · " + r.kinds : "")));
  return e;
}
// посилання на запис: колір і назва його напрямку, назва речі, речення
function recLink(r, text) {
  const e = goes(own(el("button", "clip"), r.dir), "rec:" + r.id), head = el("b");
  head.append(tagOf(DIR.get(r.dir).mark, r.dir), DIR.get(r.dir).name);
  e.append(head, el("strong", "", r.title), el("span", "", text || r.lead || ""));
  return e;
}
function taskLink(c) {
  const live = current.pos.has(c.id), dotted = !live && spotOf(c.id);  // в архіві днями закрита картка відкривається сама
  const b = goes(el(live || dotted || c.record && recOf(c.record) ? "button" : "span", "task"), live || dotted ? "card:" + c.id : "rec:" + c.record);
  if (live) b.dataset.s = stateOf(c);
  b.append(codeTag(c), c.title + (live ? "" : TEXTS.archived));
  return b;
}
function blockOf({type, items}) {
  if (type === "h") return el("h2", "", items[0]);
  if (type === "code") return copied(items.join("\n"));
  if (type === "p") return rich("p", "", items[0]);
  if (type === "ol" || type === "ul") { const e = el(type); e.append(...items.map(t => rich("li", "", t))); return e; }
  if (type === "verse") return el("div", "verse", items.join("\n"));
  if (type === "phrase") return el("div", "phrase", "«" + items[0].replace(/\.$/, "") + "»");
  if (type === "photo") return photo(...items[0]);
  if (type === "outer") return outer(...items[0]);
  if (type === "clip") return recOf(items[0].to) ? recLink(recOf(items[0].to), items[0].text) : "";  // чого в архіві нема, на те не посилаємось
  const e = el("table"), wide = items[0].length;
  items.forEach((cells, i) => { const tr = el("tr"); for (let n = 0; n < wide; n++) tr.append(rich(i ? "td" : "th", "", cells[n] || "")); e.append(tr); });
  return e;
}

/* ---------- ПАНЕЛЬ: повний текст запису чи картка задачі ---------- */
function readRecord(r) {
  const out = [el("div", "where", [DIR.get(r.dir).name, r.part].filter(Boolean).join(" · ")), el("h1", "", r.title)], dl = el("dl");
  if (r.lead) out.push(el("p", "lead", r.lead));
  const pair = (k, ...v) => { const d = el("div"); d.append(el("dt", "", k), ...v); dl.append(d); };
  for (const [k, v] of r.facts || []) pair(k, el("dd", "", v));
  if ((r.who || []).length) pair(r.who.length > 1 ? TEXTS.owners : TEXTS.owner, ...r.who.map(w => { const d = el("dd", "who"); d.append(faceOf(w), nameOf(w)); return d; }));
  if (dl.children.length) out.push(dl);
  out.push(...bodyOf(r.text).map(blockOf));
  // хто згадує цей запис, а він їх ні
  const mine = new Set(clipsOf(r).map(q => q.to)), back = texted(data).filter(q => q.id !== r.id && !mine.has(q.id) && clipsOf(q).some(c => c.to === r.id));
  if (back.length) out.push(el("h2", "", TEXTS.mentions), ...back.map(q => recLink(q, clipsOf(q).find(c => c.to === r.id).text)));
  // задачі живуть лише тут: згорнуто, внизу запису
  const steps = historyOf(r), live = data.cards.filter(c => current.pos.has(c.id) && (c.record === r.id || (c.look || []).includes(r.id)));
  if (steps.length || live.length) {
    const e = el("details");
    e.append(el("summary", "", [steps.length && TEXTS.history(steps.length), live.length && TEXTS.live(live.length)].filter(Boolean).join(" · ")));
    for (const s of steps) {
      const row = el("div", "step"), box = el("div");
      box.append(el("b", "", s.title), " ", el("small", "", [s.who != null && nameOf(s.who), day(s.when)].filter(Boolean).join(", ")));
      box.append(...((s.reports || []).length ? s.reports.map(reportBox) : [el("p", "", TEXTS.noReport)]));
      row.append(s.who != null ? faceOf(s.who) : el("i"), box);
      e.append(row);
    }
    if (live.length) e.append(el("h3", "", TEXTS.liveNow), ...live.map(taskLink));
    out.push(e);
  }
  return out;
}
function readCard(c) {
  const where = el("div", "where"), state = el("div", "state"), s = stateOf(c), out = [where, el("h1", "", c.title), state];
  where.append(codeTag(c), [DIR.get(c.dir).name, c.part].filter(Boolean).join(" · "));
  state.dataset.s = s;
  state.dataset.tone = c.tone || "";
  state.append(el("span", "", c.says || TEXTS.states[s]));
  if (c.who != null) state.append(person(c.who));
  out.push(...deeds(c, state));
  out.push(...bodyOf(c.text).map(blockOf));
  const look = (c.look || []).map(recOf).filter(Boolean).slice(0, 3);
  if (look.length) { const box = el("div", "look"); box.append(el("h2", "", TEXTS.look), ...look.map(r => recLink(r))); out.push(box); }
  const rows = {in: [], out: [], s: [], w: []};
  for (const l of data.links) if (l.a === c.id || l.b === c.id) {
    const other = cardOf(l.a === c.id ? l.b : l.a);
    if (other) rows[l.t !== "d" ? l.t : l.a === c.id ? "in" : "out"].push(other);
  }
  const tied = c.at ? [TEXTS.topics, c.at.map(cardOf).filter(Boolean)] : c.stop !== undefined ? [TEXTS.deeds, data.cards.filter(q => (q.at || []).includes(c.id))] : null;
  if (tied && tied[1].length) out.push(el("h3", "", tied[0]), ...tied[1].map(taskLink));
  if (c.place) out.push(rich("p", "place", "📍 " + c.place));
  if ((c.reports || []).length) out.push(el("h3", "", TEXTS.reports), ...c.reports.map(reportBox));
  for (const [k, title] of [["in", TEXTS.before], ["out", TEXTS.after], ["s", TEXTS.tied], ["w", TEXTS.loose]])
    if (rows[k].length) out.push(el("h3", "", title), ...rows[k].map(taskLink));
  return out;
}
/* Дії картки дає той, хто підключив: options.actions(картка) → [{text, href} чи {text, run, ask}]. href веде, run(відповідь) робить
   і повертає текст помилки або нічого, ask: підказка в полі для відповіді. Без ask стоять поруч зі станом, з ask рядком нижче */
function deeds(c, state) {
  const said = el("p", "failed"), rows = [], buttons = [];
  for (const a of options.actions ? options.actions(c) || [] : []) {
    if (a.href) { const go = anchor(a.href, a.text); go.className = "deed"; state.append(go); continue; }
    const b = el("button", "deed", a.text), field = a.ask ? el("textarea") : null;
    const run = () => locked(buttons, said, () => a.run(field ? field.value.trim() : ""));
    buttons.push(b);
    b.type = "button";
    b.onclick = run;
    if (!field) { state.append(b); continue; }
    field.placeholder = a.ask; field.setAttribute("aria-label", a.ask);
    field.rows = 4;
    field.defaultValue = a.value || "";
    // з клавіатури Enter надсилає, Shift+Enter новий рядок; з телефона Enter це новий рядок, надсилає кнопка
    field.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !touch.matches) { e.preventDefault(); if (!b.disabled) run(); } };
    field.oninput = () => { field.style.height = "auto"; field.style.height = field.scrollHeight + 3 + "px"; };
    const row = el("div", "deeds");
    row.append(field, b);
    rows.push(row);
  }
  return buttons.length ? [...rows, said] : rows;
}
const touch = matchMedia("(pointer:coarse)");
async function locked(buttons, said, run) {  // замок від подвійного натиску
  for (const b of buttons) b.disabled = true;
  try { said.textContent = await run() || ""; } catch (e) { said.textContent = e.message || TEXTS.failed; }
  for (const b of buttons) b.disabled = false;
}
// нерозібраний звіт: його текст і вибір картки, якої він стосується (згори ті, на яких автор зараз)
function readSlip(r) {
  const list = el("div", "pick"), search = el("input"), said = el("p", "failed");
  const rank = c => c.status === "done" ? 3 : c.who !== r.who ? 2 : c.status === "now" ? 0 : 1;
  const note = c => [rank(c) === 0 ? TEXTS.here : rank(c) === 3 ? TEXTS.states.done : "", c.who == null ? TEXTS.nobody : nameOf(c.who), DIR.get(c.dir).name].filter(Boolean).join(" · ");
  const pick = c => {
    const b = el("button"), t = el("span", "", c.title);
    b.append(codeTag(c), t);
    t.append(el("small", "", note(c)));
    b.onclick = () => locked([...list.children], said, () => options.attach(r.id, c.id));
    return b;
  };
  const show = () => {
    const words = search.value.trim().toLowerCase();
    const found = data.cards.filter(c => [codeOf(c), c.title, c.words, DIR.get(c.dir).name].join(" ").toLowerCase().replace(/\u00a0/g, " ").includes(words));
    list.textContent = found.length ? "" : TEXTS.noCard;
    list.append(...found.map((c, i) => [c, i]).sort((a, b) => rank(a[0]) - rank(b[0]) || a[1] - b[1]).map(q => pick(q[0])));
  };
  search.type = "search"; search.placeholder = TEXTS.search; search.setAttribute("aria-label", TEXTS.search);
  search.oninput = show;
  if (!options.attach) return [el("div", "where", TEXTS.inbox), reportBox(r)];
  show();
  return [el("div", "where", TEXTS.inbox), el("h1", "", TEXTS.whichCard), reportBox(r), el("p", "", TEXTS.willClose), search, said, list];
}
function readIdeas(d) {
  const list = el("ul");
  list.append(...(d.ideas || []).map(t => rich("li", "", t)));
  return [el("div", "where", d.name), el("h1", "", TEXTS.ideas), el("p", "lead", TEXTS.ideasLead), list];
}
const KINDS = {  // що буває в панелі: як знайти, назвати, прочитати й чийого воно кольору
  card: {get: id => data.cards.find(c => c.id === id), title: c => codeOf(c) + " " + c.title, read: readCard, color: c => DIR.get(c.dir).color, at: id => current.pos.get(id)},
  rec: {get: id => recOf(id), title: r => r.title, read: readRecord, color: r => DIR.get(r.dir).color,
    at: id => current.recs.get(id) || current.days && current.days.days[0].head},
  slip: {get: id => slipOf(id), title: () => TEXTS.report, read: readSlip, color: () => options.inboxColor, at: id => current.inbox && current.inbox.slips.get(id)},
  ideas: {get: key => DIR.get(key), title: d => d.name, read: readIdeas, color: d => d.color, at: key => current.areas.find(a => a.dir.key === key).list}
};
const kindOf = p => Object.keys(KINDS).find(k => p[k] !== undefined);
// dot: картку відкрили з днів, тож вона «стоїть» там, а не на мапі
const shownIn = p => { const k = kindOf(p); return {...KINDS[k], id: p[k], what: KINDS[k].get(p[k]), ...(p.dot ? {at: id => spotOf(id) || current.pos.get(id)} : {})}; };
const same = (a, b) => a && b && kindOf(a) === kindOf(b) && a[kindOf(a)] === b[kindOf(b)];
const titleOf = p => { const q = shownIn(p); return q.title(q.what); };
const refill = (e, ...kids) => { e.textContent = ""; e.append(...kids); };
function drawPanel(scroll) {
  const box = $("read"), was = box.scrollTop, sheet = el("div"), nav = el("nav");
  box.hidden = !page;
  if (!page) return;
  const now = shownIn(page);
  tint(box, now.color(now.what));
  if (trail.length) { const b = el("button", "", "← " + titleOf(trail[trail.length - 1])); b.id = "back"; b.onclick = goBack; nav.append(b); }
  const x = el("button", "", "×");
  x.id = "close"; x.title = TEXTS.close; x.onclick = close;
  nav.append(x);
  sheet.id = "sheet";
  sheet.append(...now.read(now.what));
  refill(box, nav, sheet);
  box.scrollTop = scroll === undefined ? was : scroll;
}
/* відкрити з дошки (inside: з самої панелі, тоді є «назад»). Дошка лишається на місці; лише якщо картка під панеллю, трохи посувається */
let kept = null, placed = null;
const sameView = a => a && a.x === aim.x && a.y === aim.y && a.k === aim.k;
function open(next, inside) {
  if (next.card && current.days && !current.pos.has(next.card)) next = {...next, dot: true};
  if (same(page, next)) { if (!inside) close(); return; }
  if (!page || !sameView(placed)) kept = {...aim};
  if (inside && page) trail.push({...page, scroll: $("read").scrollTop}); else trail = [];
  page = next;
  render(0); reveal();
}
function goBack() {
  const {scroll, ...prev} = trail.pop();
  page = prev;
  render(scroll); reveal();
}
function close() {
  page = null; trail = [];
  render();
  if (sameView(placed)) move(kept, "fly");
  placed = null;
}
function reveal() {
  const p = shownIn(page).at(shownIn(page).id), f = frame();
  if (p && !phone.matches) {
    const pull = (at, size, from, room) => at + size > from + room - 24 ? from + room - 24 - at - size : at < from + 16 ? from + 16 - at : 0;
    const dx = pull(aim.x + p.x * aim.k, (p.w || W) * aim.k, f.x, f.w), dy = pull(aim.y + p.y * aim.k, (p.h || H) * aim.k, f.y, f.h);
    if (dx || dy) move({x: aim.x + dx, y: aim.y + dy, k: aim.k, whole: aim.whole}, "fly");
  }
  placed = {...aim};
}

/* ---------- ФІЛЬТР: 2 яскраво, 1 приглушено, решта сіра. cards: картка → рівень, link: зв'язок → рівень.
   Відкрита картка головніша за фільтр; закрили її, фільтр повернувся ---------- */
const litCard = () => { const p = [...trail, page].reverse().find(q => q && q.card); return p && !p.dot && current.pos.has(p.card) ? p.card : null; };
function focusOf(byId) {
  const card = litCard();
  if (!card && !filter.dir && filter.person === null) return null;
  const cards = new Map(), up = (id, n) => cards.set(id, Math.max(cards.get(id) || 0, n)), on = id => current.pos.has(id);
  if (card) {  // картка: вона й усі, з ким пов'язана; в архіві те, на що радить глянути
    const touches = l => l.a === card || l.b === card, look = byId.get(card).look || [];
    up(card, 2);
    for (const l of data.links) if (touches(l)) { up(l.a, 2); up(l.b, 2); }
    for (const q of data.cards) for (const id of q.at || []) if (q.id === card || id === card) { up(q.id, 2); up(id, 2); }  // курс: тема та її дії
    return {cards, link: l => touches(l) ? 2 : 0, rec: r => look.includes(r.id) || page.rec === r.id, slip: () => false};
  }
  const chainOf = new Map();
  for (const a of current.areas) for (const g of chains([...a.pos.keys()].map(id => byId.get(id)), data.links)) for (const c of g) chainOf.set(c.id, g);
  // напрямок: його картки й прямо пов'язані яскраво, решта ланцюжків тих пов'язаних приглушено.
  // людина: її картки яскраво, решта їхніх ланцюжків і прямо пов'язані приглушено
  const mine = c => filter.dir ? c.dir === filter.dir : c.who === filter.person, ours = new Set(data.cards.filter(c => on(c.id) && mine(c)).map(c => c.id));
  const partner = filter.dir ? 2 : 1;
  for (const id of ours) up(id, 2);
  for (const l of data.links) if (strong(l) && on(l.a) && on(l.b) && (ours.has(l.a) || ours.has(l.b))) { up(l.a, partner); up(l.b, partner); }
  for (const id of filter.dir ? [...cards.keys()] : ours) for (const c of chainOf.get(id)) up(c.id, 1);
  const inChain = l => l.t === "d" && byId.get(l.a).dir === byId.get(l.b).dir;
  return {cards, link: l => inChain(l) ? Math.min(cards.get(l.a) || 0, cards.get(l.b) || 0) : ours.has(l.a) || ours.has(l.b) ? partner : 0,
    rec: r => filter.dir ? r.dir === filter.dir || touchesOf(r).includes(filter.dir) : hasPerson(r, filter.person), slip: r => r.who === filter.person};
}

/* ---------- МЕТРО: кожна лінія має свій колір, сталу товщину й ніколи не зливається з іншою ---------- */
const metroCut = p => {
  const near = (v, up) => Object.entries(current.city.axis).some(([k, a]) => (k === "west" || k === "east" || k[0] === "v") === up && Math.abs(v - a) < AVE / 2);
  return near(p[0], true) && near(p[1], false) ? 20 : 9;
};
// трикутник вістрям у (x, y), дивиться в бік (ux, uy)
function wedge(x, y, ux, uy, half, long, color) {
  const bx = x - long * ux, by = y - long * uy;
  shape("path", "tip", {d: `M${x} ${y}L${bx - half * uy} ${by - half * ux}L${bx + half * uy} ${by + half * ux}Z`, style: "fill:" + color});
}
// перед вістрям лінія кінчається трохи раніше, щоб не стирчала збоку
function toTip(p) {
  if (p.l.t !== "d") return p.points;
  const [a, b] = p.points;
  return [[a[0], a[1] + Math.min(7, Math.abs(b[1] - a[1]) - 1)], ...p.points.slice(1)];
}
// знаки напряму вздовж ліній: від тієї, що спершу, до тієї, що чекає. Лише там, де всі зв'язки цієї лінії йдуть в один бік
function flows(list, every) {
  const parts = list.flatMap(({l, line, points}) => points.slice(1).map((b, i) => {
    const a = points[i], v = a[0] === b[0], k = v ? 1 : 0;
    return {line, v, at: a[1 - k], lo: Math.min(a[k], b[k]), hi: Math.max(a[k], b[k]), way: l.t === "d" ? Math.sign(a[k] - b[k]) : 0};
  }));
  for (const {points: q} of current.arrows) for (let i = 1; i < q.length; i++) {  // на перетині зі стрілкою ланцюжка знака не ставимо
    const v = q[i][0] === q[i - 1][0], k = v ? 1 : 0;
    parts.push({v, at: q[i][1 - k], lo: Math.min(q[i][k], q[i - 1][k]), hi: Math.max(q[i][k], q[i - 1][k]), way: 0});
  }
  const out = new Map();
  for (const s of parts) if (s.way) {
    const spots = [];
    for (let at = Math.ceil((s.lo + 22) / every) * every; at <= s.hi - 22; at += every) spots.push(at);
    if (!spots.length && s.hi - s.lo >= every / 2.4) spots.push((s.lo + s.hi) / 2);
    for (const at of spots) {
      const key = [s.line, s.v, s.at, at].join();
      if (out.has(key) || parts.some(q => q.v === s.v ? q.line === s.line && Math.abs(q.at - s.at) < .01 && q.lo <= at && at <= q.hi && q.way !== s.way
        : Math.abs(q.at - at) < 14 && q.lo - 5 < s.at && s.at < q.hi + 5)) continue;
      const tip = at + 6.5 * s.way;
      out.set(key, {line: s.line, x: s.v ? s.at : tip, y: s.v ? tip : s.at, ux: s.v ? 0 : s.way, uy: s.v ? s.way : 0});
    }
  }
  return [...out.values()];
}
function drawMetro(focus) {
  for (const r of current.rails) shape("path", "rail", {d: bend(r.points, () => 20), stroke: DIR.get(r.dir).color});  // колії до архівів
  const draw = (list, sign) => {
    for (const line of current.lines) {
      // уся лінія одним контуром: півпрозора, вона не темнішає там, де її маршрути йдуть разом
      const own = [...new Set(list.filter(p => p.line === line).map(p => bend(toTip(p), metroCut)))].join("");
      if (own) shape("path", "line", {d: own, "stroke-width": THICK, style: "stroke:" + DIR.get(line).color});
    }
    if (sign) for (const c of flows(list, focus ? 120 : 480)) wedge(c.x, c.y, c.ux, c.uy, focus ? 10 : 7, focus ? 18 : 13, DIR.get(c.line).color);  // у фільтрі більші й частіші
    for (const h of current.heads) if (list.some(p => h.links.includes(p.l))) wedge(h.x, h.y, 0, -1, 8, TIP, DIR.get(h.line).color);
  };
  if (!focus) { draw(current.paths, true); return; }
  const at = n => current.paths.filter(p => focus.link(p.l) === n);
  group("quiet", () => draw(at(0)));
  group("soft", () => draw(at(1), true));
  draw(at(2), true);
  drawWeak();
}
// слабкі зв'язки видно лише у відкритої картки: крапками, серединою вулиць
function drawWeak() {
  const card = litCard();
  if (card) for (const l of data.links) if (l.t === "w" && (l.a === card || l.b === card) && current.pos.has(l.a) && current.pos.has(l.b)) {
    shape("path", "weak", {d: bend(current.middle(l), metroCut)});
  }
}

/* ---------- ТЕКСТ У КАРТКУ. Розмір беремо найбільший із кількох сталих, з яким назва влазить цілою; задовге слово ділимо на склади ---------- */
const pen = document.createElement("canvas").getContext("2d"), wides = new Map();
function wideOf(text, weight) {  // ширина в частках кегля
  const id = weight + text;
  if (!wides.has(id)) {
    pen.font = `${weight} 100px ${getComputedStyle(document.body).fontFamily}`;
    wides.set(id, pen.measureText(text).width / 100);
  }
  return wides.get(id);
}
const VOWEL = "аеєиіїоуюяыэёaeiouy", SOUND = "бвгґджзйклмнпрстфхцчшщbcdfghjklmnpqrstvwxz";
const SYLLABLE = new RegExp(`[${VOWEL}][${SOUND}ь'’ʼ]*?(?=[${SOUND}][ь'’ʼ]?[${VOWEL}])`, "gi");
const syllables = word => word.replace(SYLLABLE, (s, at) => at + s.length > 2 && word.length - at - s.length > 2 ? s + "\u00ad" : s);
function wrap(text, room, weight) {  // room у частках кегля → {text зі складами, рядків, чи ділили слова}
  let lines = 1, x = 0, split = false;
  const gap = wideOf(" ", weight), dash = wideOf("-", weight);
  const out = text.trim().split(/(\s+|-)/).map((word, i, all) => {  // непарні: пробіл чи дефіс, за ним теж можна перенести
    if (i % 2) return word === "-" ? word : " ";
    if (all[i + 1] === "-") word += "-";
    const w = wideOf(word, weight), space = i && all[i - 1] !== "-" ? gap : 0;
    if (x && x + space + w > room) { lines++; x = 0; }
    if (w <= room) { x += (x ? space : 0) + w; return all[i]; }
    word = all[i];
    split = true;
    const parts = syllables(word);
    for (const s of parts.split("\u00ad")) {
      const p = wideOf(s, weight);
      if (x && x + p + dash > room) { lines++; x = 0; }
      x += p;
      while (x > room) { lines++; x -= room; }
    }
    return parts;
  });
  return {text: out.join(""), lines, split};
}
const fitted = new Map();
function fit(cls, text, wide, high, weight, sizes, tight) {
  const id = [cls, wide, high, text].join("|");
  if (!fitted.has(id)) {
    const tries = sizes.map(size => ({size, max: Math.max(1, Math.floor(high / size / tight)), ...wrap(text, wide / size * .985, weight)}));
    fitted.set(id, tries.find(t => !t.split && t.lines <= t.max) || tries.find(t => t.lines <= t.max) || tries[tries.length - 1]);
  }
  const best = fitted.get(id), e = el("span", cls, best.text);
  e.style.fontSize = best.size + "px";
  e.style.lineHeight = tight;
  e.style.webkitLineClamp = best.max;
  return e;
}

const put = (e, r) => Object.assign(e.style, {left: r.x + "px", top: r.y + "px", ...(r.w ? {width: r.w + "px", height: r.h + "px"} : {})});
// картка в шарах: рамка, подробиці, велика назва; клас і місце в усіх спільні
function piece(map, id, kind) {
  if (!map.has(id)) {
    const e = {};
    for (const k of ["box", "near", "far"]) planes[k !== "box" ? k : kind === "node" ? "cards" : "files"].append(e[k] = el("div", kind));
    map.set(id, e);
  }
  return map.get(id);
}
function place(e, cls, r) { for (const k in e) if (e[k]) { e[k].className = cls + (k === "face" ? " at" : ""); put(e[k], r); } }
function clear(map, keep) { for (const [id, e] of map) if (!keep.has(id)) { map.delete(id); for (const k in e) if (e[k]) e[k].remove(); } }

const adds = () => [options.add || []].flat();  // один знак біля назви напрямку чи кілька
/* Задача (form: "task") стоїть у тій самій клітинці, але вужча й вища: угору на 10 (там і так вільно для аватарки), униз,
   коли під нею не йде жодна лінія. З'єднана стрілкою чи лінією лишається на ширину клітинки, бо лінії приходять у її край */
const talls = new Map();
function measureTasks() {
  talls.clear();
  const tied = new Set(data.links.flatMap(l => [l.a, l.b]));
  const ways = [...current.paths, ...current.arrows, ...current.rails].map(p => p.points);
  for (const c of data.cards) {
    const p = current.pos.get(c.id);
    if (c.form !== "task" || !p || p.w || tied.has(c.id)) continue;
    const r = {x: p.x, y: p.y - 10, w: 118, h: H + 32};
    const free = !ways.some(points => points.some((q, i) => i && BoardMap.enters(points[i - 1], q, 5, r)));
    talls.set(c.id, free ? r : {...r, h: H + 10});
  }
}
function render(scroll) {
  if (laid !== data) { current = layout(data, mode()); laid = data; bounds = null; measureTasks(); }
  trail = trail.filter(p => shownIn(p).what && (!p.card || shownIn(p).at(p.card)));
  if (page && !(shownIn(page).what && shownIn(page).at(shownIn(page).id))) { page = null; trail = []; }
  const byId = new Map(data.cards.map(c => [c.id, c])), focus = focusOf(byId), level = id => focus ? focus.cards.get(id) || 0 : 2, chosen = litCard();
  planes.tracks.textContent = "";
  drawZones();

  for (const a of current.areas) {
    const k = a.dir.key, lit = !focus || filter.dir === k || [...a.pos.keys()].some(level);
    if (!labels.has(k)) {
      const label = own(el("div", "label"), k), list = own(el("div", "ideas"), k), [first, ...rest] = a.dir.name.split(" ");
      layerNow = planes.ground;
      grounds.set(k, own(shape("rect", "", {rx: 18}), k));
      layerNow = planes.tracks;
      // друге слово лежить двічі: поруч і рядком нижче; видно одне з них, тож перше слово не рухається ніколи
      label.append(first);
      if (rest.length) label.append(el("span", "beside", "\u00a0" + rest.join(" ")));
      label.append(el("i", "", a.dir.mark));
      adds().forEach((x, i) => { if (x.has(a.dir)) { const sign = el("b", "add", x.sign || "+"); sign.title = x.title; sign.dataset.add = i; label.append(sign); } });
      if (rest.length) { const under = el("span", "under", rest.join(" ")); under.setAttribute("aria-hidden", "true"); label.append(under); }
      labels.set(k, label); ideas.set(k, list);
      planes.heads.append(label); planes.near.append(list);
    }
    const ground = grounds.get(k), at = {x: a.rect.x, y: a.rect.y, width: a.rect.w, height: a.rect.h};
    for (const q in at) ground.setAttribute(q, at[q]);
    ground.setAttribute("class", "area" + (filter.dir === k ? " deep" : lit ? "" : " off"));
    labels.get(k).classList.toggle("off", !lit);
    const list = ideas.get(k), items = a.dir.ideas || [];
    list.className = "ideas" + (focus && filter.dir !== k ? " off" : "");
    // пункти одним потоком на всю ширину; що не влізло в чотири рядки, обрізає «…», усе повністю в панелі
    const flow = el("div");
    items.forEach((t, i) => { if (i) flow.append("\u00a0· "); flow.append(rich("span", "", t)); });
    refill(list, ...(items.length ? [el("b", "", TEXTS.ideas), flow] : []));
    put(list, a.list);
  }
  drawMetro(focus);

  const lev = l => focus ? focus.link(l) : 2;
  for (const arrow of [...current.arrows].sort((p, q) => lev(p.l) - lev(q.l))) {
    const cls = lev(arrow.l) ? chosen ? " sel" : lev(arrow.l) === 1 ? " soft" : "" : " off";
    const [x, y] = arrow.points[arrow.points.length - 1], [px, py] = arrow.points[arrow.points.length - 2];
    const ux = Math.sign(x - px), uy = Math.sign(y - py);  // куди дивиться вістря
    shape("path", "arrow" + cls, {d: bend(arrow.points.slice(0, -1).concat([[x - 9 * ux, y - 9 * uy]]), () => 6, true)});
    shape("path", "head" + cls, {d: `M${x} ${y}L${x - 13 * ux - 7 * uy} ${y - 13 * uy - 7 * ux}L${x - 13 * ux + 7 * uy} ${y - 13 * uy + 7 * ux}Z`});
  }

  // у відкритої картки: які пов'язані йдуть перед нею, а які після
  const way = new Map();
  if (chosen) for (const l of data.links) if (l.t === "d") { if (l.a === chosen) way.set(l.b, TEXTS.first); if (l.b === chosen) way.set(l.a, TEXTS.then); }
  clear(nodes, current.pos);
  for (const c of data.cards) {
    const p = current.pos.get(c.id);
    if (!p) continue;
    const kind = c.stop !== undefined ? " stop" : c.at ? " deed" : "", tall = talls.get(c.id);
    const e = piece(nodes, c.id, "node"), who = !kind && stateOf(c) === "now" && c.who != null, low = current.low.has(c.id);
    e.box.dataset.s = stateOf(c);
    e.box.dataset.tone = c.tone || "";
    if (kind) courseNode(e, c, p, kind);
    else if (tall) {
      refill(e.near, codeTab(c, way.get(c.id)), fit("title", c.title, tall.w - 18, tall.h - 30, 600, [18, 16.5, 15, 13.5], 1.08));
      refill(e.far, fit("big", c.title, tall.w - 14, tall.h - 8, 600, [23, 20.5, 18, 16], 1.04));
    }
    else {
      refill(e.near, codeTab(c, way.get(c.id)), fit("title", c.title, W - 18 - (who && low ? 22 : 0), H - 28, 600, [19, 17], 1.06));
      refill(e.far, fit("big", c.title, W - 14, who ? H - 20 : H - 8, 600, [26, 23, 20.5], 1.04));  // під аватаркою назва сідає нижче
    }
    if (e.face) e.face.remove();
    e.face = null;
    if (who) { e.face = el("div"); e.face.append(faceOf(c.who)); planes.faces.append(e.face); }
    place(e, "node" + kind + (c.form === "task" ? " job" : "") + [" off", " soft", ""][level(c.id)] + (chosen === c.id ? " picked" : chosen && level(c.id) ? " near" : "")
      + (low ? " low" : "") + (who ? " busy" : ""), tall || {w: W, h: H, ...p});
  }
  drawCourses(focus, level);
  drawDays(focus);
  drawArchives(focus);
  drawInbox(focus);
  bar();
  side(byId);
  scaled = 0;
  draw(view);
  hot = [];
  hover();
  drawPanel(scroll);
}

/* ---------- АРХІВ ДНЯМИ: дні, лінії напрямків і крапки. У сторінці лише крапки розгорнутих днів ---------- */
const mode = () => options.days ? {days: {narrow: phone.matches, today: dayKey(new Date()), open: dayOpen, skip: TEXTS.stopSkip}} : undefined;
const dayName = day => {
  // сьогоднішньому день тижня не потрібен, а на телефоні з ним не влазить
  const words = new Date(day.date + "T12:00").toLocaleDateString(TEXTS.locale, {...(day.today ? {} : {weekday: "short"}), day: "numeric", month: "long"});
  return day.today ? TEXTS.today + ", " + words : words;
};
function drawDays(focus) {
  if (!options.days) return;
  const plane = planes.days, byId = new Map(data.cards.map(c => [c.id, c])), tall = current.days.narrow;
  plane.textContent = "";
  plane.classList.toggle("narrow", tall);
  dotNodes.clear(); dayNodes.clear();
  const add = (cls, r, text) => { const e = el("div", cls, text); if (r) put(e, r); plane.append(e); return e; };
  const off = dir => focus && filter.dir && filter.dir !== dir ? " off" : "";
  for (const day of current.days.days) {
    if (day.open) add("day-box", day.box);
    const head = add("day-head" + (day.open ? " open" : "") + (day.today ? " today" : ""), day.head);
    head.append(el("i", "", day.open ? "▾" : "▸"), el("b", "", dayName(day)),
      el("span", "", day.open && day.count && !tall ? TEXTS.stations(day.count) : TEXTS.closedDay(day.count)));
    dayNodes.set(day.date, head);
    for (const b of day.bands) add("d-band" + (b.odd ? " odd" : ""), b, b.hour + ":00");
    if (day.empty) add("day-empty", day.empty, TEXTS.noneToday);
    for (const l of day.lines) {
      const d = DIR.get(l.dir), end = own(add("d-end" + (l.low ? " small" : "") + off(l.dir), {x: l.end.x, y: l.end.y}), l.dir);
      own(add("d-track" + off(l.dir), l.track), l.dir);
      end.style.maxWidth = l.end.w + "px";
      end.append(el("i", "", d.mark), el("b", "", d.name), el("small", "", String(l.count)));
      if (l.waits) end.append(el("em", "", TEXTS.waits(l.waits)));
      plane.append(end);  // плашка лягає на кінець лінії
    }
  }
  // підпис: назва картки й жирним те, що відповіли (відповідь людини, відмова, а в ряду й записка сесії)
  const told = (d, every) => d.kind === "you" ? d.said : d.kind === "no" ? TEXTS.stopNo : !every ? "" : d.kind === "done" ? TEXTS.stopDone : d.said;
  for (const d of current.days.dots) {
    const c = byId.get(d.id), picked = page && page.card === d.id ? " picked" : "";
    const dim = focus && (filter.dir ? filter.dir !== d.dir : filter.person !== null ? c.who !== filter.person : !focus.cards.get(d.id)) ? " off" : "";
    const cls = " " + d.kind + dim + picked;
    const stop = own(add("d-stop" + cls, {x: d.x, y: d.y}), d.dir);
    const tag = d.text ? d.text : d.tag;
    const text = add((d.text ? "d-pin" : "len" in tag ? "d-lean" : "d-flat" + (tag.before ? " before" : "")) + cls, {x: tag.x, y: tag.y});
    if (d.text) {
      const name = el("span", "", d.title), said = d.kind === "ses" ? "" : told(d, true);
      name.style.webkitLineClamp = tag.title;
      text.style.width = tag.w + "px";
      text.append(el("time", "", d.time), name);
      if (said) { const b = el("b", "", said); b.style.webkitLineClamp = tag.said; text.append(b); }
    } else {
      const said = told(d, !("len" in tag));
      text.append(el("span", "", d.title));
      if (said) text.append(el("b", "", said));
      if ("w" in tag) text.style.width = tag.w + "px";
      if (said) text.classList.add("told");
    }
    dotNodes.set(d.id, {box: stop, text, dot: d, card: c});
  }
}
// чи потрапили в підпис станції: похилий рахуємо в його власних осях, інші за тим, що справді займає текст
function onTag(d, p) {
  const node = dotNodes.get(d.id);
  if (!node) return false;
  const e = node.text, first = e.firstElementChild, last = e.lastElementChild;
  if (d.tag && "len" in d.tag) {
    const dx = p.x - d.tag.x, dy = p.y - d.tag.y, u = .7193 * dx - .6947 * dy, v = .6947 * dx + .7193 * dy;
    return v <= 3 && v >= (e.classList.contains("told") ? -26 : -15) && u >= 16 && u <= 8 + Math.max(first.offsetWidth, last.offsetWidth);
  }
  const r = d.text || {x: e.offsetLeft + first.offsetLeft, y: d.tag.y, w: last.offsetLeft + last.offsetWidth - first.offsetLeft, h: d.tag.h};
  return hit(r, p);
}
// розгорнути чи згорнути день: місто й лінії не перераховуються
function redays() {
  current.redays(mode().days);
  bounds = null;
  render();
}
function toggleDay(date) {
  dayOpen.set(date, !current.days.days.find(q => q.date === date).open);
  redays();
}
// підказка біля мишки: що за крапка
function tell(t) {
  const tip = $("tip");
  if (!tip) return;
  const found = t.do === "dot" && mouse && !phone.matches && dotNodes.get(t.id);
  tip.hidden = !found;
  if (!found) return;
  const {dot, card} = found;
  refill(tip, el("small", "", [dot.time, codeOf(card), DIR.get(card.dir).name, dot.kind === "no" ? TEXTS.refused : ""].filter(Boolean).join(" · ")), el("b", "", card.title));
  if (dot.said) tip.append(el("span", "", dot.said));
  tip.style.left = Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, mouse.x + 14)) + "px";
  tip.style.top = (mouse.y + 18 + tip.offsetHeight > innerHeight ? mouse.y - tip.offsetHeight - 12 : mouse.y + 18) + "px";
}

/* ---------- ЛІНІЯ КУРСУ: станції й дії це звичайні картки (їх відкривають і наводять так само), решта тут ---------- */
function courseNode(e, c, p, kind) {
  if (kind === " deed") {
    refill(e.near, fit("title", c.title, p.w - 22, p.h - 14, 600, [19, 17, 15], 1.14));
    refill(e.far, fit("big", c.title, p.w - 18, p.h - 8, 600, [23, 20, 17], 1.08));
    return;
  }
  const sub = el("div", "stop-sub"), here = DIR.get(c.dir).course.here === c.id;
  if (here) sub.append(el("b", "", TEXTS.youAreHere));
  sub.append(c.sub || "");
  refill(e.near, fit("title", c.title, p.w - 72, 52, 600, [23, 21, 18], 1.1), sub);
  refill(e.far, fit("big", c.title, p.w - 72, p.h - 6, 600, [29, 26, 22], 1.06));
}
let courseBits = [];
function drawCourses(focus, level) {
  for (const e of courseBits) e.remove();
  courseBits = [];
  const today = new Date().toLocaleDateString("sv"), keep = e => (courseBits.push(e), e);  // sv: РРРР-ММ-ДД за годинником того, хто дивиться
  for (const a of current.areas) {
    if (a.strip) drawStrip(a, keep, focus && filter.dir !== a.dir.key ? " off" : "");
    const q = a.course;
    if (!q) continue;
    const k = a.dir.key, color = a.dir.color, dim = id => [" off", " soft", ""][level(id)];
    const faded = focus && filter.dir !== k && ![...a.pos.keys()].some(level) ? " off" : "";
    const stations = data.cards.filter(c => c.dir === k && c.stop !== undefined);
    layerNow = planes.ground;
    for (const g of q.groups) {
      keep(shape("rect", "course-group" + faded, {x: g.x, y: g.y, width: g.w, height: g.h, rx: 16}));
      const name = keep(shape("text", "course-name" + faded, {x: g.x + BoardMap.TEXT_X, y: g.y + 32}));
      name.textContent = g.name;
      name.style.fill = color;
    }
    layerNow = planes.tracks;
    if (q.line.length > 1) keep(shape("path", "course" + faded, {d: bend(q.line, () => 16, true), style: "stroke:" + color}));
    for (const t of q.ties) keep(shape("path", "tie" + dim(t.id), {d: bend(t.points, () => 8, true)}));
    for (const s of q.stops) {
      const c = cardOf(s.id);
      if (a.dir.course.here === s.id) keep(shape("circle", "you", {cx: s.x, cy: s.y, r: RING_R + 9}));
      keep(shape("circle", "stop-dot" + dim(s.id), {cx: s.x, cy: s.y, r: RING_R, "data-s": c.status, style: "stroke:" + color}));
    }
    for (const t of q.plates) {
      const [, m, d] = t.date.split("-");
      keep(shape("rect", "plate" + (t.date < today ? " past" : "") + faded, {x: t.x, y: t.y, width: t.w, height: t.h, rx: 9}));
      const text = keep(shape("text", "plate-text" + faded, {x: t.x + 12, y: t.y + t.h / 2 + 6}));
      let words = `${d}.${m} ${t.title}`;
      if (wideOf(words, 600) * 17 > t.w - 22) { while (words.length && wideOf(words + "…", 600) * 17 > t.w - 22) words = words.slice(0, -1); words += "…"; }
      text.textContent = words;
    }
    const count = s => stations.filter(c => c.status === s).length, sum = keep(el("div", "course-sum" + faded));
    sum.append(["done", "now", "open"].map(s => TEXTS.course[s] + " " + count(s)).join(" · "));
    const warn = a.dir.course.warn || [];
    if (warn.length) {
      const bad = el("b", "", `⚠ ${TEXTS.courseWarn}: ${warn[0]}` + (warn.length > 1 ? ` (+${warn.length - 1})` : ""));
      bad.title = warn.join("\n");
      sum.append(bad);
    }
    put(sum, q.head);
    planes.heads.append(sum);
  }
}

// смуги доби: назва дня й підпис, смуга, під нею години; off темні, known === false сіра (даним не віримо), now риска
function drawStrip(a, keep, faded) {
  const {x, y, w, rows} = a.strip, at = hour => x + w * Math.max(0, Math.min(24, hour)) / 24;
  rows.forEach((row, i) => {
    const top = y + i * BoardMap.STRIP_ROW, bar = top + 34;
    const text = (cls, tx, ty, words) => { keep(shape("text", cls + faded, {x: tx, y: ty})).textContent = words; };
    layerNow = planes.ground;
    keep(shape("rect", "strip-on" + (row.known === false ? " unknown" : "") + faded, {x, y: bar, width: w, height: 34, rx: 9}));
    for (const [from, to] of row.off || []) keep(shape("rect", "strip-off" + faded, {x: at(from), y: bar, width: at(to) - at(from), height: 34}));
    text("strip-label", x, top + 24, row.label);
    text("strip-note", x + wideOf(row.label, 700) * 21 + 14, top + 24, row.note || "");
    for (const hour of [0, 6, 12, 18, 24]) text("strip-hour" + (hour === 0 ? " first" : hour === 24 ? " last" : ""), at(hour), bar + 54, String(hour));
    if (row.now !== undefined) keep(shape("path", "strip-now" + faded, {d: `M${at(row.now)} ${bar - 6}V${bar + 40}`}));
  });
}

// рамки трьох блоків (архів, місто, окремі напрямки) з назвами; лише коли сторінка дала назви (options.zones)
const zonesShown = () => options.zones ? current.zones.filter(z => options.zones[z.key]) : [];
function drawZones() {
  const list = zonesShown(), keep = new Set(list.map(z => z.key));
  for (const [key, e] of zones) if (!keep.has(key)) { e.rect.remove(); e.name.remove(); zones.delete(key); }
  for (const z of list) {
    let e = zones.get(z.key);
    if (!e) {
      layerNow = planes.ground;
      e = {rect: shape("rect", "zone", {rx: 34}), name: el("div", "zone-name", options.zones[z.key])};
      planes.ground.prepend(e.rect);  // під площами напрямків
      planes.heads.append(e.name);
      zones.set(z.key, e);
    }
    for (const [k, v] of [["x", z.x], ["y", z.y], ["width", z.w], ["height", z.h]]) e.rect.setAttribute(k, v);
    e.at = z;
  }
}

// архів: рамка напрямку й картки записів. Здалеку сама назва, зблизька розділ, назва й три пункти; кольорові клаптики: чиїх іще напрямків стосується
function drawArchives(focus) {
  for (const a of current.areas) {
    const k = a.dir.key, side = a.arch && a.arch.beside;
    let e = boxes.get(k);
    if (!a.arch) { if (e) { e.box.remove(); e.head.remove(); boxes.delete(k); } continue; }
    if (!e) {
      const name = el("span", "", TEXTS.archive + ":");
      name.append(side ? el("br") : " ", a.dir.name);
      e = {box: own(el("div"), k), head: own(el("h2"), k), em: (side ? wideOf(a.dir.name, 700) : wideOf(TEXTS.archive + ": " + a.dir.name, 700)) + 1.9, lines: side ? 2 : 1};
      e.head.append(el("i", "", a.dir.mark), name);
      boxes.set(k, e); planes.files.prepend(e.box); planes.heads.append(e.head);  // рамка завжди під картками записів, навіть пізня
    }
    const off = focus && !texted(data).some(r => r.dir === k && focus.rec(r)) ? " off" : "";
    e.box.className = "arch" + off; e.head.className = off;
    e.at = a.arch;
    put(e.box, a.arch);
  }
  clear(notes, current.recs);
  for (const r of texted(data).filter(q => current.recs.has(q.id))) {
    const e = piece(notes, r.id, "rec"), at = current.recs.get(r.id), points = el("div"), marks = el("p"), touch = touchesOf(r), part = el("small", "", r.part || "");
    for (const k of ["box", "near", "far"]) own(e[k], r.dir);
    if ((r.facts || []).length) for (const [n, v] of r.facts.slice(0, 3)) { const s = el("span"); s.append(el("em", "", n + ": "), v); points.append(s); }
    else { points.className = "lead"; points.append(r.lead || ""); }
    for (const d of touch) { const m = own(el("i"), d); m.title = DIR.get(d).name; marks.append(m); }
    refill(e.box, marks);
    const letters = el("p");
    letters.append(...touch.map(d => el("i", "", DIR.get(d).mark)));
    part.style.paddingRight = touch.length * MARK + "px";
    refill(e.near, letters, part, fit("title", r.title, at.w - 33, 46, 700, [20, 18], 1.1), points);
    refill(e.far, fit("big", r.title, at.w - 33, REC_H - 34, 600, [32, 27], 1.06));
    const lit = !focus || focus.rec(r);
    place(e, "rec" + (lit ? "" : " off") + (page && page.rec === r.id ? " picked" : lit && litCard() ? " near" : ""), at);
  }
}
const MARK = 30;  // ширина клаптика

// нерозібрані звіти: ті, для яких не знайшлось картки. Рамка стоїть і порожня; без data.inbox її нема
let tray = null;
function drawInbox(focus) {
  if (!current.inbox) { if (tray) { tray.box.remove(); tray.head.remove(); tray = null; } clear(slipNodes, new Map()); return; }
  const {rect, slips} = current.inbox, n = data.inbox.length;
  if (!tray) { tray = {box: tint(el("div"), options.inboxColor), head: tint(el("h2"), options.inboxColor), lines: 1}; planes.files.append(tray.box); planes.heads.append(tray.head); }
  const off = focus && !data.inbox.some(focus.slip) ? " off" : "", name = TEXTS.inbox + (n ? ": " + n : "");
  tray.box.className = "arch tray" + (n ? "" : " empty") + off;
  tray.head.className = (n ? "" : "empty") + off;
  tray.head.textContent = name;
  tray.em = wideOf(name, 700); tray.at = rect;
  refill(tray.box, ...(n ? [] : [el("p", "", TEXTS.inboxEmpty)]));
  put(tray.box, rect);
  clear(slipNodes, slips);
  for (const r of data.inbox) {
    if (!slips.has(r.id)) continue;
    const e = piece(slipNodes, r.id, "rec slip"), at = slips.get(r.id), said = r.text || r.kinds || TEXTS.report;
    for (const k of ["box", "near", "far"]) tint(e[k], options.inboxColor);
    refill(e.box, faceOf(r.who));
    refill(e.near, el("small", "", nameOf(r.who) + " · " + day(r.when, true)), el("b", "", said), el("div", "", r.text && r.kinds || ""));
    refill(e.far, fit("big", said, at.w - 80, REC_H - 20, 600, [28, 24], 1.08));
    place(e, "rec slip" + (!focus || focus.slip(r) ? "" : " off") + (page && page.slip === r.id ? " picked" : ""), at);
  }
}

/* ---------- фільтри праворуч ---------- */
let barFor = "";
function bar() {
  const people = $("people"), cats = $("cats");
  // люди, у яких є картка на дошці чи запис в архіві; перший той, хто дивиться
  const mine = PEOPLE.filter(p => data.cards.some(c => c.who === p.id) || data.records.some(r => (r.who || []).includes(p.id)))
    .sort((a, b) => (b.id === data.me) - (a.id === data.me));
  const barred = DIRS.filter(d => !d.twin);  // twin: друга площа того самого напрямку, своєї кнопки не має
  const key = JSON.stringify([mine.map(p => [p.id, p.photo, p.name]), barred.map(d => [d.key, d.mark])]);
  if (key !== barFor) {
    barFor = key;
    refill(people, ...mine.map(p => {
      const b = faceOf(p.id, "button");
      b.dataset.person = p.id;
      b.setAttribute("aria-label", p.name);
      b.onclick = () => choose({person: filter.person === p.id ? null : p.id});
      return b;
    }));
    refill(cats, ...barred.map(d => {
      const b = el("button", "", d.mark);
      b.title = d.name; b.dataset.cat = d.key; b.style.background = d.color;
      b.onclick = () => choose({dir: filter.dir === d.key ? null : d.key});
      return b;
    }));
  }
  people.className = filter.person === null ? "" : "some";
  cats.className = filter.dir ? "some" : "";
  mine.forEach((p, i) => people.children[i].classList.toggle("on", p.id === filter.person));
  barred.forEach((d, i) => cats.children[i].classList.toggle("on", d.key === filter.dir));
}
function choose(what) {
  filter = {...NONE, ...what};
  render();
}
// список до фільтра: що має людина; з ким пов'язаний напрямок
function side(byId) {
  const box = $("side");
  box.hidden = !filter.dir && filter.person === null;
  if (box.hidden) return;
  box.textContent = "";
  const block = (title, rows) => { if (rows.length) box.append(el("h4", "", title), ...rows); };
  const row = (to, ...parts) => { const b = goes(el("button"), to); b.append(...parts); return b; };
  if (filter.person !== null) {
    const live = data.cards.filter(c => c.who === filter.person && current.pos.has(c.id)), p = PERSON.get(filter.person), of = s => live.filter(c => stateOf(c) === s).map(c => row("card:" + c.id, codeTag(c), " " + c.title));
    box.append(el("h3", "", p.name));
    for (const s of ["now", "open", "done"]) block(TEXTS.lists[s], of(s));
    block(TEXTS.inArchive, texted(data).filter(r => hasPerson(r, filter.person)).map(r => row("rec:" + r.id, tagOf(DIR.get(r.dir).mark, r.dir), " " + r.title)));
    return;
  }
  const rows = {in: [], out: [], "": []}, SIGN = {in: "←", out: "→", "": "·"};
  for (const {l} of current.paths) {
    const a = byId.get(l.a), b = byId.get(l.b);
    if ((a.dir === filter.dir) === (b.dir === filter.dir)) continue;
    const mine = a.dir === filter.dir, [c, other] = mine ? [a, b] : [b, a], way = l.t === "d" ? mine ? "in" : "out" : "";
    rows[way].push(row("card:" + c.id, codeTag(c), ` ${SIGN[way]} `, codeTag(other), el("small", "", c.title + " · " + other.title)));
  }
  box.append(el("h3", "", DIR.get(filter.dir).name));
  if (!rows.in.length && !rows.out.length && !rows[""].length) box.append(TEXTS.noTies);
  block(TEXTS.waiting, rows.in); block(TEXTS.awaited, rows.out); block(TEXTS.anyOrder, rows[""]);
}

/* ---------- КАМЕРА ---------- */
const READ = .65, CLOSE = .8;                      // від якого масштабу картку читають; до якого щонайменше наближає клік
/* Що видно на якій відстані. Два пороги на кожен рівень: показати й сховати, щоб на межі нічого не блимало.
   near: подробиці карток; named: назви карток; tiny: лише мапа напрямків (телефон) */
const LEVELS = {near: [READ, .58], named: [.255, .235], tiny: [.21, .19]};
const shows = {near: true, named: true, tiny: true};
const view = {x: 0, y: 0, k: 1, whole: true};      // що на екрані зараз; whole: вся дошка
let aim = view;                                    // куди камера їде; стоїть, то те саме
const phone = matchMedia("(max-width:860px)");
const near = () => shows.near;
// вільне місце на екрані: без фільтрів і без панелі
function frame() {
  if (phone.matches) return {x: 8, y: 8, w: innerWidth - 16, h: innerHeight - $("panel").offsetHeight - $("tools").offsetHeight - 30};
  return {x: 8, y: 6, w: innerWidth - 16 - (page ? $("read").offsetWidth : 243), h: innerHeight - 12};
}
function around(rects) {
  const x = Math.min(...rects.map(r => r.x)), y = Math.min(...rects.map(r => r.y));
  return {x, y, w: Math.max(...rects.map(r => r.x + r.w)) - x, h: Math.max(...rects.map(r => r.y + r.h)) - y};
}
const parts = a => a.arch ? [a.rect, a.arch] : [a.rect];
// усе, до чого наближає клік: напрямок з архівом і нерозібрані
const regions = () => [...current.areas.map(a => ({key: a.dir.key, rects: parts(a), things: () => [...a.pos.values(), ...texted(data).map(r => r.dir === a.dir.key && current.recs.get(r.id)).filter(Boolean)]})),
  ...(current.days ? [{key: "-days", rects: [current.days.rect], things: () => [...current.days.dots.map(d => d.hit), ...current.days.days.map(d => d.head)]}] : []),
  ...(current.inbox ? [{key: "-inbox", rects: [current.inbox.rect], things: () => [...current.inbox.slips.values()]}] : [])];
let bounds = null;
// уся дошка разом із лініями: у малому місті вулиця може йти далі за площі
const everything = () => bounds || (bounds = data.dirs.length ? around([...regions().flatMap(a => a.rects), ...zonesShown(),
  ...[...current.paths, ...current.rails].flatMap(p => p.points.map(([x, y]) => ({x, y, w: 0, h: 0})))]) : {x: 0, y: 0, w: W, h: H});
function wholeView() {
  const f = frame(), b = everything(), k = Math.min(f.w / b.w, f.h / b.h, 1.2);
  return {k, x: f.x + f.w / 2 - k * (b.x + b.w / 2), y: f.y + f.h / 2 - k * (b.y + b.h / 2), whole: true};
}
// напрямок з його архівом. Не влазить (телефон): та його частина, куди натиснули
function dirView(key, at) {
  const a = regions().find(q => q.key === key), f = frame(), b = around(a.rects);
  // смугу доби читають цілою: вона вміщається по ширині й на телефоні, без нижньої межі CLOSE
  // дні читають по ширині: вниз вони довгі, їх гортають
  const fit = Math.min(f.w / b.w, key === "-days" ? Infinity : f.h / b.h, 1.25), k = current.areas.some(q => q.dir.key === key && q.strip) ? fit : Math.max(CLOSE, fit);
  const mid = p => [p.x + (p.w || W) / 2, p.y + (p.h || H) / 2], far = p => Math.hypot(mid(p)[0] - at.x, mid(p)[1] - at.y);
  const things = a.things().sort((p, q) => far(p) - far(q));
  const [cx, cy] = things.length ? mid(things[0]) : [at.x, at.y];
  const mind = (from, size, room, c) => size <= room ? from + size / 2 : Math.max(from + room / 2, Math.min(from + size - room / 2, c));
  const across = key !== "-days" ? cx : near() ? at.x : Infinity;
  return {k, x: f.x + f.w / 2 - k * mind(b.x, b.w, f.w / k, across), y: f.y + f.h / 2 - k * mind(b.y, b.h, f.h / k, cy), whole: false};
}
/* ---------- РУХ. Камеру веде лише draw(); усе інше ставить їй ціль aim. Між двома видами масштаб міняється рівномірно на око,
   а точка, довкола якої наближаємо, стоїть на місці. how: нічого — одразу; "fly" — переліт; число — наздоганяти ціль із такою сталою часу, мс ---------- */
const calm = matchMedia("(prefers-reduced-motion:reduce)");
// телефон і вікно Telegram: без переходів, перельотів і докочування; під час щипка міняється лише transform полотна
const lite = matchMedia("(pointer:coarse),(max-width:860px)");
const lighten = () => document.documentElement.classList.toggle("lite", lite.matches);
if (lite.addEventListener) lite.addEventListener("change", lighten);
lighten();
let motion = 0, flying = false, lag = 0;
function between(a, b, t) {
  const k = a.k * Math.pow(b.k / a.k, t), part = Math.abs(b.k / a.k - 1) < 1e-4 ? t : (k - a.k) / (b.k - a.k);
  return {k, x: a.x + (b.x - a.x) * part, y: a.y + (b.y - a.y) * part};
}
function halt() { cancelAnimationFrame(motion); motion = 0; flying = false; lag = 0; aim = {...view}; }
function arrive() { motion = 0; flying = false; lag = 0; draw(aim); hover(); }
// дошку не можна загубити за краєм екрана
function held(to) {
  const b = everything(), hold = (at, from, size, room) => Math.max(80 - (from + size) * to.k, Math.min(room - 80 - from * to.k, at));
  return {whole: false, ...to, x: hold(to.x, b.x, b.w, innerWidth), y: hold(to.y, b.y, b.h, innerHeight)};
}
function move(to, how) {
  const next = held(to);
  if (!how || calm.matches || lite.matches) { halt(); aim = next; draw(next); hover(); return; }
  if (how === "fly") {
    halt();
    const from = {...view}, far = Math.abs(Math.log(next.k / from.k)) * 260 + Math.hypot(next.x - from.x, next.y - from.y) / 8;
    if (sameView(next)) { aim = next; arrive(); return; }
    const long = Math.max(260, Math.min(620, 220 + far));
    let since = 0;
    aim = next; flying = true;
    light([]);
    const step = now => {
      since = since || now;
      const t = Math.min(1, (now - since) / long);
      if (t === 1) { arrive(); return; }
      draw(between(from, next, t < .5 ? 4 * t * t * t : 1 - Math.pow(2 - 2 * t, 3) / 2));
      motion = requestAnimationFrame(step);
    };
    motion = requestAnimationFrame(step);
    return;
  }
  aim = next;
  const chasing = lag;
  lag = how;
  if (chasing) return;
  let last = 0;
  const step = now => {
    const part = 1 - Math.exp(-Math.min(50, last ? now - last : 16) / lag);
    last = now;
    if (Math.abs(aim.k / view.k - 1) < .001 && Math.hypot(aim.x - view.x, aim.y - view.y) < .4) { arrive(); return; }
    draw(between(view, aim, part));
    motion = requestAnimationFrame(step);
  };
  motion = requestAnimationFrame(step);
}
let scaled = 0;  // для якого масштабу розставлено назви
function draw(to) {
  const {x, y, k, whole = false} = to, world = $("world");
  if ($("tip")) $("tip").hidden = true;
  Object.assign(view, {x, y, k, whole});
  world.style.transform = `translate(${x}px,${y}px) scale(${k})`;
  if (scaled === k || lite.matches && fingers.size > 1) return;  // щипок: назви й шари перерахуємо, коли палець відпустять
  scaled = k;
  for (const name in LEVELS) {
    const on = k >= LEVELS[name][shows[name] ? 1 : 0];
    if (on !== shows[name]) { shows[name] = on; world.classList.toggle("no-" + name, !on); }
  }
  names(k);
}
const slide = (from, to, v) => { const t = Math.max(0, Math.min(1, (v - from) / (to - from))); return t * t * (3 - 2 * t); };
/* Назва напрямку: одне місце, лівий верхній кут. Росте разом із дошкою, а здалеку тримає розмір на екрані (20 точок, на телефоні близько 11).
   Усе це неперервні функції масштабу, тому назва ніколи не стрибає */
function names(k) {
  const size = Math.max(32, Math.max(10.5, Math.min(20, 10.5 + (k - .1) * 50)) / k), stack = slide(.24, .13, k);
  for (const a of current.areas) {
    const e = labels.get(a.dir.key), words = a.dir.name.split(" "), room = a.label.w;
    const one = room / wideOf(a.dir.name, 700), two = room / Math.max(wideOf(words[0], 700), wideOf(words.slice(1).join(" "), 700));
    const s = Math.min(size, one + (Math.max(one, two) - one) * stack);
    e.classList.toggle("stacked", words.length > 1 && s > one * 1.001);
    e.style.transform = `translate(${a.label.x}px,${a.label.y + Math.max(0, (a.label.h - 1.15 * s) / 2 + 2)}px) scale(${s / 32})`;
  }
  const beside = Math.min(...[...boxes.values()].filter(e => e.lines === 2).map(e => (SIDE_W - 30) / e.em));  // бічні архіви: один кегль на всіх
  for (const e of [...boxes.values(), ...(tray ? [tray] : [])]) {
    const high = e.lines === 2 ? HEAD.side : HEAD.across, s = Math.min(Math.max(30, 13 / k), (high - 8) / 1.15 / e.lines, e.lines === 2 ? beside : (e.at.w - 30) / e.em);
    e.head.style.transform = `translate(${e.at.x + 15}px,${e.at.y + (high - 1.15 * s * e.lines) / 2 + 1}px) scale(${s / 30})`;
  }
  for (const {name, at} of zones.values()) {  // назва рамки: здалеку росте, але не ширше за рамку й не вище смуги
    const s = Math.min(Math.max(56, 20 / k), BAND * .75, (at.w - 48) / wideOf(name.textContent, 700));
    name.style.transform = `translate(${at.x + 24}px,${at.y + (BAND - 1.15 * s) / 2}px) scale(${s / 32})`;
  }
  planes.faces.style.setProperty("--face", 1 + .22 * slide(.66, .4, k));
}
// наблизити чи віддалити так, щоб точка дошки під (x, y) перейшла в (x2, y2)
function zoomAt(x, y, times, x2 = x, y2 = y, how) {
  const k = Math.min(2.5, Math.max(Math.min(wholeView().k, .3) * .8, aim.k * times));
  move({k, x: x2 - (x - aim.x) * k / aim.k, y: y2 - (y - aim.y) * k / aim.k}, how);
}

/* ---------- ОДНЕ ПРАВИЛО КЛІКУ. targetAt каже, що зробить клік у цій точці; тим самим користується підсвітка.
   Картку не прочитати (k < READ): клік на напрямку чи його архіві наближає. Читається: клік на картці відкриває її.
   Порожнє місце і Esc: крок назад (закрити панель; здалеку зняти фільтр; уся дошка) ---------- */
// блок у рамці: від її верху до найнижчого, що в ньому є, тож порожній низ рамки не дрібнить картки
function zoneView(z) {
  const f = frame(), inside = regions().flatMap(a => a.rects).filter(r => hit(z, {x: r.x + r.w / 2, y: r.y + r.h / 2, w: 0, h: 0}));
  // дні довгі: їх блок показуємо по ширині від сьогоднішнього, а не цілком
  const b = around([{x: z.x, y: z.y, w: z.w, h: 0}, ...inside]), tall = current.days && z.key === "files" ? f.h * b.w / f.w : Infinity;
  const h = Math.min(b.h + 24, z.h, tall), k = Math.min(f.w / b.w, f.h / h, 1.25);
  return {k, x: f.x + f.w / 2 - k * (b.x + b.w / 2), y: f.y + f.h / 2 - k * (b.y + h / 2), whole: false};
}
const there = v => Math.abs(v.k - view.k) < v.k * .03 && Math.abs(v.x - view.x) < 8 && Math.abs(v.y - view.y) < 8;  // уже тут стоїмо
function targetAt(cx, cy) {
  const p = {x: (cx - view.x) / view.k, y: (cy - view.y) / view.k, w: 0, h: 0};
  const zone = zonesShown().find(z => hit(z, p)), seen = zone && zoneView(zone);
  const area = () => regions().find(q => q.rects.some(r => hit(r, p)));
  const toArea = a => ({do: "dir", id: a.key, at: p, rects: a.rects}), toZone = () => ({do: "zone", id: zone.key, to: seen, rects: []});
  if (near()) {
    for (const [id, q] of current.pos) { const r = talls.get(id) || {x: q.x, y: q.y, w: q.w || W, h: q.h || H}; if (hit(r, p)) return {do: "card", id, rects: [r]}; }
    for (const [id, r] of current.recs) if (hit(r, p)) return {do: "rec", id, rects: [r]};
    if (current.days) {
      for (const d of current.days.dots) if (hit(d.hit, p)) return {do: "dot", id: d.id, rects: [d.hit]};
      for (const d of current.days.dots) if (d.tag && onTag(d, p)) return {do: "dot", id: d.id, rects: [d.hit]};
      for (const d of current.days.days) if (hit(d.head, p)) return {do: "day", id: d.date, rects: [d.head]};
    }
    for (const [id, r] of current.inbox ? current.inbox.slips : []) if (hit(r, p)) return {do: "slip", id, rects: [r]};
    for (const a of current.areas) if ((a.dir.ideas || []).length && hit(a.list, p)) return {do: "ideas", id: a.dir.key, rects: [a.list]};
    for (const [id, e] of labels) {  // назва з «+»: додати в цей напрямок
      const signs = [...e.querySelectorAll(".add")], r = signs.length && e.getBoundingClientRect();
      if (!r || cx < r.left || cx > r.right || cy < r.top || cy > r.bottom) continue;
      const far = sign => { const s = sign.getBoundingClientRect(); return Math.abs(cx - (s.left + s.right) / 2); };
      return {do: "add", id, n: +signs.reduce((a, b) => far(b) < far(a) ? b : a).dataset.add, rects: []};  // найближчий знак
    }
    if (!page) {  // порожнє місце площі чи блоку: стати по центру; уже там: крок назад
      const a = area(), to = a && dirView(a.key, p);
      if (a && !there(to)) return toArea(a);
      if (!a && zone && !there(seen)) return toZone();
    }
  } else {
    if (zone && view.k < seen.k * .85) return toZone();  // блок ще дрібний: спершу він цілком, тоді його площі
    const a = area();
    if (a) return toArea(a);
    if (zone && !there(seen) && !filter.dir && filter.person === null) return toZone();
  }
  return {do: "back", rects: []};
}
function act(t) {
  if (flying) return;
  if (KINDS[t.do]) { opened = performance.now(); open({[t.do]: t.id}); }
  else if (t.do === "dot") { opened = performance.now(); open({card: t.id, dot: true}); }
  else if (t.do === "day") toggleDay(t.id);
  else if (t.do === "dir") move(dirView(t.id, t.at), "fly");
  else if (t.do === "zone") move(t.to, "fly");
  else if (t.do === "add") { opened = performance.now(); adds()[t.n].run(DIR.get(t.id)); }
  else if (page) close();
  else if (!near() && (filter.dir || filter.person !== null)) choose({});
  else move(wholeView(), "fly");
}
// підсвічується саме те, на що подіє клік: власний контур картки, рамка напрямку з архівом
function shapesOf(t) {
  if (t.do === "zone") return zones.has(t.id) ? [zones.get(t.id).rect] : [];
  if (t.do === "dir") return t.id === "-inbox" ? [tray.box] : t.id === "-days" ? [] : [grounds.get(t.id), ...(boxes.has(t.id) ? [boxes.get(t.id).box] : [])];
  if (t.do === "dot") return [dotNodes.get(t.id).box, dotNodes.get(t.id).text];
  if (t.do === "day") return [dayNodes.get(t.id)];
  if (t.do === "ideas") return [ideas.get(t.id)];
  const map = {card: nodes, rec: notes, slip: slipNodes}[t.do];
  return map ? [map.get(t.id).box] : [];
}
let mouse = null, hot = [];
function light(list) {
  if (list.length === hot.length && list.every((e, i) => e === hot[i])) return;
  for (const e of hot) e.classList.remove("hot");
  for (const e of list) e.classList.add("hot");
  hot = list;
}
function hover() {
  if (motion) return;  // поки дошка їде, нічого не перемикаємо
  const t = mouse && !fingers.size ? targetAt(mouse.x, mouse.y) : {do: ""};
  $("map").dataset.do = t.do;
  light(shapesOf(t));
  tell(t);
}

const fingers = new Map(), COAST = 190, WHEEL = 65;  // мс: докочування і наздоганяння коліщатка
let far = false;  // палець чи мишка вже тягне, це не клік
let trace = [];   // останні точки руху: з якою швидкістю відпустили
let opened = -1000;  // коли відкрили панель
function listen() {
$("map").onpointerdown = e => {
  if (e.button || !data) return;
  if (!fingers.size) far = false;
  fingers.set(e.pointerId, {x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY});
  if (fingers.size > 1) far = true;
  if (!flying) halt();  // дотик спиняє розгін
  trace = [];
  $("map").setPointerCapture(e.pointerId);
};
$("map").onpointermove = e => {
  mouse = e.pointerType === "mouse" ? {x: e.clientX, y: e.clientY} : null;
  if (!data) return;
  const f = fingers.get(e.pointerId);
  if (!f) { hover(); return; }
  const was = [...fingers.values()].map(q => ({...q}));
  if (!far && Math.hypot(e.clientX - f.x0, e.clientY - f.y0) <= (mouse ? 5 : 9)) return;
  if (!far) halt();
  far = true;
  f.x = e.clientX; f.y = e.clientY;
  const now = [...fingers.values()];
  $("map").classList.add("drag");
  if (now.length === 1) {
    trace = [...trace.filter(q => e.timeStamp - q.t < 80), {t: e.timeStamp, x: f.x, y: f.y}];
    move({x: view.x + now[0].x - was[0].x, y: view.y + now[0].y - was[0].y, k: view.k});
    return;
  }
  trace = [];
  const mid = q => [(q[0].x + q[1].x) / 2, (q[0].y + q[1].y) / 2], wide = q => Math.hypot(q[0].x - q[1].x, q[0].y - q[1].y) || 1;
  zoomAt(...mid(was), wide(now) / wide(was), ...mid(now));
};
$("map").onpointerup = $("map").onpointercancel = e => {
  if (!fingers.delete(e.pointerId)) return;
  if (fingers.size === 1) draw(view);  // щипок скінчився
  if (fingers.size) return;
  $("map").classList.remove("drag");
  if (!far && e.type === "pointerup") { act(targetAt(e.clientX, e.clientY)); return; }
  // відпустили на ходу: дошка плавно докочується
  const [a, b] = [trace[0], trace[trace.length - 1]], long = trace.length > 1 && e.timeStamp - b.t < 50 ? b.t - a.t : 0;
  const speed = d => Math.max(-3, Math.min(3, d / long)), vx = long ? speed(b.x - a.x) : 0, vy = long ? speed(b.y - a.y) : 0;
  if (!lite.matches && Math.hypot(vx, vy) > .2) move({x: view.x + vx * COAST, y: view.y + vy * COAST, k: view.k}, COAST); else hover();
};
$("map").onpointerleave = () => { mouse = null; if (data) hover(); };
if (options.days) {
  if (phone.addEventListener) phone.addEventListener("change", () => { if (data) redays(); });
  setInterval(() => { if (current && current.days && current.days.today !== dayKey(new Date())) redays(); }, 60000);  // настав новий день
}
$("map").addEventListener("wheel", e => {
  e.preventDefault();
  if (!data) return;
  if (flying || lag === COAST) halt();
  const by = Math.max(-240, Math.min(240, e.deltaY * (e.deltaMode ? 33 : 1)));
  zoomAt(e.clientX, e.clientY, Math.exp(-by * (e.ctrlKey ? .01 : .0018)), e.clientX, e.clientY, WHEEL);  // ctrlKey: щипок на тачпаді
}, {passive: false});
addEventListener("keydown", e => { if (e.key === "Escape" && data) act({do: "back"}); });
addEventListener("resize", () => { if (!data) return; if (aim.whole) move(wholeView()); else move({...aim}); });
// старіші браузери: перетягування не гортає сторінку й не масштабує все вікно
$("map").addEventListener("touchmove", e => e.preventDefault(), {passive: false});
addEventListener("gesturestart", e => e.preventDefault());
$("all").onclick = () => { if (page) close(); move(wholeView(), "fly"); };
// після дотику браузер шле ще й click у ту саму точку, а там уже кнопка щойно відкритої панелі: такий не рахуємо
$("read").addEventListener("click", e => { if (performance.now() - opened < 400) { e.preventDefault(); e.stopPropagation(); } }, true);
for (const [box, inside] of [["read", true], ["side", false]]) $(box).addEventListener("click", e => {
  const b = e.target.closest("button[data-go]");
  if (!b) return;
  const [kind, ...id] = b.dataset.go.split(":");
  open({[kind]: id.join(":")}, inside);
});
}

/* ---------- ВХІД: README.md, «Підключити» ---------- */
function start(root, board, what) {
  options = {inboxColor: "#a86a00", ...what};
  const {states, lists, ...texts} = options.texts || {};
  Object.assign(TEXTS, texts);
  Object.assign(TEXTS.states, states);
  Object.assign(TEXTS.lists, lists);
  build(root);
  update(board);
  move(wholeView());
}
// нові дані: дошка лишається там, де на неї дивляться
function update(board) {
  PEOPLE = board.people;
  PERSON = new Map(PEOPLE.map(p => [p.id, p]));
  if (BoardMap.use(board.dirs, board.start)) {
    for (const list of [labels, ideas, grounds]) { for (const e of list.values()) e.remove(); list.clear(); }
    for (const e of boxes.values()) { e.box.remove(); e.head.remove(); }
    boxes.clear();
  }
  if (filter.person !== null && !PERSON.has(filter.person) || filter.dir && !DIR.has(filter.dir)) filter = NONE;
  data = board;
  render();
  if (aim.whole && !page) move(wholeView(), "fly");
}
// показати картку; якщо вона вже в архіві, її запис
function openCard(id) {
  const c = cardOf(id);
  if (!c) return;
  const dotted = !current.pos.has(id) && spotOf(id);
  if (dotted) {  // її день розгортаємо, щоб крапку було видно
    const day = current.days.days.find(q => q.head === dotted);
    if (day) { dayOpen.set(day.date, true); redays(); }
  }
  const next = current.pos.has(id) ? {card: id} : dotted ? {card: id, dot: true} : c.record && recOf(c.record) ? {rec: c.record} : null;
  if (!next) return;
  const p = shownIn(next).at(shownIn(next).id), f = frame(), k = 1;
  move({k, x: f.x + f.w / 2 - k * (p.x + (p.w || W) / 2), y: f.y + f.h / 2 - k * (p.y + (p.h || H) / 2)});
  open(next);
}
// людина саме щось пише чи вибирає в панелі: нові дані краще дати трохи згодом
const busy = () => Boolean(page && (page.slip || [...$("read").querySelectorAll("input,textarea")].some(e => e.value !== e.defaultValue)));

return {start, update, openCard, busy,
  // нутрощі для перевірок (tests/), не для сторінок
  inside: {...BoardMap, view, draw, act, targetAt, move, open, close, choose, wholeView, labels, nodes, notes, slipNodes, dotNodes, dayNodes, get current() { return current; }}};
})();
