// Замір розкладки: усі координати одним об'єктом. Той самий файл міряє і ядро, і вихідну дошку (look.mjs).
function measure(lay) {
  const near = v => Array.isArray(v) ? v.map(near) : typeof v === "number" ? Math.round(v * 1e4) / 1e4 : v;
  const rect = r => near([r.x, r.y, r.w, r.h]), table = (list, key, value) => Object.fromEntries(list.map(q => [key(q), value(q)]));
  const areas = f => table(lay.areas, a => a.dir.key, f);
  return {
    cards: table([...lay.pos], q => q[0], q => near([q[1].x, q[1].y])),
    areas: areas(a => rect(a.rect)), labels: areas(a => rect(a.label)), ideas: areas(a => rect(a.list)),
    archives: areas(a => a.arch ? rect(a.arch) : null), records: table([...lay.recs], q => q[0], q => rect(q[1])),
    lines: lay.paths.map(p => [p.l.a, p.l.b, p.l.t, p.line, near(p.points)]),
    order: [...lay.lines],
    arrows: lay.arrows.map(p => [p.l.a, p.l.b, near(p.points)]),
    tips: lay.heads.map(h => [h.id, h.line, near(h.x), near(h.y)]),
    rails: lay.rails.map(r => [r.dir, near(r.points)]),
    low: [...lay.low],
    inbox: lay.inbox ? {rect: rect(lay.inbox.rect), slips: table([...lay.inbox.slips], q => String(q[0]), q => rect(q[1]))} : null,
  };
}
// Намальоване: де стоїть, який має клас, колір і текст кожен шматок полотна. На екрані з іншими шрифтами буде інше.
function drawn() {
  const out = [document.getElementById("world").className + " " + document.getElementById("world").style.transform];
  for (const e of document.querySelectorAll("#world *, #right *, #read *")) {
    const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.data).filter(s => s.trim()).join("|");
    out.push([e.tagName, e.id, e.getAttribute("class") || "", e.getAttribute("style") || "", e.getAttribute("d") || "", e.getAttribute("x") || "", e.getAttribute("y") || "", e.getAttribute("width") || "", e.getAttribute("height") || "", own].join(" ; "));
  }
  return out;
}
