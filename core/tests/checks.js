// Перевірки розкладки: look.mjs підставляє цей файл у сторінку з дошкою. Усе має бути 0, крім crossings (перетини різних
// ліній: їх буває кілька десятків, але менше краще).
function overlaps(lay) {
  const cards = [...lay.pos.values()].map(p => ({x: p.x, y: p.y, w: W, h: H}));
  const lists = lay.areas.map(a => a.list), labels = lay.areas.map(a => a.label);
  const pairs = list => { let n = 0; for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) if (hit(list[i], list[j])) n++; return n; };
  const outside = lay.areas.reduce((n, a) => n + [...a.pos.values()].filter(p =>
    p.x < a.rect.x || p.y < a.rect.y || p.x + W > a.rect.x + a.rect.w || p.y + H > a.rect.y + a.rect.h).length, 0);
  // записи: одне на одному, поза рамкою свого архіву чи на її назві
  const notes = [...lay.recs.values()], astray = lay.areas.reduce((n, a) => n + texted(lay.data).filter(r => r.dir === a.dir.key).filter(r => {
    const q = lay.recs.get(r.id), b = a.arch; return q.x < b.x || q.x + q.w > b.x + b.w || q.y < b.y + 40 || q.y + q.h > b.y + b.h; }).length, 0);
  return {cards: pairs(cards.concat(lists, labels, notes)), astray, districts: pairs([...(lay.inbox ? [lay.inbox.rect] : []), ...lay.areas.flatMap(a => a.arch ? [a.rect, a.arch] : [a.rect])]), outside};
}
function collisions(lay) {
  const cards = [...lay.pos.values()].map(p => ({x: p.x, y: p.y, w: W, h: H}));
  const solid = cards.concat(lay.areas.map(a => a.list), lay.areas.map(a => a.label), lay.areas.flatMap(a => a.arch ? [a.arch] : []));
  const out = {lineSolid: 0, arrowSolid: 0, archSolid: 0, foreign: 0, slant: 0, loose: 0, tipCard: 0, tipLine: 0, tipArrow: 0, tipTip: 0, portOut: 0, faceLine: 0, faceTip: 0, faceCard: 0, faceArrow: 0};
  const each = (points, half, rects) => {
    let n = 0;
    for (let i = 1; i < points.length; i++) {
      if (points[i][0] !== points[i - 1][0] && points[i][1] !== points[i - 1][1]) out.slant++;
      n += rects.filter(r => enters(points[i - 1], points[i], half, r)).length;
    }
    return n;
  };
  const byId = new Map(lay.data.cards.map(c => [c.id, c])), dirOf = id => byId.get(id).dir;
  const others = (...own) => lay.areas.filter(a => !own.includes(a.dir.key)).map(a => a.rect);
  const ends = (points, id) => [points[0], points[points.length - 1]].some(e => {
    const p = lay.pos.get(id); return Math.abs(e[1] - p.y - H) < .1 && e[0] > p.x && e[0] < p.x + W; });
  for (const p of lay.paths) {
    out.lineSolid += each(p.points, THICK / 2, solid);
    out.foreign += each(p.points, THICK / 2, others(dirOf(p.l.a), dirOf(p.l.b)));
    if (!ends(p.points, p.l.a) || !ends(p.points, p.l.b)) out.loose++;  // маршрут не доходить до картки
  }
  for (const a of lay.arrows) out.arrowSolid += each(a.points, 1.7, solid);
  for (const r of lay.rails) {
    out.archSolid += each(r.points, 1.5, solid);
    out.foreign += each(r.points, 1.5, others(r.dir));
  }
  // вістря: чи не лізе на чужу картку, лінію, стрілку, інше вістря
  const tips = lay.heads.map(h => ({x: h.x - 8, y: h.y, w: 16, h: TIP, line: h.line}));
  tips.forEach((r, i) => {
    out.tipCard += cards.filter(c => hit(c, r)).length;
    out.tipTip += tips.slice(i + 1).filter(q => hit(q, r)).length;
    for (const p of lay.paths) if (p.line !== r.line) out.tipLine += each(p.points, THICK / 2, [r]);
    for (const a of lay.arrows) out.tipArrow += each(a.points, 1.7, [r]);
  });
  for (const [id, list] of lay.ports) {
    const p = lay.pos.get(id), at = list.map(q => q.x).sort((a, b) => a - b);
    at.forEach((x, i) => { if (x < p.x + 20 || x > p.x + W - 12 || i && x - at[i - 1] < 16) out.portOut++; });
  }
  // аватарка може з'явитись над будь-якою карткою, тож перевіряємо місце над кожною
  for (const [id, p] of lay.pos) {
    const face = faceAt(p, lay.low.has(id));
    for (const q of lay.paths) out.faceLine += each(q.points, THICK / 2, [face]);
    for (const a of lay.arrows) out.faceArrow += each(a.points, 1.5, [face]);
    out.faceTip += tips.filter(r => hit(r, face)).length;
    out.faceCard += cards.filter(c => (c.x !== p.x || c.y !== p.y) && hit(c, face)).length;
  }
  return {...out, ...tangle(lay.paths)};
}
// архів днями: дні й крапки не налазять, крапки всередині свого дня, блок не на місті
function daysOverlaps(lay) {
  const {days} = lay, pairs = list => { let n = 0; for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) if (hit(list[i], list[j])) n++; return n; };
  const box = new Map(days.days.map(d => [d.date, d.box]));
  const inside = (r, b) => r.x >= b.x && r.y >= b.y && r.x + r.w <= b.x + b.w && r.y + r.h <= b.y + b.h;
  return {dayDay: pairs(days.days.map(d => d.box)), dotDot: pairs(days.dots.map(d => d.hit)), textText: pairs(days.dots.map(d => d.text).filter(Boolean)),
    dotOut: days.dots.filter(d => !inside(d.hit, box.get(d.date))).length,
    daysCity: lay.areas.filter(a => hit(a.rect, days.rect)).length, records: lay.recs.size + lay.areas.filter(a => a.arch).length};
}
// станції архіву днями на сторінці: круглі, кожна з підписом, текст у межах свого дня, підписи низьких ліній не лізуть на плашки
function stationsLook() {
  const all = s => [...document.querySelectorAll(s)], box = e => e.getBoundingClientRect();
  const days = all(".day-box").map(box), texts = all(".d-lean>*,.d-flat>*,.d-pin>*").map(box);
  const inside = r => days.some(b => r.left >= b.left - 1 && r.top >= b.top - 1 && r.right <= b.right + 1 && r.bottom <= b.bottom + 1);
  const over = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  const flats = all(".d-flat>*").map(box), ends = all(".d-end").map(box);
  return {oval: all(".d-stop").filter(e => e.offsetWidth !== e.offsetHeight).length,
    bare: all(".d-stop").length - all(".d-lean,.d-flat,.d-pin").length, unread: texts.filter(r => !r.width).length,
    clipped: texts.filter(r => !inside(r)).length, flatEnd: flats.filter(a => ends.some(b => over(a, b))).length,
    flatFlat: flats.filter((a, i) => flats.some((b, j) => j > i && over(a, b))).length};
}
// які картки, що лишились на дошці, зрушили (на екрані чи в межах свого напрямку)
function moved(before, after) {
  return [...before.pos].filter(([id, a]) => after.pos.has(id) && (a.x !== after.pos.get(id).x || a.y !== after.pos.get(id).y)).map(([id]) => id);
}
function movedInside(before, after) {
  const cell = lay => new Map(lay.areas.flatMap(a => [...a.cells].map(([id, p]) => [id, cellKey(p.c, p.r)])));
  const a = cell(before), b = cell(after);
  return [...a].filter(([id, k]) => b.has(id) && b.get(id) !== k).map(([id]) => id);
}
// чи стоять назви напрямків, поки масштаб міняється дрібними кроками (nameJump: найбільший зсув на екрані за крок, має бути до 0.5),
// чи текст карток не виходить за картку і чи всі лінії видно, коли показано всю дошку
function steady() {
  const back = {...view}, was = new Map(), out = {nameJump: 0, textOut: 0, lineOut: 0};
  const inside = (t, b) => t.left > b.left - .6 && t.right < b.right + .6 && t.top > b.top - .6 && t.bottom < b.bottom + .6;
  const seen = wholeView();  // лінія за краєм екрана, коли показано всю дошку
  for (const p of current.paths) if (p.points.some(([x, y]) => x * seen.k + seen.x < 0 || y * seen.k + seen.y < 0 || x * seen.k + seen.x > innerWidth || y * seen.k + seen.y > innerHeight)) out.lineOut++;
  for (let k = .09; k < 2; k *= 1.005) {
    draw({k, x: 0, y: 0});
    for (const [key, e] of labels) {
      const word = document.createRange();
      word.selectNode(e.firstChild);
      const r = word.getBoundingClientRect(), now = [r.left / k, (r.top + r.bottom) / 2 / k], old = was.get(key);
      if (old) out.nameJump = Math.max(out.nameJump, Math.abs(now[0] - old[0]) * k, Math.abs(now[1] - old[1]) * k);
      was.set(key, now);
    }
  }
  draw(back);
  for (const map of [nodes, notes, slipNodes]) for (const e of map.values()) for (const t of [...e.near.children, ...e.far.children])
    if (!inside(t.getBoundingClientRect(), e.box.getBoundingClientRect())) out.textOut++;
  out.nameJump = out.nameJump < .5 ? 0 : +out.nameJump.toFixed(1);
  return out;
}
