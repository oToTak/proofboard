"use strict";
/* Розкладка дошки: де стоять площі напрямків, картки, архіви й лінії між ними. Чиста функція від даних (README.md, «Формат»):
   без сторінки, випадковості й запитів, тому ті самі дані дають ті самі місця на всіх екранах. Малює board.js. */
const BoardMap = (() => {
const DIRS = [], DIR = new Map();                // напрямки з даних; i: котрий за порядком

/* ================= МІСТО: напрямки й кільце вулиць. Бік, місце в ряду й ширина кожного напрямку приходять у даних.
   Від карток не залежить; єдиний виняток: коли двоє посередині переповнюються вниз, нижня половина міста відступає на ряд ================= */
const W = 168, H = 92, GX = 32, GY = 45;         // картка; GX: тут стрілки ланцюжків; GY: вулиця під кожним рядом
const PAD = 24, SPINE = 60, TITLE = 84, LIST = 108; // SPINE: смуга головної вулиці; TITLE: смуга назви, вона вміщує назву й здалеку; LIST: «Ще не задачі»
const ROWS = 3, AVE = 104, GAP = 36;             // рядів у напрямку, місце під вулицю кільця, проміжок між сусідами
const SX = W + GX, SY = H + GY;
const DH = TITLE + ROWS * SY + LIST + 6;
const faceAt = (p, low) => ({x: p.x + W - 30, y: p.y + (low ? 0 : -10), w: 38, h: 38});  // аватарка над правим верхнім кутом картки
// архів напрямку: рамка з його боку міста, у ній картки записів
const REC_H = 136, REC_GAP = 14, ARCH_GAP = 56, SIDE_W = 340;     // ARCH_GAP: від напрямку до архіву; SIDE_W: колонка архіву ліворуч і праворуч
const HEAD = {across: 56, side: 92};                               // смуга назви архіву: згори й знизу один рядок, збоку два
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
const rowOf = side => DIRS.filter(d => d.side === side).sort((a, b) => a.place - b.place).map(d => d.key);
function cityFor(rows) {  // rows: на скільки рядів виріс центр
  if (cities.has(rows)) return cities.get(rows);
  const box = new Map(), drop = rows * SY;
  const set = (key, x, y, more = 0) => {
    const d = DIR.get(key), w = widthOf(d), west = d.spine === "west";
    box.set(key, {key, x, y, w, h: DH + more, ox: x + (west ? SPINE : PAD), oy: y + TITLE, spine: west ? x + SPINE / 2 : x + w - SPINE / 2});
    return w;
  };
  // поки місту потрібні обидва боки й двоє посередині; менше напрямків навчимо пізніше
  if (["left", "right"].some(s => rowOf(s).length !== 1) || rowOf("centre").length !== 2 || !rowOf("top").length)
    throw new Error("Місту потрібні напрямки: один ліворуч, один праворуч, двоє посередині й хоч один згори.");
  const row = (keys, y) => { let x = 0; for (const k of keys) x += set(k, x, y) + GAP; return x - GAP; };
  const width = row(rowOf("top"), 0), midY = DH + AVE, lowY = 2 * (DH + AVE) + drop;
  const [left] = rowOf("left"), [right] = rowOf("right"), [inWest, inEast] = rowOf("centre");
  row(rowOf("bottom"), lowY);
  set(left, 0, midY);
  set(right, width - widthOf(DIR.get(right)), midY);
  const axis = {top: DH + AVE / 2, low: lowY - AVE / 2, west: widthOf(DIR.get(left)) + AVE / 2, east: width - widthOf(DIR.get(right)) - AVE / 2};
  set(inWest, axis.west + AVE / 2, midY, drop);
  set(inEast, axis.east - AVE / 2 - widthOf(DIR.get(inEast)), midY, drop);
  // в'їзд: на якій вулиці кільця й де саме
  const gate = new Map();
  for (const b of box.values()) {
    const side = DIR.get(b.key).side;
    gate.set(b.key, side === "top" ? {axis: "top", at: b.spine} : side === "bottom" ? {axis: "low", at: b.spine}
      : {axis: side === "right" || b.key === inEast ? "east" : "west", at: b.oy + H / 2 + (side === "centre" ? 0 : SY)});
  }
  const city = {box, axis, gate, width, height: lowY + DH};
  cities.set(rows, city);
  return city;
}

// якими вулицями кільця їхати між двома напрямками: коротшим боком. Залежить лише від самих напрямків
const ROUND = ["top", "east", "low", "west"];
const trips = new Map();
function trip(from, to) {
  if (DIR.get(from).i > DIR.get(to).i) return [...trip(to, from)].reverse();
  const id = from + " " + to;
  if (trips.has(id)) return trips.get(id);
  const {gate, axis} = cityFor(0), a = gate.get(from), b = gate.get(to);
  let best = null;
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
  return Math.max(0, r - ROWS + 1);
}
// шлях від картки вулицями до в'їзду
function toGate(d, c, r) {
  const along = fromSpine(d, c) * SX + W / 2;
  const down = d.side === "top" ? (ROWS - 1 - r) * SY : d.side === "bottom" ? r * SY : Math.abs(r - (d.side === "centre" ? 0 : 1)) * SY;
  return along + down;
}
// усі місця, від найзручніших; extra: скільки шарів назовні дозволено
function places(d, extra) {
  const out = [];
  const c0 = d.side === "left" ? -extra : 0, c1 = d.cols - 1 + (d.side === "right" ? extra : 0);
  const r0 = d.side === "top" ? -extra : 0, r1 = ROWS - 1 + (d.side === "bottom" || d.side === "centre" ? extra : 0);
  const sideways = d.side === "left" || d.side === "right";
  for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
    const u = fromSpine(d, c), v = d.side === "top" ? ROWS - 1 - r : r;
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
  const all = blocks(cards, links, d.cols), multi = all.filter(b => b.length > 1), single = all.filter(b => b.length === 1).map(b => b[0].id);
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
const STEP = 10, THICK = 6;                      // крок між паралельними лініями й стала товщина лінії

// найменший набір напрямків, чиї лінії покривають усі зв'язки (перебір), за рівності: з більшими вузлами
const covers = new Map();
function cover(pairs) {
  const id = pairs.map(p => p.join("-")).join();
  if (covers.has(id)) return covers.get(id);
  const degree = DIRS.map(d => pairs.filter(p => p.includes(d.i)).length);
  let best = null;
  for (let set = 0; set < 1 << DIRS.length; set++) {
    if (!pairs.every(([a, b]) => set >> a & 1 || set >> b & 1)) continue;
    const inside = DIRS.filter(d => set >> d.i & 1), size = inside.length, sum = inside.reduce((s, d) => s + degree[d.i], 0);
    if (!best || size < best.size || size === best.size && sum > best.sum) best = {size, sum, list: inside.map(d => d.key)};
  }
  covers.set(id, best.list);
  return best.list;
}
// link → лінія. Нові зв'язки сідають на наявні лінії, тому старі кольори сталі
function linesOf(data, byId, home) {
  const between = (l, dirs) => strong(l) && !(l.t === "d" && dirs[0] === dirs[1]);
  const dirs = l => [byId.get(l.a).dir, byId.get(l.b).dir], degree = new Map(DIRS.map(d => [d.key, 0]));
  const seen = data.links.filter(l => between(l, dirs(l)));
  const first = data.start.links.map(l => [l, [home.get(l.a), home.get(l.b)]]).filter(q => between(...q)).map(q => q[1])
    .filter(pair => pair.every(k => DIR.has(k)));  // напрямок могли прибрати вже після стартової укладки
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
  const all = pieces(paths), up = all.filter(s => s.v), flat = all.filter(s => !s.v), points = new Set();
  for (const v of up) for (const h of flat)
    if (v.line !== h.line && v.at > h.lo && v.at < h.hi && h.at > v.lo && h.at < v.hi) points.add([v.line, h.line, v.at, h.at].join());
  let merged = 0;
  for (const list of [up, flat]) for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
    const a = list[i], b = list[j];
    if (a.line !== b.line && Math.abs(a.at - b.at) < THICK && Math.min(a.hi, b.hi) - Math.max(a.lo, b.lo) > 1) merged++;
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

function layout(data) {
  const byId = new Map(data.cards.map(c => [c.id, c]));
  const weight = new Map(), home = new Map(data.start.cards.map(c => [c.id, c.dir]));  // сильні зв'язки назовні, лише стартові
  for (const l of data.start.links) if (strong(l) && home.get(l.a) !== home.get(l.b))
    for (const id of [l.a, l.b]) weight.set(id, (weight.get(id) || 0) + 1);

  const filled = new Map(DIRS.map(d => [d.key, fill(d, data, weight)]));
  const grown = Math.max(0, ...rowOf("centre").flatMap(k => [...filled.get(k).values()].map(p => layer(DIR.get(k), p.c, p.r))));
  const city = cityFor(grown), pos = new Map(), areas = [];
  for (const d of DIRS) {
    const box = city.box.get(d.key), cells = filled.get(d.key), mine = new Map();
    for (const [id, p] of cells) {
      const q = {x: box.ox + p.c * SX, y: box.oy + p.r * SY, r: p.r};
      mine.set(id, q); pos.set(id, q);
    }
    // напрямок росте лише назовні: в'їзд і вулиці кільця не міняються
    const all = [...mine.values()], west = d.spine === "west";
    const x0 = west ? box.x : Math.min(box.x, ...all.map(p => p.x - PAD)), x1 = west ? Math.max(box.x + box.w, ...all.map(p => p.x + W + PAD)) : box.x + box.w;
    const y0 = Math.min(box.y, ...all.map(p => p.y - TITLE)), y1 = Math.max(box.y + box.h, ...all.map(p => p.y + SY + LIST + 6));
    const rect = {x: x0, y: y0, w: x1 - x0, h: y1 - y0};
    const inner = {x: west ? x0 + SPINE : x0 + PAD, w: rect.w - SPINE - PAD};
    areas.push({dir: d, box, cells, pos: mine, rect,
      label: {x: inner.x, y: y0, w: d.side === "bottom" ? inner.w : x1 - 12 - inner.x, h: TITLE - 18}, list: {x: inner.x, y: y1 - 6 - LIST, w: inner.w, h: LIST}});
  }
  // архіви одразу за напрямками, назовні. Доросте напрямок, відступають усі архіви з того боку. Доросте архів, напрямки стоять
  const edge = {top: Math.min(0, ...areas.map(a => a.rect.y)), left: Math.min(0, ...areas.map(a => a.rect.x)),
    bottom: Math.max(city.height, ...areas.map(a => a.rect.y + a.rect.h)), right: Math.max(city.width, ...areas.map(a => a.rect.x + a.rect.w))};
  const recs = new Map(), middle = rowOf("centre");
  for (const area of areas) {
    const {dir: d, box} = area, own = texted(data).filter(r => r.dir === d.key), n = own.length;
    if (!n) { area.arch = null; continue; }
    const across = d.side === "top" || d.side === "bottom", west = d.side === "left" || d.key === middle[0], head = across ? HEAD.across : HEAD.side;
    const cols = across ? Math.floor((box.w - REC_GAP) / 264) : Math.ceil(n / TALL[d.side]), rows = across ? Math.ceil(n / cols) : Math.min(n, TALL[d.side]);
    const wide = across ? (box.w - REC_GAP) / cols - REC_GAP : SIDE_W - 2 * REC_GAP;
    const arch = {w: across ? box.w : cols * (wide + REC_GAP) + REC_GAP, h: head + rows * (REC_H + REC_GAP)};
    arch.x = across ? box.x : west ? edge.left - ARCH_GAP - arch.w : edge.right + ARCH_GAP;
    arch.y = d.side === "top" ? edge.top - ARCH_GAP - arch.h : d.side === "bottom" ? edge.bottom + ARCH_GAP : d.side === "centre" ? box.y - GAP - arch.h : box.y;
    // згори й знизу читають рядками, збоку колонками; перша колонка ближча до міста
    own.forEach((r, i) => {
      const c = across ? i % cols : Math.floor(i / rows), row = across ? Math.floor(i / cols) : i % rows;
      recs.set(r.id, {x: arch.x + REC_GAP + (west && !across ? cols - 1 - c : c) * (wide + REC_GAP), y: arch.y + head + row * (REC_H + REC_GAP), w: wide, h: REC_H});
    });
    area.arch = arch;
  }
  const areaOf = new Map(areas.map(a => [a.dir.key, a]));
  // нерозібрані звіти (data.inbox null: рамки нема зовсім): рамка внизу ліворуч, під архівом лівого напрямку; росте назовні
  const slips = new Map(), shownSlips = (data.inbox || []).slice(0, SLIPS_MAX), rows = Math.min(SLIPS, shownSlips.length), cols = Math.max(1, Math.ceil(shownSlips.length / SLIPS));
  const wide = SIDE_W - 2 * REC_GAP, tray = {w: cols * (wide + REC_GAP) + REC_GAP, h: HEAD.across + (rows ? rows * (REC_H + REC_GAP) : 74)};
  const above = areaOf.get(rowOf("left")[0]);
  tray.x = edge.left - ARCH_GAP - tray.w;
  tray.y = Math.max(city.height - DH, above.arch ? above.arch.y + above.arch.h + GAP : 0);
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
  const order = {ring: [...lines]}, reach = new Map();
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
    off.ring = spread([...order.ring, "~"], AVE - 30);
    for (const a of areas) {
      const k = a.dir.key;
      off[k] = spread(order[k] || [], SPINE - 4);
      off[k + "/gate"] = spread([...(order[k + "/gate"] || []), ...(a.dir.side === "centre" ? ["~"] : [])], SPINE - 4);
      for (const r of new Set([...a.pos.values()].map(p => p.r))) off[k + "/" + r] = lanes(order[k + "/" + r] || []);
    }
  };
  // осі вулиць зі зсувом лінії (line null: по середині вулиці)
  const shift = (k, line) => line ? off[k].get(line) : 0;
  const ring = (ax, line) => city.axis[ax] + (ax === "top" || ax === "west" ? 1 : -1) * shift("ring", line);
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
    else axes = [...a, ...trip(A, B).map(ax => ring(ax, line)), ...b.reverse()];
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
  const improve = keys => {
    let best = score();
    for (let again = true; again;) {
      again = false;
      for (const k of keys) for (let i = 0; i < order[k].length; i++) for (let j = i + 1; j < order[k].length; j++) {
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
  if (ringMemo) order.ring = [...ringMemo, ...lines.filter(k => !ringMemo.includes(k))];
  const keys = Object.keys(order).filter(k => k !== "ring" || !ringMemo);
  improve(keys);
  seat((id, line) => order[byId.get(id).dir + "/" + pos.get(id).r].indexOf(line));
  improve(keys);
  if (!ringMemo) ringMemo = [...order.ring];
  measure();

  const arrows = active.filter(l => l.t === "d" && byId.get(l.a).dir === byId.get(l.b).dir)
    .map(l => ({l, points: arrowPath(pos.get(l.b), pos.get(l.a))}));
  // над карткою проходить стрілка: аватарка сідає нижче, на саму картку
  const low = new Set([...pos].filter(([, p]) => arrows.some(({points: q}) => q.some((b, i) => i && enters(q[i - 1], b, 1.5, faceAt(p, false))))).map(([id]) => id));
  const heads = [];  // вістря: там, де лінія заходить у картку, що чекає
  for (const [id, list] of ports) for (const q of list) if (q.way === "in") heads.push({id, x: q.x, y: pos.get(id).y + H, line: q.line, links: q.links});
  return {city, pos, areas, lines: order.ring, of, ports, heads, low, paths: paths(), arrows, middle: l => route(l, null),  // middle: слабкі, серединою вулиць
    rails: areas.filter(a => a.arch).map(a => ({dir: a.dir.key, points: toArch(a)})), recs, inbox: data.inbox ? {rect: tray, slips} : null, grown, data};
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
return {DIRS, DIR, use, layout, texted, chains, strong, tangle, enters, hit, faceAt, cellKey, W, H, AVE, TIP, THICK, REC_H, SIDE_W, HEAD};
})();
if (typeof module !== "undefined") module.exports = BoardMap;
