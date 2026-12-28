"use strict";
/* Розкладка дошки: де стоять площі напрямків, картки, архіви й лінії між ними. Чиста функція від даних (README.md, «Формат»):
   без сторінки, випадковості й запитів, тому ті самі дані дають ті самі місця на всіх екранах. Малює board.js. */
const BoardMap = (() => {
const DIRS = [], DIR = new Map();                // напрямки з даних; i: котрий за порядком

/* ================= МІСТО. Місце й ширина кожного напрямку приходять у даних (places.py); порожнє місце чекає на свій
   напрямок, тож новий чи прибраний напрямок решти не рухає. Міст два:
   кільце (12–14 напрямків): три ряди й кільце вулиць. Від карток не залежить; єдиний виняток: коли двоє посередині
   переповнюються вниз, нижня половина міста відступає на ряд;
   квартали (будь-скільки, у даних є street): по два ряди невисоких площ уздовж кожної вулиці, між вулицями проспекти.
   Переросла площа запас свого ряду: вулиці нижче відступають ================= */
const CITY = {top: [3, 3, 4, 3], left: [4], centre: [2, 2], right: [4], bottom: [3, 4, 3, 3]};  // колонок у місцях за порядком; те саме, що SEATS у places.py
const W = 168, H = 92, GX = 32, GY = 45;         // картка; GX: тут стрілки ланцюжків; GY: вулиця під кожним рядом
const PAD = 24, SPINE = 60, TITLE = 84, LIST = 108; // SPINE: смуга головної вулиці; TITLE: смуга назви, вона вміщує назву й здалеку; LIST: «Ще не задачі»
const ROWS = 3, AVE = 104, GAP = 36, MID = 100;  // рядів у напрямку, місце під вулицю кільця, проміжок між сусідами й між двома посередині
const SX = W + GX, SY = H + GY;
const DH = TITLE + ROWS * SY + LIST + 6;
const SLOT = 2 * SX - GX + PAD + SPINE, BLOCK = 3; // квартали: ширина одного місця (дві колонки) і скільки місць від проспекту до проспекту
const WAY = 140;                                   // квартали: ширина вулиці й проспекту, поруч уміщається 18 ліній
const ROOM = TITLE + 2 * SY + 6, YARD = 56;        // висота, яку ряд має від початку, і проміжок між вулицями різних кварталів
const rowsOf = d => d.street === undefined ? ROWS : 1;  // рядів у площі від початку
const faceAt = (p, low) => ({x: p.x + W - 30, y: p.y + (low ? 0 : -10), w: 38, h: 38});  // аватарка над правим верхнім кутом картки
// архів напрямку: рамка з його боку міста, у ній картки записів
const REC_H = 136, REC_GAP = 14, ARCH_GAP = 56, SIDE_W = 340;     // ARCH_GAP: від напрямку до архіву; SIDE_W: колонка архіву ліворуч і праворуч
const HEAD = {across: 56, side: 92};                               // смуга назви архіву: згори й знизу один рядок, збоку два
// окремі напрямки (apart) і рамки блоків
const APART = 96, ZONE = 20, BAND = 150;                          // проміжок від міста; поля рамки; смуга її назви вгорі
const SLIPS = 4, SLIPS_MAX = 24;                                  // нерозібраних у колонці й усього на дошці
const TALL = {left: 7, right: 7, centre: 4};                      // скільки записів в одній бічній колонці, далі друга, назовні
const textedMemo = new WeakMap();
function texted(data) {  // запис без тексту не показуємо й не згадуємо
  if (!textedMemo.has(data.records)) textedMemo.set(data.records, data.records.filter(r => (r.text || "").trim()));
  return textedMemo.get(data.records);
}
const widthOf = d => d.cols * SX - GX + PAD + SPINE;
const vertical = axis => axis === "west" || axis === "east";

const cities = new Map();
function cityFor(rows) {  // rows: на скільки рядів виріс центр
  if (cities.has(rows)) return cities.get(rows);
  const box = new Map(), gate = new Map(), drop = rows * SY, midY = DH + AVE, lowY = 2 * midY + drop;
  // ряд напрямків зліва направо від x; повертає, де він скінчився
  const row = (side, x, y, gap = GAP, more = 0) => {
    const own = DIRS.filter(d => d.side === side), free = CITY[side].flatMap((cols, place) => own.some(d => d.place === place) ? [] : [{cols, place}]);
    for (const d of [...own, ...free].sort((a, b) => a.place - b.place)) {
      const w = widthOf(d), west = d.spine === "west";
      if (d.key) box.set(d.key, {key: d.key, x, y, w, h: DH + more, ox: x + (west ? SPINE : PAD), oy: y + TITLE, spine: west ? x + SPINE / 2 : x + w - SPINE / 2});
      x += w + gap;
    }
    return x - gap;
  };
  row("top", 0, 0);
  row("bottom", 0, lowY);
  const west = row("left", 0, midY) + AVE / 2, east = row("centre", west + AVE / 2, midY, MID, drop) + AVE / 2;
  row("right", east + AVE / 2, midY);
  const axis = {top: midY - AVE / 2, low: lowY - AVE / 2, west, east};
  // в'їзд: на якій вулиці кільця й де саме
  for (const b of box.values()) {
    const {side, place} = DIR.get(b.key);
    gate.set(b.key, side === "top" ? {axis: "top", at: b.spine} : side === "bottom" ? {axis: "low", at: b.spine}
      : {axis: side === "right" || side === "centre" && place ? "east" : "west", at: b.oy + H / 2 + (side === "centre" ? 0 : SY)});
  }
  const city = {box, axis, gate, width: Math.max(0, ...[...box.values()].map(b => b.x + b.w)), height: Math.max(DH, ...[...box.values()].map(b => b.y + b.h))};
  cities.set(rows, city);
  return city;
}

// квартали. cells: де стоять картки; від них залежить лише висота рядів
const slotX = place => place * (SLOT + GAP) + Math.floor((place + 1) / BLOCK) * (WAY - GAP);
const heightOf = (d, rows) => TITLE + rows * SY + ((d.ideas || []).length ? LIST : 0) + 6;
function streetsFor(cells) {
  const box = new Map(), gate = new Map(), axis = {}, last = Math.max(...DIRS.filter(d => !d.apart).map(d => d.street));
  const high = d => heightOf(d, 1 + Math.max(0, ...[...cells.get(d.key).values()].map(p => layer(d, p.c, p.r))));
  const row = (street, side) => DIRS.filter(d => d.street === street && d.side === side);
  let y = 0;
  for (let s = 0; s <= last; s++) {
    if (s) y += WAY + YARD + Math.max(ROOM, ...row(s - 1, "bottom").map(high)) + Math.max(ROOM, ...row(s, "top").map(high));
    axis["h" + s] = y + ROOM + WAY / 2;
    for (const side of ["top", "bottom"]) for (const d of row(s, side)) {
      const x = slotX(d.place), slots = Math.ceil(d.cols / 2), w = slots * (SLOT + GAP) - GAP, h = heightOf(d, 1), top = y + ROOM + (side === "top" ? -h : WAY);
      const west = d.spine === "west";
      box.set(d.key, {key: d.key, x, y: top, w, h, ox: west ? x + SPINE : x + w - SPINE - d.cols * SX + GX,
        oy: side === "top" ? y + ROOM - 6 - SY : top + TITLE, spine: west ? x + SPINE / 2 : x + w - SPINE / 2});
      gate.set(d.key, {axis: "h" + s, at: box.get(d.key).spine});
    }
  }
  const list = [...box.values()], width = Math.max(...list.map(b => b.x + b.w));
  for (let p = BLOCK - 1; p === BLOCK - 1 || slotX(p) < width; p += BLOCK) axis["v" + p] = slotX(p) - WAY / 2;
  return {box, axis, gate, width, height: Math.max(...list.map(b => b.y + b.h))};
}

/* ---------- ЛІНІЯ КУРСУ (dir.course): одна лінія, станції згори вниз за порядком даних, дії відгалужуються праворуч, дати
   табличками. Довга лінія переходить у наступний стовпчик. Від екрана нічого не залежить: на телефоні та сама ---------- */
// ширина стовпчика, проміжок, де лінія, звідки текст і його ширина; висоти рядків; з якої довжини ділимо на стовпчики
const COL = 430, CGAP = 40, LINE_X = 30, TEXT_X = 66, TEXT_W = 350, RING_R = 17;
const COURSE_HEAD = 132, GROUP_H = 54, STOP_H = 96, DEED_H = 112, PLATE_H = 46, LONG = 1500;
// найнижчі стовпчики, у які шматки лягають за порядком, не більш як count стовпчиків
function columns(units, count) {
  const tall = u => u.reduce((n, q) => n + q.h, 0);
  const pack = limit => units.reduce((out, u) => {
    const last = out[out.length - 1];
    if (last && last.h + tall(u) <= limit) { last.units.push(u); last.h += tall(u); } else out.push({units: [u], h: tall(u)});
    return out;
  }, []);
  let lo = Math.max(0, ...units.map(tall)), hi = units.reduce((n, u) => n + tall(u), 0);
  while (lo < hi) { const m = lo + hi >> 1; if (pack(m).length > count) lo = m + 1; else hi = m; }
  return pack(lo);
}
function courseArea(d, data, x, y) {
  const course = d.course, own = data.cards.filter(c => c.dir === d.key), stations = own.filter(c => c.stop !== undefined);
  const order = new Map(course.groups.flatMap((_, g) => stations.filter(c => c.stop === g)).map((c, i) => [c.id, i]));
  const deeds = own.filter(c => c.at).map((c, n) => ({t: "deed", id: c.id, h: DEED_H, n, at: c.at.filter(id => order.has(id))}));
  const plate = q => ({t: "plate", h: PLATE_H, date: q.date, title: q.title});
  const after = id => [...(course.dates || []).filter(q => (q.after || null) === id).map(plate),
    ...deeds.filter(q => (q.at.length ? q.at.reduce((a, b) => order.get(b) > order.get(a) ? b : a) : null) === id)];
  // дія стоїть раз: під останньою зі своїх тем. Дати й дії без теми згори
  const units = [after(null), ...course.groups.map((name, g) => {
    const rows = stations.filter(c => c.stop === g).flatMap(c => [{t: "stop", id: c.id, h: STOP_H}, ...after(c.id)]);
    return rows.length ? [{t: "group", h: GROUP_H, name}, ...rows] : [];
  })].filter(u => u.length);
  const cols = columns(units, Math.max(1, Math.ceil(units.flat().reduce((n, q) => n + q.h, 0) / LONG)));

  const pos = new Map(), stops = new Map(), groups = [], plates = [], ties = [], line = [];
  cols.forEach((col, i) => {
    const cx = x + PAD + i * (COL + CGAP), here = [];
    let cy = y + COURSE_HEAD;
    for (const unit of col.units) for (const q of unit) {
      if (q.t === "group") groups.push({name: q.name, x: cx, y: cy + 6, w: COL, h: unit.reduce((n, p) => n + p.h, 0) - 8});
      else if (q.t === "plate") plates.push({x: cx + TEXT_X, y: cy + 5, w: TEXT_W, h: q.h - 10, date: q.date, title: q.title});
      else if (q.t === "stop") {
        const s = {id: q.id, x: cx + LINE_X, y: cy + q.h / 2, col: i};
        stops.set(q.id, s); here.push(s);
        pos.set(q.id, {x: cx + 4, y: cy + 4, w: COL - 8, h: q.h - 8, r: 0});
      } else {
        const p = {x: cx + TEXT_X, y: cy + 7, w: TEXT_W, h: q.h - 14, r: 0};
        pos.set(q.id, p);
        for (const id of q.at) {  // жовта гілка від кожної своєї станції; з чужого стовпчика лише пеньок
          const s = stops.get(id), rail = s.x + 24 + 5 * (q.n % 3), from = [s.x + RING_R, s.y], end = p.y + p.h / 2;
          ties.push({id: q.id, points: s.col === i ? [from, [rail, s.y], [rail, end], [p.x, end]] : [from, [s.x + 30, s.y]]});
        }
      }
      cy += q.h;
    }
    if (!here.length) return;
    const first = here[0], bottom = cy + 4, top = y + COURSE_HEAD - 8;
    if (line.length) {  // з низу попереднього стовпчика проміжком угору
      const last = line[line.length - 1], gap = cx - CGAP / 2, low = line.low;
      line.push([last[0], low], [gap, low], [gap, top], [first.x, top]);
    }
    line.push([first.x, first.y], [first.x, here[here.length - 1].y]);
    line.low = bottom;
  });
  const w = Math.max(1, cols.length) * (COL + CGAP) - CGAP + 2 * PAD;   // порожній (зламаний) файл теж видно
  const h = COURSE_HEAD + Math.max(STOP_H, ...cols.map(c => c.h)) + 24;
  return {dir: d, box: {key: d.key, x, y, w, h, ox: x + PAD, oy: y + TITLE, spine: x + PAD / 2}, cells: new Map(), pos, rect: {x, y, w, h}, arch: null,
    label: {x: x + PAD, y, w: w - PAD - 12, h: TITLE - 18}, list: {x: x + PAD, y: y + h - 6, w: w - PAD, h: 0},
    course: {line: tidy([...line]), stops: [...stops.values()], groups, plates, ties, head: {x: x + PAD, y: y + TITLE - 4, w: w - 2 * PAD}}};
}

// смуги доби (dir.strip.rows): по рядку на день, заштриховані проміжки (off, у годинах 0–24) і позначка «зараз»
const STRIP_ROW = 104;
function stripArea(d, x, y) {
  const w = 3 * SX - GX + 2 * PAD, h = TITLE + d.strip.rows.length * STRIP_ROW + 6;
  return {dir: d, box: {key: d.key, x, y, w, h, ox: x + PAD, oy: y + TITLE, spine: x + PAD / 2}, cells: new Map(), pos: new Map(), rect: {x, y, w, h}, arch: null,
    label: {x: x + PAD, y, w: w - PAD - 12, h: TITLE - 18}, list: {x: x + PAD, y: y + h - 6, w: w - PAD, h: 0},
    strip: {x: x + PAD, y: y + TITLE, w: w - 2 * PAD, rows: d.strip.rows}};
}

// окремі напрямки: не частина міста, без ліній і журналу. Стовпчиками праворуч від from, картки рядами за порядком у даних
// (курс своєю лінією, смуги доби без карток). Блок (dir.block, типово "apart") має свою рамку й починає свій стовпчик
const blockOf = d => d.block || "apart";
function apartAreas(data, from, top, high) {
  const out = [], apart = DIRS.filter(q => q.apart), blocks = [...new Set(apart.map(blockOf))];
  let x = from, y = top, wide = 0, block = blocks[0];
  for (const d of blocks.flatMap(b => apart.filter(q => blockOf(q) === b))) {
    if (blockOf(d) !== block) { x += wide + APART; y = top; wide = 0; block = blockOf(d); }
    if (d.course || d.strip) {
      const make = () => d.strip ? stripArea(d, x, y) : courseArea(d, data, x, y);
      let a = make();
      if (y > top && y + a.rect.h > top + high) { x += wide + GAP; y = top; wide = 0; a = make(); }
      out.push(a);
      y += a.rect.h + GAP;
      wide = Math.max(wide, a.rect.w);
      continue;
    }
    const own = data.cards.filter(c => c.dir === d.key), cols = Math.max(2, Math.min(4, Math.ceil(Math.sqrt(own.length))));
    const w = cols * SX - GX + 2 * PAD, h = TITLE + Math.max(1, Math.ceil(own.length / cols)) * SY + 6;
    if (y > top && y + h > top + high) { x += wide + GAP; y = top; wide = 0; }
    const cells = new Map(own.map((c, i) => [c.id, {c: i % cols, r: Math.floor(i / cols)}]));
    const pos = new Map([...cells].map(([id, p]) => [id, {x: x + PAD + p.c * SX, y: y + TITLE + p.r * SY, r: p.r}]));
    out.push({dir: d, box: {key: d.key, x, y, w, h, ox: x + PAD, oy: y + TITLE, spine: x + PAD / 2}, cells, pos, rect: {x, y, w, h}, arch: null,
      label: {x: x + PAD, y, w: w - PAD - 12, h: TITLE - 18}, list: {x: x + PAD, y: y + h - 6, w: w - PAD, h: 0}});
    y += h + GAP;
    wide = Math.max(wide, w);
  }
  return out;
}
/* ---------- АРХІВ ДНЯМИ. Напрямок це лінія метро, закрита картка це станція, час іде зліва направо смугами годин.
   Лінії дня за спаданням числа станцій, кінці всіх днів на одній вертикалі. На телефоні ті самі лінії стоять сторч. ---------- */
// row: ширина рядка дати; step: місце станції; pad і least: поля й найменша ширина години; tall і low: висота лінії з похилими
// підписами й лінії на одну-дві станції; hours: рядок годин; tail: місце під кінцеву плашку; flat: підпис у низькій лінії
const DAY = {row: 900, narrow: 390, head: 64, gap: 12, step: 40, pad: 30, least: 2.6, tall: 222, low: 46, hours: 56, tail: 360, flat: 340, lean: 240, empty: 56};
const two = n => String(n).padStart(2, "0");
const dayKey = t => `${t.getFullYear()}-${two(t.getMonth() + 1)}-${two(t.getDate())}`;  // за годинником того, хто дивиться
// чим станція: відмова, записала сесія, відповіла людина своїми словами, просто «готово»
const stopKind = c => c.tone === "no" ? "no" : c.by === "ses" ? "ses" : c.said ? "you" : "done";
// станція на смузі: куди натискати саму точку
const stopAt = (q, x, y) => Object.assign(q, {x, y, hit: {x: x - DAY.step / 2, y: y - DAY.step / 2, w: DAY.step, h: DAY.step}});

// день зліва направо: смуги лише тих годин, де щось закрито, кожна така широка, як найгустіша лінія в ній
function across(day, groups, list, end, top) {
  const hours = [...new Set(list.map(q => q.hour))].sort((a, b) => a - b);
  const wide = hours.map(h => Math.max(DAY.least, ...groups.map(([, own]) => own.filter(q => q.hour === h).length)) * DAY.step + DAY.pad);
  let x = end - wide.reduce((s, w) => s + w, 0), y = top + DAY.hours, left = x - 20;
  const lefts = wide.map(w => (x += w) - w);
  for (const [dir, own, waits] of groups) {
    const low = own.length <= 2, at = y + (low ? DAY.low - 16 : DAY.tall - 34);
    y += low ? DAY.low : DAY.tall;
    hours.forEach((h, i) => {
      const here = own.filter(q => q.hour === h);
      here.forEach((q, j) => stopAt(q, lefts[i] + wide[i] - DAY.pad / 2 - (here.length - j) * DAY.step + DAY.step / 2, at));
    });
    const first = own[0].x, last = own[own.length - 1].x;
    if (low) {  // підписи в ряд над лінією: праворуч від станцій, а коли там тісно, то ліворуч від них
      const need = own.length * DAY.flat, before = last + 22 + need > end + 30, from = before ? first - 22 - need : last + 22;
      own.forEach((q, i) => { q.tag = {x: from + i * DAY.flat, y: at - 25, w: DAY.flat - 14, h: 19, before}; });
      left = Math.min(left, from - 8);
    } else for (const q of own) q.tag = {x: q.x - 2, y: at - 14, len: DAY.lean};
    day.lines.push({dir, count: own.length, waits, low,
      track: {x: first, y: at - (low ? 3 : 5), w: end + 40 - first, h: low ? 6 : 10},
      end: {x: end + 40, y: at - (low ? 17 : 20), w: DAY.tail - 48, h: low ? 34 : 40}});
  }
  day.bands = hours.map((hour, i) => ({hour, odd: i % 2 === 1, x: lefts[i], y: top, w: wide[i], h: y - top}));
  return {left, bottom: y};
}

// телефон: лінія стоїть сторч, новіші зверху; висота рядка з довжини тексту, довше обрізає сам підпис
function upward(day, groups, x, w, top) {
  let y = top;
  for (const [dir, own, waits] of groups) {
    const line = {dir, count: own.length, waits, low: false, end: {x: x + 14, y, w: w - 28, h: 40}};
    y += 46;
    const from = y;
    for (const q of [...own].reverse()) {
      const title = Math.min(2, Math.ceil(q.title.length / 38) || 1), told = q.kind === "you" ? q.said : q.kind === "no" ? "не буду" : q.kind === "done" ? "готово" : "";
      const said = told ? Math.min(3, Math.ceil(told.length / 32)) : 0, h = 16 + title * 19 + said * 22 + 9;
      stopAt(q, x + 22, y + 12);
      q.hit = {x: x + 8, y, w: w - 14, h: h - 3};
      q.text = {x: x + 44, y, w: w - 54, h: h - 6, title, said};
      y += h;
    }
    line.track = {x: x + 18, y: from - 6, w: 8, h: y - from};
    day.lines.push(line);
    y += 14;
  }
  return y;
}

function daysBlock(data, o, right, top) {
  const byDay = new Map([[o.today, []]]), waits = new Map();
  for (const c of data.cards) {
    if (c.status !== "done") { waits.set(c.dir, (waits.get(c.dir) || 0) + 1); continue; }
    const t = c.when && DIR.has(c.dir) && !DIR.get(c.dir).apart ? new Date(c.when) : null;  // окремі лінії не напрямки міста
    if (!t || isNaN(t)) continue;
    const date = dayKey(t);
    if (!byDay.has(date)) byDay.set(date, []);
    byDay.get(date).push({id: c.id, dir: c.dir, kind: stopKind(c), said: c.said || "",
      title: o.skip && c.title.startsWith(o.skip) ? c.title.slice(o.skip.length) : c.title, at: +t, date,
      hour: t.getHours(), time: two(t.getHours()) + ":" + two(t.getMinutes())});
  }
  const row = o.narrow ? DAY.narrow : DAY.row, end = right - DAY.tail, days = [], dots = [], spots = new Map();
  let y = top, leftmost = right - row;
  for (const date of [...byDay.keys()].sort().reverse()) {
    const list = byDay.get(date).sort((a, b) => a.at - b.at), open = o.open.has(date) ? o.open.get(date) : date === o.today;
    const day = {date, today: date === o.today, open, count: list.length, head: {x: right - row, y, w: row, h: DAY.head}, lines: [], bands: [], empty: null};
    days.push(day);
    if (!open) {
      for (const q of list) spots.set(q.id, day.head);
      day.box = day.head;
      y += DAY.head + DAY.gap;
      continue;
    }
    // зверху напрямок, де того дня найбільше; порівну: в порядку напрямків
    const groups = DIRS.map(d => [d.key, list.filter(q => q.dir === d.key), waits.get(d.key) || 0]).filter(g => g[1].length)
      .sort((a, b) => b[1].length - a[1].length);
    let left = right - row, bottom = y + DAY.head;
    if (!list.length) {
      day.empty = {x: right - row + 22, y: bottom, w: row - 44, h: DAY.empty};
      bottom += DAY.empty;
    } else if (o.narrow) bottom = upward(day, groups, right - row, row, bottom);
    else {
      const laid = across(day, groups, list, end, bottom);
      left = Math.min(left, laid.left);
      bottom = laid.bottom;
    }
    for (const q of list) { dots.push(q); spots.set(q.id, q.hit); }
    day.box = {x: left, y, w: right - left, h: bottom + 10 - y};
    leftmost = Math.min(leftmost, left);
    y += day.box.h + DAY.gap;
  }
  return {rect: {x: leftmost, y: top, w: right - leftmost, h: y - DAY.gap - top}, narrow: o.narrow, today: o.today, days, dots, spots};
}

const cover_ = rects => {  // найменший прямокутник довкола всіх
  if (!rects.length) return null;
  const x = Math.min(...rects.map(r => r.x)), y = Math.min(...rects.map(r => r.y));
  return {x, y, w: Math.max(...rects.map(r => r.x + r.w)) - x, h: Math.max(...rects.map(r => r.y + r.h)) - y};
};
// рамки блоків зліва направо: архів, місто, окремі. Спільний верх і низ; назва кожної в смузі вгорі
function framed(list) {
  const all = list.filter(q => q[1]), top = Math.min(...all.map(q => q[1].y)) - ZONE - BAND, bottom = Math.max(...all.map(q => q[1].y + q[1].h)) + ZONE;
  return all.map(([key, r]) => ({key, x: r.x - ZONE, y: top, w: r.w + 2 * ZONE, h: bottom - top}));
}

// якими вулицями кільця їхати між двома напрямками: коротшим боком. Залежить лише від самих напрямків
const ROUND = ["top", "east", "low", "west"];
const trips = new Map();
function trip(from, to, city) {  // city: лише для кварталів
  if (DIR.get(from).i > DIR.get(to).i) return [...trip(to, from, city)].reverse();
  const id = from + " " + to;
  if (trips.has(id)) return trips.get(id);
  const {gate, axis} = city || cityFor(0), a = gate.get(from), b = gate.get(to);
  let best = null;
  if (city) {  // квартали: спільною вулицею або найближчим проспектом
    const far = k => Math.abs(a.at - axis[k]) + Math.abs(b.at - axis[k]);
    best = {list: a.axis === b.axis ? [a.axis] : [a.axis, Object.keys(axis).filter(k => k[0] === "v").reduce((m, k) => far(k) < far(m) ? k : m), b.axis]};
  } else
  for (const step of [1, 3]) {
    const list = [a.axis];
    while (list[list.length - 1] !== b.axis) list.push(ROUND[(ROUND.indexOf(list[list.length - 1]) + step) % 4]);
    let len = 0, at = a.at;
    list.forEach((ax, i) => {
      const end = i === list.length - 1 ? b.at : axis[list[i + 1]];
      len += Math.abs(end - at);
      at = axis[ax];
    });
    if (!best || len < best.len) best = {list, len};
  }
  trips.set(id, best.list);
  return best.list;
}

/* ================= КАРТКИ: чиста функція від даних, без випадковості й фізики ================= */
const cellKey = (c, r) => c + ":" + r;
const fromSpine = (d, c) => d.spine === "west" ? c : d.cols - 1 - c;  // яка це колонка від головної вулиці

// на скільки рядів чи колонок назовні виходить місце
function layer(d, c, r) {
  if (d.side === "top") return Math.max(0, -r);
  if (d.side === "left") return Math.max(0, -c);
  if (d.side === "right") return Math.max(0, c - d.cols + 1);
  return Math.max(0, r - rowsOf(d) + 1);
}
// шлях від картки вулицями до в'їзду
function toGate(d, c, r) {
  const along = fromSpine(d, c) * SX + W / 2;
  const down = d.side === "top" ? (rowsOf(d) - 1 - r) * SY : d.side === "bottom" ? r * SY : Math.abs(r - (d.side === "centre" ? 0 : 1)) * SY;
  return along + down;
}
// усі місця, від найзручніших; extra: скільки шарів назовні дозволено
function places(d, extra) {
  const out = [];
  const c0 = d.side === "left" ? -extra : 0, c1 = d.cols - 1 + (d.side === "right" ? extra : 0);
  const r0 = d.side === "top" ? -extra : 0, r1 = rowsOf(d) - 1 + (d.side === "bottom" || d.side === "centre" ? extra : 0);
  const sideways = d.side === "left" || d.side === "right";
  for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
    const u = fromSpine(d, c), v = d.side === "top" ? rowsOf(d) - 1 - r : r;
    out.push({c, r, rank: sideways ? u * 100 + Math.abs(r - 1) * 10 + r : v * 100 + u});
  }
  return out.sort((a, b) => a.rank - b.rank);
}

// ланцюжки (залежності всередині напрямку): групи пов'язаних карток
function chains(own, links) {
  const ids = new Set(own.map(c => c.id)), top = new Map(own.map(c => [c.id, c.id]));
  const find = id => top.get(id) === id ? id : find(top.get(id));
  for (const l of links) if (l.t === "d" && ids.has(l.a) && ids.has(l.b)) top.set(find(l.a), find(l.b));
  const groups = new Map();
  for (const c of own) {
    const g = find(c.id);
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push(c);
  }
  return [...groups.values()];
}

// ланцюжок → блок: вісь зліва направо, відгалуження нижче
function blocks(own, links, cols) {
  const ids = new Set(own.map(c => c.id)), parent = new Map(), kids = new Map(own.map(c => [c.id, []]));
  const order = new Map(own.map((c, i) => [c.id, i]));
  for (const l of links) if (l.t === "d" && ids.has(l.a) && ids.has(l.b) && !parent.has(l.a)) parent.set(l.a, l.b);
  for (const c of own) if (parent.has(c.id)) kids.get(parent.get(c.id)).push(c.id);
  const depth = id => 1 + Math.max(0, ...kids.get(id).map(depth));
  for (const list of kids.values()) list.sort((a, b) => depth(b) - depth(a) || order.get(a) - order.get(b));
  return own.filter(c => !parent.has(c.id)).map(root => {
    const cells = [];
    let low = 0;
    const put = (id, c, r) => {
      cells.push({id, c, r});
      low = Math.max(low, r);
      kids.get(id).forEach((k, i) => {
        let kc = c + 1, kr = i ? low + 1 : r;
        if (kc >= cols) { kc = 0; kr = low + 1; }  // задовгий ланцюжок переноситься, як рядок тексту
        put(k, kc, kr);
      });
    };
    put(root.id, 0, 0);
    return cells;
  });
}

// стартова укладка: перебір усіх положень ланцюжків, решта карток по вільних місцях.
// Чим більше сильних зв'язків назовні, тим коротший шлях до в'їзду; TIDY тримає картки щільно
const TIDY = 1.2;
const packed = new Map();
function pack(d, cards, links, weight) {
  const memo = d.key + "|" + cards.map(c => c.id + (weight.get(c.id) || 0)).join();
  if (packed.has(memo)) return packed.get(memo);
  // ліворуч і праворуч площа росте лише вбік: ланцюжок, вищий за неї, лягає окремими картками
  const tall = b => (d.side === "left" || d.side === "right") && b.some(x => x.r >= ROWS);
  const all = blocks(cards, links, d.cols).flatMap(b => tall(b) ? b.map(x => [{...x, c: 0, r: 0}]) : [b]), multi = all.filter(b => b.length > 1), single = all.filter(b => b.length === 1).map(b => b[0].id);
  single.sort((a, b) => (weight.get(b) || 0) - (weight.get(a) || 0));
  const cost = (id, p) => (weight.get(id) || 0) * toGate(d, p.c, p.r) / SX;
  let best = null, tries = 0;
  for (let extra = 0; !best; extra++) {
    const spots = places(d, extra), rank = new Map(spots.map((p, i) => [cellKey(p.c, p.r), i]));
    const at = new Map(), used = new Set();
    const go = (n, sum) => {
      if (best && (sum >= best.sum || ++tries > 40000)) return;  // межа кроків, а не часу: в усіх вийде те саме
      if (n < multi.length) {
        for (const s of spots) {
          const cells = multi[n].map(x => ({id: x.id, c: s.c + x.c, r: s.r + x.r}));
          if (!cells.every(x => rank.has(cellKey(x.c, x.r)) && !used.has(cellKey(x.c, x.r)))) continue;
          for (const x of cells) { used.add(cellKey(x.c, x.r)); at.set(x.id, {c: x.c, r: x.r}); }
          go(n + 1, sum + cells.reduce((t, x) => t + cost(x.id, x) + TIDY * rank.get(cellKey(x.c, x.r)), 0));
          for (const x of cells) { used.delete(cellKey(x.c, x.r)); at.delete(x.id); }
        }
        return;
      }
      const free = spots.filter(p => !used.has(cellKey(p.c, p.r))).slice(0, single.length);
      if (free.length < single.length) return;
      const near = free.map(p => ({p, w: toGate(d, p.c, p.r)})).sort((a, b) => a.w - b.w).map(x => x.p);
      for (const p of free) sum += TIDY * rank.get(cellKey(p.c, p.r));
      single.forEach((id, i) => sum += cost(id, near[i]));
      if (best && sum >= best.sum - 1e-9) return;
      const cells = new Map(at);
      single.forEach((id, i) => cells.set(id, {c: near[i].c, r: near[i].r}));
      best = {sum, cells};
    };
    go(0, 0);
  }
  packed.set(memo, best.cells);
  return best.cells;
}

// місця карток напрямку: стартова укладка (data.start), далі по журналу (додали / завершили). Старих не чіпаємо,
// і пізніші зв'язки нікого не рухають: усе, від чого залежить місце, записане в start і log
function fill(d, data, weight) {
  const at = new Map(pack(d, data.start.cards.filter(c => c.dir === d.key), data.start.links, weight));
  const used = new Set([...at.values()].map(p => cellKey(p.c, p.r)));
  const put = (id, p) => { at.set(id, {c: p.c, r: p.r}); used.add(cellKey(p.c, p.r)); };
  const take = id => { const p = at.get(id); if (!p) return; used.delete(cellKey(p.c, p.r)); at.delete(id); return p; };
  for (const step of data.log) {
    if (step.dir !== d.key) continue;
    if (step.add) {
      const dep = at.has(step.near);
      for (let extra = 0; !at.has(step.add); extra++) {
        const free = places(d, extra).filter(p => !used.has(cellKey(p.c, p.r)));
        if (dep) {  // залежна: поруч праворуч від тієї, на яку чекає; далі впритул над чи під нею
          const p0 = at.get(step.near), away = p => {
            const right = p.c - p0.c, down = Math.abs(p.r - p0.r);
            return right === 1 ? 1.5 * down : right === 0 ? (down === 1 ? 1.7 : 4 + down) : right > 1 ? 2 + right + down : 5 - right + down;
          };
          free.sort((a, b) => away(a) - away(b));
        }
        if (free.length) put(step.add, free[0]);
      }
    } else {
      for (const id of step.finish) take(id);
      // звільнилось місце: якщо весь крайній ряд влазить усередину, він переходить туди й напрямок зменшується
      for (;;) {
        const edge = Math.max(0, ...[...at.values()].map(p => layer(d, p.c, p.r)));
        if (!edge) break;
        const outer = [...at].filter(([, p]) => layer(d, p.c, p.r) === edge).map(([id]) => id);
        const room = () => places(d, edge - 1).filter(p => !used.has(cellKey(p.c, p.r)));
        if (outer.length > room().length) break;
        for (const id of outer) {
          const p0 = take(id), far = p => Math.abs(p.c - p0.c) + Math.abs(p.r - p0.r);
          put(id, room().sort((a, b) => far(a) - far(b))[0]);
        }
      }
    }
  }
  return at;
}

/* ================= ЛІНІЇ: кожен сильний зв'язок між напрямками належить лінії одного з двох ================= */
const strong = l => l.t !== "w";
const TIP = 12;                                  // довжина вістря стрілки
const TRIES = 800;                               // скільки перестановок ліній пробуємо на одну розкладку
const STEP = 10, THICK = 6;                      // крок між паралельними лініями й стала товщина лінії

// найменший набір напрямків, чиї лінії покривають усі зв'язки; за рівності: з більшими вузлами, далі з меншими номерами.
// Напрямки, між якими зв'язків нема, рахуємо окремо. У кожній купі беремо найбільший вузол a і пробуємо обидва кінці:
// або a, або всі його сусіди. low: менше вже не вийде, бо стільки лишилось зв'язків без спільних кінців
const covers = new Map(), COVERS = 20000;
function cover(pairs) {
  const id = pairs.map(p => p.join("-")).join();
  if (covers.has(id)) return covers.get(id);
  const degree = DIRS.map(d => pairs.filter(p => p.includes(d.i)).length), near = DIRS.map(() => new Set()), list = new Set();
  for (const [a, b] of pairs) { near[a].add(b); near[b].add(a); }
  const heap = new Map();  // напрямок → купа
  for (const d of DIRS) if (degree[d.i] && !heap.has(d.i)) for (const queue = [d.i]; queue.length;) {
    const a = queue.pop();
    if (!heap.has(a)) { heap.set(a, d.i); queue.push(...near[a]); }
  }
  for (const h of new Set(heap.values())) {
    const own = [...new Map(pairs.filter(p => heap.get(p[0]) === h).map(p => [p.join(), p])).values()];
    let best = null, tries = 0;
    const go = set => {
      if (best && ++tries > COVERS) return;  // межа кроків, а не часу: в усіх вийде те саме
      const open = own.filter(([a, b]) => !set.has(a) && !set.has(b)), busy = new Set();
      let low = set.size;
      for (const [a, b] of open) if (!busy.has(a) && !busy.has(b)) { busy.add(a).add(b); low++; }
      if (best && low > best.size) return;
      if (open.length) {
        const left = new Map();
        for (const p of open) for (const i of new Set(p)) left.set(i, (left.get(i) || 0) + 1);
        const a = [...left].reduce((m, q) => q[1] > m[1] ? q : m)[0];
        go(new Set([...set, a]));
        if (!near[a].has(a)) go(new Set([...set, ...near[a]]));
        return;
      }
      const size = set.size, sum = [...set].reduce((s, i) => s + degree[i], 0), no = [...set].sort((a, b) => b - a);
      const first = () => { const i = no.findIndex((v, n) => v !== best.no[n]); return i >= 0 && no[i] < best.no[i]; };
      if (!best || size < best.size || size === best.size && (sum > best.sum || sum === best.sum && first())) best = {size, sum, no, set};
    };
    go(new Set());
    for (const i of best.set) list.add(i);
  }
  covers.set(id, DIRS.filter(d => list.has(d.i)).map(d => d.key));
  return covers.get(id);
}
// link → лінія. Нові зв'язки сідають на наявні лінії, тому старі кольори сталі
function linesOf(data, byId, home) {
  const between = (l, dirs) => strong(l) && !(l.t === "d" && dirs[0] === dirs[1]) && !dirs.some(k => DIR.get(k).apart);
  const dirs = l => [byId.get(l.a).dir, byId.get(l.b).dir], degree = new Map(DIRS.map(d => [d.key, 0]));
  const seen = data.links.filter(l => between(l, dirs(l)));
  const first = data.start.links.map(l => [l, [home.get(l.a), home.get(l.b)]]).filter(q => q[1].every(k => DIR.has(k)) && between(...q)).map(q => q[1]);  // напрямок могли прибрати вже після стартової укладки
  for (const pair of first) for (const k of pair) degree.set(k, degree.get(k) + 1);
  const lines = [...cover(first.map(pair => pair.map(k => DIR.get(k).i)))];
  const of = new Map();
  for (const l of seen) {
    let own = dirs(l).filter(k => lines.includes(k));
    if (!own.length) { own = [dirs(l)[1]]; lines.push(own[0]); }
    own.sort((a, b) => degree.get(b) - degree.get(a) || DIR.get(a).i - DIR.get(b).i);
    of.set(l, own[0]);
  }
  return {lines, of};
}

// зсуви паралельних ліній на одній вулиці: порядок списку → відступи навколо осі
function spread(list, room) {
  const step = Math.min(STEP, room / Math.max(1, list.length));
  return new Map(list.map((k, i) => [k, (i - (list.length - 1) / 2) * step]));
}
// те саме для вулиці кварталів: лінії, що їдуть різними її кінцями, ділять одну смугу
function share(list, spans, room) {
  const lane = new Map();
  for (const k of list) {
    const [lo, hi] = spans.get(k);
    lane.set(k, 1 + Math.max(-1, ...[...lane].filter(([q]) => spans.get(q)[0] < hi + 90 && lo < spans.get(q)[1] + 90).map(q => q[1])));
  }
  const most = Math.max(0, ...lane.values()), step = Math.min(STEP, room / (most + 1));
  return new Map([...lane].map(([k, n]) => [k, (n - most / 2) * step]));
}
// вулиця під рядом карток: під картками лишаємо місце на вістря стрілок, над картками на аватарки, решту ділять лінії. Відступи від середини вулиці
function lanes(list) {
  const n = list.length, hi = GY - 15, lo = Math.max(4.5, Math.min(TIP + 4.5, hi - (n - 1) * 6.3)), step = Math.min(STEP, (hi - lo) / Math.max(1, n - 1));
  return new Map(list.map((k, i) => [k, (lo + hi - GY) / 2 + (i - (n - 1) / 2) * step]));
}
// точки ламаної з почергових осей: x, y, x, y …; на краях: y початку й кінця
function corners(axes, y0, y1) {
  const out = [[axes[0], y0]];
  for (let i = 1; i < axes.length; i++) out.push(i % 2 ? [axes[i - 1], axes[i]] : [axes[i], axes[i - 1]]);
  out.push([axes[axes.length - 1], y1]);
  return tidy(out);
}
function tidy(points) {  // без нульових відрізків і точок посеред прямої
  const out = [];
  for (const p of points) {
    const n = out.length;
    if (n && Math.abs(out[n - 1][0] - p[0]) < .01 && Math.abs(out[n - 1][1] - p[1]) < .01) continue;
    if (n > 1 && (Math.abs(out[n - 2][0] - p[0]) < .01 && Math.abs(out[n - 1][0] - p[0]) < .01
      || Math.abs(out[n - 2][1] - p[1]) < .01 && Math.abs(out[n - 1][1] - p[1]) < .01)) out.pop();
    out.push(p);
  }
  return out;
}

// окремі відрізки ліній без повторів, щоб рахувати перетини й злиття
function pieces(paths) {
  const seen = new Map();
  for (const p of paths) for (let i = 1; i < p.points.length; i++) {
    const [a, b] = [p.points[i - 1], p.points[i]], v = a[0] === b[0], k = v ? 1 : 0;
    const s = {line: p.line, v, at: a[1 - k], lo: Math.min(a[k], b[k]), hi: Math.max(a[k], b[k])};
    seen.set([s.line, v, s.at, s.lo, s.hi].join(), s);
  }
  return [...seen.values()];
}
function tangle(paths) {
  const all = pieces(paths).sort((a, b) => a.at - b.at), up = all.filter(s => s.v), flat = all.filter(s => !s.v), points = new Set();
  for (const v of up) {
    let i = 0;
    for (let end = flat.length; i < end;) { const m = i + end >> 1; if (flat[m].at > v.lo) end = m; else i = m + 1; }
    for (; i < flat.length && flat[i].at < v.hi; i++) {
      const h = flat[i];
      if (v.line !== h.line && v.at > h.lo && v.at < h.hi) points.add([v.line, h.line, v.at, h.at].join());
    }
  }
  let merged = 0;
  for (const list of [up, flat]) for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length && list[j].at - list[i].at < THICK; j++) {
    const a = list[i], b = list[j];
    if (a.line !== b.line && Math.min(a.hi, b.hi) - Math.max(a.lo, b.lo) > 1) merged++;
  }
  return {crossings: points.size, merged};
}

/* ---------- виходи: де маршрути торкаються картки. Один на лінію; окремий, якщо цією лінією картка ще й чекає (in: там вістря) ---------- */
const PORT = 24;
function portsFor(ends) {  // ends: [{l, line, way}]
  const out = new Map();
  for (const {l, line, way} of ends) {
    const key = line + "," + way;
    if (!out.has(key)) out.set(key, {line, way, links: []});
    out.get(key).links.push(l);
  }
  return [...out.values()];
}
let ringMemo = null;

function layout(data, mode) {  // mode.days: архів днями (daysBlock), без нього архіви напрямків
  const byId = new Map(data.cards.map(c => [c.id, c]));
  const weight = new Map(), home = new Map(data.start.cards.map(c => [c.id, c.dir]));  // сильні зв'язки назовні, лише стартові
  for (const l of data.start.links) if (strong(l) && home.get(l.a) !== home.get(l.b))
    for (const id of [l.a, l.b]) weight.set(id, (weight.get(id) || 0) + 1);

  const town = DIRS.filter(d => !d.apart), filled = new Map(town.map(d => [d.key, fill(d, data, weight)]));
  const grown = Math.max(0, ...DIRS.filter(d => d.side === "centre").flatMap(d => [...filled.get(d.key).values()].map(p => layer(d, p.c, p.r))));
  const blocky = town.length > 0 && town.every(d => d.street !== undefined), city = blocky ? streetsFor(filled) : cityFor(grown), pos = new Map(), areas = [];
  for (const d of town) {
    const box = city.box.get(d.key), cells = filled.get(d.key), mine = new Map();
    for (const [id, p] of cells) {
      const q = {x: box.ox + p.c * SX, y: box.oy + p.r * SY, r: p.r};
      mine.set(id, q); pos.set(id, q);
    }
    // напрямок росте лише назовні: в'їзд і вулиці кільця не міняються
    const all = [...mine.values()], west = d.spine === "west";
    const x0 = west ? box.x : Math.min(box.x, ...all.map(p => p.x - PAD)), x1 = west ? Math.max(box.x + box.w, ...all.map(p => p.x + W + PAD)) : box.x + box.w;
    const more = blocky && !(d.ideas || []).length ? 0 : LIST, above = blocky && d.side === "top";  // квартали: смуга пунктів, лише коли вони є, і завжди з боку, куди площа росте
    const y0 = Math.min(box.y, ...all.map(p => p.y - TITLE - (above ? more : 0))), y1 = Math.max(box.y + box.h, ...all.map(p => p.y + SY + (above ? 0 : more) + 6));
    const rect = {x: x0, y: y0, w: x1 - x0, h: y1 - y0};
    const inner = {x: west ? x0 + SPINE : x0 + PAD, w: rect.w - SPINE - PAD};
    const left = above ? x0 + PAD : inner.x;  // під назвою верхньої площі вулиці нема, тож назві вся ширина
    areas.push({dir: d, box, cells, pos: mine, rect,
      label: {x: left, y: y0, w: d.side === "bottom" ? inner.w : x1 - 12 - left, h: TITLE - 18}, list: {x: inner.x, y: above ? y0 + TITLE - 12 : y1 - 6 - more, w: inner.w, h: more}});
  }
  // архіви одразу за напрямками, назовні. Доросте напрямок, відступають усі архіви з того боку. Доросте архів, напрямки стоять
  const edge = {top: Math.min(0, ...areas.map(a => a.rect.y)), left: Math.min(0, ...areas.map(a => a.rect.x)),
    bottom: Math.max(city.height, ...areas.map(a => a.rect.y + a.rect.h)), right: Math.max(city.width, ...areas.map(a => a.rect.x + a.rect.w))};
  const recs = new Map(), files = {x: edge.left - ARCH_GAP, y: edge.top, w: 0};  // files: квартали, архіви ліворуч стовпчиками, від міста назовні
  const shownSlips = (data.inbox || []).slice(0, SLIPS_MAX), slipRows = Math.min(SLIPS, shownSlips.length);
  const trayHigh = HEAD.across + (slipRows ? slipRows * (REC_H + REC_GAP) : 74), under = data.inbox ? edge.top + trayHigh + GAP : edge.top;  // квартали: нерозібрані згори, архіви під ними
  files.y = under;
  for (const area of areas) {
    const {dir: d, box} = area, own = mode && mode.days ? [] : texted(data).filter(r => r.dir === d.key), n = own.length;
    if (!n) { area.arch = null; continue; }
    const across = !blocky && (d.side === "top" || d.side === "bottom"), west = blocky || d.side === "left" || d.side === "centre" && !d.place, tall = TALL[blocky ? "left" : d.side], head = across ? HEAD.across : HEAD.side;
    const cols = across ? Math.floor((box.w - REC_GAP) / 264) : Math.ceil(n / tall), rows = across ? Math.ceil(n / cols) : Math.min(n, tall);
    const wide = across ? (box.w - REC_GAP) / cols - REC_GAP : SIDE_W - 2 * REC_GAP;
    const arch = {beside: !across, w: across ? box.w : cols * (wide + REC_GAP) + REC_GAP, h: head + rows * (REC_H + REC_GAP)};
    arch.x = across ? box.x : west ? edge.left - ARCH_GAP - arch.w : edge.right + ARCH_GAP;
    arch.y = d.side === "top" ? edge.top - ARCH_GAP - arch.h : d.side === "bottom" ? edge.bottom + ARCH_GAP : d.side === "centre" ? box.y - GAP - arch.h : box.y;
    if (blocky) {
      if (files.y > under && files.y + arch.h > edge.bottom) { files.x -= files.w + GAP; files.y = under; files.w = 0; }
      arch.x = files.x - arch.w; arch.y = files.y;
      files.y += arch.h + GAP; files.w = Math.max(files.w, arch.w);
    }
    // згори й знизу читають рядками, збоку колонками; перша колонка ближча до міста
    own.forEach((r, i) => {
      const c = across ? i % cols : Math.floor(i / rows), row = across ? Math.floor(i / cols) : i % rows;
      recs.set(r.id, {x: arch.x + REC_GAP + (west && !across ? cols - 1 - c : c) * (wide + REC_GAP), y: arch.y + head + row * (REC_H + REC_GAP), w: wide, h: REC_H});
    });
    area.arch = arch;
  }
  const aside = apartAreas(data, Math.max(edge.right, 0) + APART, edge.top, edge.bottom - edge.top);
  for (const a of aside) { areas.push(a); for (const [id, p] of a.pos) pos.set(id, p); }
  const areaOf = new Map(areas.map(a => [a.dir.key, a]));
  // нерозібрані звіти (data.inbox null: рамки нема зовсім): рамка внизу ліворуч, під архівом лівого напрямку; росте назовні
  const slips = new Map(), cols = Math.max(1, Math.ceil(shownSlips.length / SLIPS));
  const wide = SIDE_W - 2 * REC_GAP, tray = {w: cols * (wide + REC_GAP) + REC_GAP, h: trayHigh};
  const above = areas.find(a => a.dir.side === "left" && a.arch);
  tray.x = edge.left - ARCH_GAP - tray.w;
  tray.y = blocky ? edge.top : Math.max(city.height - DH, above ? above.arch.y + above.arch.h + GAP : 0);
  shownSlips.forEach((r, i) => slips.set(r.id, {x: tray.x + REC_GAP + (cols - 1 - Math.floor(i / SLIPS)) * (wide + REC_GAP), y: tray.y + HEAD.across + i % SLIPS * (REC_H + REC_GAP), w: wide, h: REC_H}));

  /* ---- які лінії куди заходять ---- */
  const {lines, of} = linesOf(data, byId, home);
  const active = data.links.filter(l => pos.has(l.a) && pos.has(l.b));
  const shown = active.filter(l => of.has(l));
  const ends = new Map(), ports = new Map();   // картка → [{line, way, links, x}]
  for (const l of shown) for (const [id, way] of [[l.a, l.t === "d" ? "in" : ""], [l.b, ""]]) {
    if (!ends.has(id)) ends.set(id, []);
    ends.get(id).push({l, line: of.get(l), way});
  }
  for (const [id, list] of ends) ports.set(id, portsFor(list));
  // виходи картки, посередині її низу: чия лінія йде вулицею ближче до картки, та ближче до головної вулиці (тоді лінії не перетинаються)
  const seat = rank => {
    for (const [id, list] of ports) {
      const p = pos.get(id), west = areaOf.get(byId.get(id).dir).dir.spine === "west";
      list.sort((a, b) => (west ? 1 : -1) * (rank(id, a.line) - rank(id, b.line)) || (a.way < b.way ? -1 : 1));
      list.forEach((q, i) => q.x = p.x + W / 2 + (i - (list.length - 1) / 2) * PORT);
    }
  };
  seat((id, line) => lines.indexOf(line));

  // порядок паралельних ліній на кожній вулиці: спершу за тим, хто раніше звертає, далі доведення перестановками
  const order = {ring: [...lines]}, reach = new Map(), spans = new Map();
  // квартали: у кожної вулиці й проспекту свій порядок ліній; spans: від якої точки до якої лінія ними їде
  if (blocky) for (const l of shown) {
    const [A, B] = [byId.get(l.a).dir, byId.get(l.b).dir];
    if (A === B) continue;
    const way = trip(A, B, city), line = of.get(l);
    way.forEach((ax, i) => {
      const from = i ? city.axis[way[i - 1]] : city.gate.get(A).at, to = i < way.length - 1 ? city.axis[way[i + 1]] : city.gate.get(B).at;
      if (!spans.has(ax)) spans.set(ax, new Map());
      const [lo, hi] = spans.get(ax).get(line) || [Infinity, -Infinity];
      spans.get(ax).set(line, [Math.min(lo, from, to), Math.max(hi, from, to)]);
    });
  }
  const trunk = blocky ? [...spans.keys()].map(ax => "@" + ax) : ["ring"];
  for (const [ax, m] of spans) order["@" + ax] = lines.filter(k => m.has(k));
  const note = (k, line, v) => {
    if (!reach.has(k)) reach.set(k, new Map());
    reach.get(k).set(line, Math.max(reach.get(k).get(line) || 0, v));
  };
  for (const [id, list] of ports) {
    const a = areaOf.get(byId.get(id).dir), p = pos.get(id);
    for (const q of list) {
      note(a.dir.key + "/" + p.r, q.line, Math.abs(q.x - a.box.spine));
      note(a.dir.key, q.line, toGate(a.dir, a.dir.spine === "west" ? 0 : a.dir.cols - 1, p.r));
      if (vertical(city.gate.get(a.dir.key).axis)) note(a.dir.key + "/gate", q.line, 1);
    }
  }
  for (const [k, m] of reach) order[k] = [...m].sort((a, b) => a[1] - b[1] || lines.indexOf(a[0]) - lines.indexOf(b[0])).map(x => x[0]);

  // колія до архіву виходить із напрямку одразу назовні; лише двоє посередині їдуть кільцем, і там у них своя крайня смуга "~"
  const off = {};
  const measure = () => {
    if (blocky) for (const [ax, m] of spans) off["@" + ax] = share(order["@" + ax], m, WAY - 30);
    else off.ring = spread([...order.ring, "~"], AVE - 30);
    for (const a of areas) {
      const k = a.dir.key;
      off[k] = spread(order[k] || [], SPINE - 4);
      off[k + "/gate"] = spread([...(order[k + "/gate"] || []), ...(a.dir.side === "centre" ? ["~"] : [])], SPINE - 4);
      for (const r of new Set([...a.pos.values()].map(p => p.r))) off[k + "/" + r] = lanes(order[k + "/" + r] || []);
    }
  };
  // осі вулиць зі зсувом лінії (line null: по середині вулиці)
  const shift = (k, line) => line ? off[k].get(line) : 0;
  const ring = (ax, line) => blocky ? city.axis[ax] + shift("@" + ax, line) : city.axis[ax] + (ax === "top" || ax === "west" ? 1 : -1) * shift("ring", line);
  const spineX = (a, line) => a.box.spine + (a.dir.spine === "west" ? -1 : 1) * shift(a.dir.key, line);
  const streetY = (a, r, line) => a.box.oy + (r + 1) * SY - GY / 2 + shift(a.dir.key + "/" + r, line);
  const half = (id, l, line) => {  // від картки до кільця
    const a = areaOf.get(byId.get(id).dir), p = pos.get(id), g = city.gate.get(a.dir.key);
    const out = [line ? ports.get(id).find(q => q.links.includes(l)).x : p.x + W / 2, streetY(a, p.r, line), spineX(a, line)];
    if (vertical(g.axis)) out.push(g.at + shift(a.dir.key + "/gate", line));
    return out;
  };
  const route = (l, line) => {
    const A = byId.get(l.a).dir, B = byId.get(l.b).dir, p = pos.get(l.a), q = pos.get(l.b), a = half(l.a, l, line), b = half(l.b, l, line);
    let axes;
    if (A === B) axes = p.r === q.r ? [a[0], a[1], b[0]] : [a[0], a[1], a[2], b[1], b[0]];
    else axes = [...a, ...trip(A, B, blocky && city).map(ax => ring(ax, line)), ...b.reverse()];
    return corners(axes, p.y + H, q.y + H);
  };
  const paths = () => shown.map(l => ({l, line: of.get(l), points: route(l, of.get(l))}));
  const toArch = a => {  // колія до архіву, від краю напрямку
    const {side} = a.dir, r = a.rect, b = a.arch, x = a.box.spine, y = a.box.y + 44;
    if (side === "top") return [[x, r.y], [x, b.y + b.h]];
    if (side === "bottom") return [[x, r.y + r.h], [x, b.y]];
    if (side === "left") return [[r.x, y], [b.x + b.w, y]];
    if (side === "right") return [[r.x + r.w, y], [b.x, y]];
    const {axis, at} = city.gate.get(a.dir.key), out = axis === "west" ? -1 : 1, gy = at + shift(a.dir.key + "/gate", "~"), rx = ring(axis, "~"), ry = ring("top", "~");
    const end = out < 0 ? b.x + b.w : b.x, turn = end - out * ARCH_GAP / 2, ey = b.y + b.h - 30;
    return tidy([[out < 0 ? r.x : r.x + r.w, gy], [rx, gy], [rx, ry], [turn, ry], [turn, ey], [end, ey]]);
  };

  const score = () => { measure(); const t = tangle(paths()); return t.crossings + 50 * t.merged; };
  let left = Math.min(TRIES, Math.ceil(TRIES * 100 / Math.max(1, shown.length)));  // спроб, а не часу: в усіх вийде те саме
  const improve = keys => {
    let best = score();
    for (let again = true; again && left > 0;) {
      again = false;
      for (const k of keys) for (let i = 0; i < order[k].length; i++) for (let j = i + 1; j < order[k].length; j++) {
        if (--left < 0) return;
        const o = order[k];
        [o[i], o[j]] = [o[j], o[i]];
        const s = score();
        if (s < best) { best = s; again = true; } else [o[i], o[j]] = [o[j], o[i]];
      }
    }
  };
  // порядок на кільці вибираємо один раз, зі стартових даних: далі лінії кільця не міняються місцями
  if (!ringMemo && !data.seed) {
    const cards = data.start.cards.filter(c => DIR.has(c.dir)), ids = new Set(cards.map(c => c.id));
    layout({...data, seed: true, log: [], cards, links: data.start.links.filter(l => ids.has(l.a) && ids.has(l.b))});
  }
  if (ringMemo) for (const k of trunk) {
    const had = (ringMemo[k] || []).filter(line => !blocky || order[k].includes(line));
    order[k] = [...had, ...order[k].filter(line => !had.includes(line))];
  }
  const keys = Object.keys(order).filter(k => trunk.includes(k) ? !ringMemo : k !== "ring");
  improve(keys);
  seat((id, line) => order[byId.get(id).dir + "/" + pos.get(id).r].indexOf(line));
  improve(keys);
  if (!ringMemo) ringMemo = Object.fromEntries(trunk.map(k => [k, [...order[k]]]));
  measure();

  const arrows = active.filter(l => l.t === "d" && byId.get(l.a).dir === byId.get(l.b).dir)
    .map(l => ({l, points: arrowPath(pos.get(l.b), pos.get(l.a))}));
  // над карткою проходить стрілка: аватарка сідає нижче, на саму картку
  const low = new Set([...pos].filter(([, p]) => arrows.some(({points: q}) => q.some((b, i) => i && enters(q[i - 1], b, 1.5, faceAt(p, false))))).map(([id]) => id));
  const heads = [];  // вістря: там, де лінія заходить у картку, що чекає
  for (const [id, list] of ports) for (const q of list) if (q.way === "in") heads.push({id, x: q.x, y: pos.get(id).y + H, line: q.line, links: q.links});
  const drawn = paths(), aloof = id => DIR.get(byId.get(id).dir).apart, centre = id => [pos.get(id).x + W / 2, pos.get(id).y + H / 2];
  // рамки лише в кварталах: у кільці архіви стоять довкола міста, одним прямокутником їх не обвести
  const out = {city, pos, areas, lines: order.ring, of, ports, heads, low, paths: drawn, arrows,
    middle: l => aloof(l.a) || aloof(l.b) ? [centre(l.a), centre(l.b)] : route(l, null),  // middle: слабкі, серединою вулиць
    rails: areas.filter(a => a.arch && !blocky).map(a => ({dir: a.dir.key, points: toArch(a)})), recs, inbox: data.inbox ? {rect: tray, slips} : null, grown, data};
  // дні ліворуч від міста (під нерозібраними в кварталах, лівіше за них у кільці). redays: інші дні розгорнуті, місто не рухається
  out.redays = o => {
    const days = o ? daysBlock(data, o, data.inbox && !blocky ? tray.x - GAP : edge.left - ARCH_GAP, blocky ? under : edge.top) : null;
    out.days = days;
    out.zones = blocky ? framed([
      ["files", cover_([...areas.filter(a => a.arch).map(a => a.arch), ...(data.inbox ? [tray] : []), ...(days ? [days.rect] : [])])],
      ["town", cover_([...areas.filter(a => !a.dir.apart).map(a => a.rect), ...drawn.flatMap(p => p.points.map(([x, y]) => ({x, y, w: 0, h: 0})))])],
      ...[...new Set(aside.map(a => blockOf(a.dir)))].map(b => [b, cover_(aside.filter(a => blockOf(a.dir) === b).map(a => a.rect))]),
    ]) : [];
  };
  out.redays(mode && mode.days);
  return out;
}

// стрілка ланцюжка: з правого краю в лівий край наступної; просто над чи під: навпростець
function arrowPath(p, q) {
  if (p.x === q.x && Math.abs(p.y - q.y) === SY) return q.y > p.y ? [[p.x + 11, p.y + H], [p.x + 11, q.y]] : [[p.x + 11, p.y], [p.x + 11, q.y + H]];
  const from = [p.x + W, p.y + H / 2], to = [q.x, q.y + H / 2];
  const g1 = from[0] + GX / 2, g2 = to[0] - GX / 2;
  if (Math.abs(g1 - g2) < 1) return tidy([from, [g1, from[1]], [g1, to[1]], to]);
  const lane = q.y - 6;
  return tidy([from, [g1, from[1]], [g1, lane], [g2, lane], [g2, to[1]], to]);
}

const hit = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
// чи заходить прямий відрізок завширшки 2·half всередину прямокутника
function enters(a, b, half, r) {
  const hx = a[1] === b[1] ? 0 : half, hy = a[1] === b[1] ? half : 0;
  return Math.min(a[0], b[0]) - hx < r.x + r.w - 0.5 && Math.max(a[0], b[0]) + hx > r.x + 0.5
    && Math.min(a[1], b[1]) - hy < r.y + r.h - 0.5 && Math.max(a[1], b[1]) + hy > r.y + 0.5;
}

// Новий склад напрямків чи інша стартова укладка: усе рахуємо заново. Повертає, чи так і сталося
let builtFor = "";
function use(dirs, start) {
  const key = JSON.stringify([dirs.map(d => ({...d, ideas: null})), start]), fresh = key !== builtFor;
  DIRS.splice(0, DIRS.length, ...dirs.map((d, i) => ({...d, i})));
  DIR.clear();
  for (const d of DIRS) DIR.set(d.key, d);
  if (fresh) {
    builtFor = key;
    ringMemo = null;
    for (const memo of [cities, trips, packed, covers]) memo.clear();
  }
  return fresh;
}
return {DIRS, DIR, use, layout, dayKey, texted, chains, strong, tangle, enters, hit, faceAt, cellKey, W, H, AVE, TIP, THICK, REC_H, SIDE_W, HEAD, BAND, RING_R, TEXT_X, STRIP_ROW};
})();
if (typeof module !== "undefined") module.exports = BoardMap;
