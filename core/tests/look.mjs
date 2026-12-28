/* Розкладка й вигляд дошки в справжньому браузері. Треба Node 22+, Python і Chrome.

     node core/tests/look.mjs                      координати = еталон (golden.json), усі перевірки checks.js = 0
     node core/tests/look.mjs --shots <тека>       ще й знімки: 1920×1080 і 390×780
     node core/tests/look.mjs --original <тека>    ще й звірка з вихідною дошкою (тека з її index.html і board.js, лише читаємо):
                                                   координати, усе намальоване й знімки
       … --golden                                  і записати еталон із вихідної дошки */
import {execFileSync} from "node:child_process";
import {mkdirSync, readFileSync, writeFileSync} from "node:fs";
import {dirname, extname, join, resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {isDeepStrictEqual} from "node:util";
import {chrome, serve} from "./chrome.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), CORE = dirname(HERE), args = process.argv.slice(2);
const value = name => args.includes(name) ? resolve(args[args.indexOf(name) + 1]) : null;
const shots = value("--shots"), original = value("--original"), golden = join(HERE, "golden.json");
const read = path => readFileSync(path, "utf8");
const TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".json": "application/json"};
const {boards: cases, growth, sizes} = JSON.parse(execFileSync(process.env.PYTHON || (process.platform === "win32" ? "python" : "python3"),
  ["-X", "utf8", "-B", "-m", "core.tests.cases"], {cwd: dirname(CORE), encoding: "utf8", maxBuffer: 1 << 26}));

const PAGE = `<!doctype html><html lang="uk"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover">
<link rel="icon" href="data:,"><link rel="stylesheet" href="/core/board.css"><script src="/core/map.js"></script><script src="/core/board.js"></script><body></body></html>`;
const server = await serve(path => {
  if (path === "/") return [PAGE, "text/html; charset=utf-8"];
  if (path === "/original") return [read(join(original, "index.html")).replace(/<script src="(https:[^"]*|\/app\.js)"[^>]*><\/script>/g, ""), "text/html; charset=utf-8"];
  if (path === "/board.js" && original) return [read(join(original, "board.js")), "text/javascript; charset=utf-8"];
  if (!path.startsWith("/core/") || path.includes("..") || !TYPES[extname(path)]) return null;
  return [read(join(CORE, path.slice(6))), TYPES[extname(path)] + "; charset=utf-8"];
});

// де ті самі слова в ядрі й у вихідній дошці різні, для звірки беремо її слова
const WORDS = {inboxEmpty: "Усе розібрано. Сюди лягають звіти, для яких бот не знайшов картки.", source: "Відкрити в Telegram",
  ideasLead: "Пункти напрямку. Задачами вони стають у розмові автора з Claude."};
const forOriginal = board => ({...board, inbox: board.inbox || [],
  cards: board.cards.map(c => ({look: [], ...c, status: c.status === "done" ? "review" : c.status, reports: (c.reports || []).map(r => ({photos: [], ...r}))}))});
// що робимо на дошці перед звіркою вигляду; ті самі назви функцій в обох
const SCENES = [
  ["whole", "0"],
  ["dir", `act({do: "dir", id: current.areas[1].dir.key, at: {x: current.areas[1].rect.x, y: current.areas[1].rect.y}})`],
  ["card", `close(); act({do: "card", id: [...current.pos.keys()][3]})`],
  ["rec", `close(); current.recs.size && act({do: "rec", id: [...current.recs.keys()][1]})`],
  ["ideas", `close(); act({do: "ideas", id: current.areas[2].dir.key})`],
  ["byDir", `close(); choose({dir: current.areas[1].dir.key}); move(wholeView())`],
  ["byPerson", `choose({person: 1})`],
  ["back", `choose({}); move(wholeView())`],
];
// найбільша різниця точок двох знімків, 0…255. Згладжування країв щоразу трохи інше (буває до 4 у кількох точках)
const NOISE = 8;
const apart = (a, b) => browser.js(`(async () => {
  const [p, q] = await Promise.all(${JSON.stringify([a, b])}.map(async s => {
    const i = new Image(); i.src = "data:image/png;base64," + s; await i.decode();
    const c = document.createElement("canvas"), pen = c.getContext("2d"); c.width = i.width; c.height = i.height; pen.drawImage(i, 0, 0);
    return pen.getImageData(0, 0, i.width, i.height).data;
  }));
  let most = p.length === q.length ? 0 : 255;
  for (let i = 0; i < p.length; i++) most = Math.max(most, Math.abs(p[i] - q[i]));
  return most;
})()`);
// ті дошки, які вміє й вихідна: на них є еталон. Решту (міста з 1…16 напрямків) лише перевіряємо
const own = name => !/^(city|lonely|branchy)/.test(name);
const pause = ms => new Promise(done => setTimeout(done, ms));
let failed = 0;
const say = (good, text) => { if (!good) failed++; console.log((good ? "ок   " : "НІ   ") + text); };

const browser = await chrome(), want = original ? {} : JSON.parse(read(golden));
try {
  const openCore = async (board, words, ...screen) => {
    await browser.open(server.url + "/", ...screen);
    await browser.js(`Board.start(document.body, ${JSON.stringify(board)}, ${JSON.stringify(words ? {texts: words} : {})});
      { const {current, ...rest} = Object.getOwnPropertyDescriptors(Board.inside); Object.defineProperties(globalThis, {current, ...rest}); } 0`);
    await browser.js(read(join(HERE, "measure.js")) + read(join(HERE, "checks.js")) + ";0");
  };
  const openOriginal = async (board, ...screen) => {
    await browser.open(server.url + "/original", ...screen);
    await browser.js(`$("right").hidden = false; start(${JSON.stringify(forOriginal(board))}); 0`);
    await browser.js(read(join(HERE, "measure.js")) + ";0");
  };
  for (const [name, board] of Object.entries(cases)) {
    if (original && own(name)) {
      await openOriginal(board);
      want[name] = await browser.js("measure(current)");
      if (!board.inbox) want[name].inbox = null;  // вихідна малює рамку нерозібраних завжди
    }
    await openCore(board);
    const got = await browser.js("measure(current)"), off = Object.keys(got).filter(k => !isDeepStrictEqual(got[k], (want[name] || {})[k]));
    if (want[name]) say(!off.length, `${name}: координати ${original ? "вихідної дошки" : "еталона"}: карток ${Object.keys(got.cards).length}, площ ${Object.keys(got.areas).length}, ліній ${got.lines.length}, стрілок ${got.arrows.length}, записів ${Object.keys(got.records).length}` + (off.length ? "; різне: " + off : ""));
    for (const [screen, ...size] of [["комп", 1920, 1080, false], ["телефон", 390, 780, true]]) {
      await openCore(board, null, ...size);
      await pause(500);
      if (shots) { mkdirSync(shots, {recursive: true}); writeFileSync(join(shots, `${name}-${size[0]}.png`), await browser.shot()); }
      const {crossings, ...found} = await browser.js("({...overlaps(current), ...collisions(current), ...steady()})"), bad = Object.entries(found).filter(q => q[1]);
      say(!bad.length, `${name}, ${screen}: ${bad.length ? bad.map(q => q.join(" ")).join(", ") : Object.keys(found).length + " перевірок по нулях"}; перетинів ${crossings}`);
    }
  }
  // розкладка ще раз на одній сторінці. grows: порівнюємо з попередньою. Картка мусить стояти на тому самому місці щодо своєї
  // вулиці; сама вулиця відступає вниз, лише коли площа над нею переросла запас ряду (streets: скільки разів)
  const next = (board, grows) => browser.js(`(() => {
    const t = performance.now(); Board.update(${JSON.stringify(board)});
    const ms = Math.round(performance.now() - t), was = ${grows} && before || {cards: {}, axis: {}}, axis = {...current.city.axis};
    const cards = Object.fromEntries(current.areas.flatMap(a => { const street = axis[current.city.gate.get(a.dir.key).axis]; return [...a.pos].map(([id, p]) => [id, [p.x, Math.round(p.y - street)]]); }));
    before = {cards, axis};
    const other = (a, b) => Object.keys(a).filter(k => k in b && String(a[k]) !== String(b[k])).length;
    return {ms, streets: other(was.axis, axis) ? 1 : 0, cardsMoved: other(was.cards, cards), ...overlaps(current), ...collisions(current)};
  })()`);
  const run = async (name, boards, grows) => {
    await openCore({...boards[0], dirs: [], cards: [], links: [], records: [], start: {cards: [], links: []}, log: []});
    await browser.js("globalThis.before = null; 0");
    let slow = 0, most = 0, shifts = 0, wrong = [];
    for (const board of boards) {
      const {crossings, ms, streets, ...found} = await next(board, grows);
      slow = Math.max(slow, ms); most = Math.max(most, crossings); shifts += streets;
      wrong.push(...Object.entries(found).filter(q => q[1]).map(q => board.dirs.length + " напрямків: " + q.join(" ")));
    }
    say(!wrong.length, `${name}: ${wrong.length ? wrong.join(", ") : "усе по нулях"}; перетинів до ${most}, найдовше ${slow} мс` + (grows ? `; нижні вулиці відступали: ${shifts}` : ""));
  };
  for (const [name, boards] of Object.entries(growth)) await run(`${name} росте від 1 до ${boards.length} напрямків, старе на місці`, boards, true);
  await run("міста одразу з 1…40 напрямків", sizes, false);
  // архів днями: вмикає сторінка. Проба з demo, де пів сотні карток закриті в різні дні, одні гуртом в одну хвилину
  for (const [screen, ...size] of [["комп", 1920, 1080, false], ["телефон", 390, 780, true]]) {
    await browser.open(server.url + "/", ...size);
    await browser.js(read(join(HERE, "checks.js")) + ";0");
    const got = await browser.js(`(() => {
      const board = ${JSON.stringify(cases.demo)}, noon = back => { const t = new Date(); t.setDate(t.getDate() - back); t.setHours(12, 0, 0, 0); return t; };
      const closed = board.cards.slice(0, 50);
      board.cards.forEach(c => delete c.when);  // у пробі є свої закриті, з датами в майбутньому
      closed.forEach((c, i) => {  // 30 за сьогодні (з них 14 тієї самої хвилини й 4 під північ), 15 за вчора, 5 за позавчора
        const day = i < 30 ? 0 : i < 45 ? 1 : 2, t = noon(day);
        if (i < 14) t.setHours(14, 0); else if (i < 18) t.setHours(23, 58); else t.setHours(9 + i % 12, i * 7 % 60);
        c.status = "done"; c.when = t.toISOString(); c.tone = i % 9 === 4 ? "no" : "";
        if (i % 4 === 0) c.said = "вигадана відповідь, досить довга, щоб не вміститись у підпис цілком";
        if (i % 4 === 1) Object.assign(c, {by: "ses", said: "злито"});
      });
      Board.start(document.body, board, {days: true});
      globalThis.hit = Board.inside.hit;  // ним користується checks.js
      const {inside} = Board, now = () => inside.current, dots = () => document.querySelectorAll(".d-stop").length, bad = lay => daysOverlaps(lay);
      const out = {spots: now().days.spots.size, open: now().days.days.map(d => +d.open), dots: dots(), no: document.querySelectorAll(".d-stop.no").length, first: bad(now())};
      const sorted = () => now().days.days.every(d => d.lines.every((l, i) => !i || d.lines[i - 1].count >= l.count));
      // натиск на підпис відкриває ту саму картку, що й натиск на станцію
      const onText = () => now().days.dots.filter(d => {
        const t = d.text || d.tag, v = inside.view;
        let x = t.x + (d.text ? 30 : 20), y = t.y + (d.text ? 20 : 9);
        if (!d.text && "len" in t) { x = t.x + .7193 * 40 - .6947 * 6; y = t.y - .6947 * 40 - .7193 * 6; }
        if (!d.text && t.before) x = t.x + t.w - 10;
        inside.draw({k: 1, x: 200 - x, y: 200 - y});
        const found = inside.targetAt(v.x + x, v.y + y);
        return found.do !== "dot" || found.id !== d.id;
      }).length;
      inside.draw({k: 1, x: 0, y: 0});
      out.look = stationsLook();
      out.sorted = sorted();
      out.missed = onText();
      inside.draw({k: 1, x: 0, y: 0});
      const [, second] = now().days.days, city = JSON.stringify([...now().pos]);
      inside.act({do: "day", id: second.date});
      Object.assign(out, {both: dots(), second: bad(now()), still: JSON.stringify([...now().pos]) === city});
      out.lookBoth = stationsLook();
      out.sorted = out.sorted && sorted();
      const old = now().days.dots.find(d => d.date === second.date);
      inside.act({do: "dot", id: old.id});
      const title = () => (document.querySelector("#read:not([hidden]) h1") || {}).textContent, want = board.cards.find(c => c.id === old.id).title;
      out.opened = title() === want;
      inside.act({do: "day", id: second.date});
      Object.assign(out, {afterFold: title() === want, folded: dots()});
      Board.update({...board, cards: board.cards.map(c => ({...c, status: "open"}))});
      out.empty = [now().days.days.length, now().days.days[0].open, dots(), !!document.querySelector(".day-empty")];
      return out;
    })()`);
    const clean = [got.first, got.second, got.look, got.lookBoth].every(found => Object.values(found).every(n => !n));
    say(clean && got.spots === 50 && String(got.open) === "1,0,0" && got.dots === 30 && got.no === 3 && got.both === 45 && got.folded === 30,
      `архів днями, ${screen}: сьогодні розгорнуте, решта згорнуті; станцій ${got.dots}, з учорашнім ${got.both}; круглі, з підписами, не налазять` + (clean ? "" : " " + JSON.stringify([got.first, got.second, got.look, got.lookBoth])));
    say(got.sorted && !got.missed, `архів днями, ${screen}: лінії за спаданням числа станцій; натиск на підпис влучає` + (got.sorted && !got.missed ? "" : " " + JSON.stringify([got.sorted, got.missed])));
    say(got.still && got.opened && got.afterFold && String(got.empty) === "1,true,0,true",
      `архів днями, ${screen}: день розгортається, місто на місці; станція відкриває картку; порожнє сьогодні розгорнуте` + (got.opened && got.afterFold ? "" : " " + JSON.stringify(got)));
  }
  if (original) for (const [name, board] of Object.entries(cases).filter(q => own(q[0]) && q[1].inbox)) for (const size of [[1920, 1080, false], [390, 780, true]]) {
    const seen = [];
    await browser.still();  // без перельотів: після них браузер згладжує краї щоразу по-іншому
    for (const open of [() => openOriginal(board, ...size), () => openCore(board, WORDS, ...size)]) {
      await open();
      const out = [];
      for (const [scene, code] of SCENES) {
        await browser.js(code + "; 0");
        await pause(300);
        out.push([scene, await browser.js("drawn()"), (await browser.shot()).toString("base64")]);
      }
      seen.push(out);
    }
    for (const [i, [scene]] of SCENES.entries()) {
      const [a, b] = seen.map(q => q[i]), most = await apart(a[2], b[2]), odd = a[1].findIndex((s, n) => s !== b[1][n]);
      say(odd < 0 && a[1].length === b[1].length, `${name}, ${size[0]}, ${scene}: намальовано те саме, шматків ${a[1].length}` + (odd < 0 ? "" : `; різне: ${a[1][odd]} ≠ ${b[1][odd]}`));
      say(most <= NOISE, `${name}, ${size[0]}, ${scene}: знімок той самий, найбільша різниця точки ${most} з 255`);
      if (shots && most > NOISE) seen.forEach((q, n) => writeFileSync(join(shots, `різне-${name}-${size[0]}-${scene}-${n ? "ядро" : "вихідна"}.png`), Buffer.from(q[i][2], "base64")));
    }
  }
  if (original && args.includes("--golden")) {
    if (failed) console.log("Еталон не записано: спершу все має збігтись.");
    else writeFileSync(golden, "{\n" + Object.entries(want).map(([k, v]) => `"${k}": {\n` + Object.entries(v).map(q => ` "${q[0]}": ${JSON.stringify(q[1])}`).join(",\n") + "\n}").join(",\n") + "\n}\n");
  }
} finally {
  await browser.close();
  server.close();
}
console.log(failed ? `Не збіглось: ${failed}` : "Усе збіглось.");
process.exitCode = failed ? 1 : 0;
