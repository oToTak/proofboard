// Свій прихований Chrome для перевірок: без бібліотек, лише Node 22+ і встановлений Chrome (інша адреса: змінна CHROME).
import {spawn} from "node:child_process";
import {existsSync, mkdirSync} from "node:fs";
import {createServer} from "node:http";
import {tmpdir} from "node:os";
import {join} from "node:path";

const PLACES = [process.env.CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe", "/usr/bin/google-chrome",
  "/usr/bin/chromium", "/usr/bin/chromium-browser", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"];

export async function chrome() {
  const path = PLACES.find(p => p && existsSync(p));
  if (!path) throw new Error("Chrome не знайдено: вкажи його в змінній CHROME.");
  const profile = join(tmpdir(), "proofboard-chrome");  // той самий щоразу, тож зайвого не лишається
  mkdirSync(profile, {recursive: true});
  const process_ = spawn(path, ["--headless=new", "--remote-debugging-port=0", "--no-first-run", "--hide-scrollbars",
    "--user-data-dir=" + profile, "about:blank"], {stdio: ["ignore", "ignore", "pipe"]});
  const address = await new Promise((done, lost) => {
    let said = "";
    const late = setTimeout(() => lost(new Error("Chrome не відповів: " + said)), 20000);
    process_.stderr.on("data", part => {
      said += part;
      const found = /DevTools listening on (ws:\S+)/.exec(said);
      if (found) { clearTimeout(late); done(found[1]); }
    });
    process_.on("exit", () => lost(new Error("Chrome закрився: " + said)));
  });
  const pages = await (await fetch("http://" + new URL(address).host + "/json")).json();
  const link = new WebSocket(pages.find(p => p.type === "page").webSocketDebuggerUrl), waits = new Map();
  await new Promise((done, lost) => { link.onopen = done; link.onerror = lost; });
  let sent = 0;
  link.onmessage = e => {
    const answer = JSON.parse(e.data), wait = waits.get(answer.id);
    if (!wait) return;
    waits.delete(answer.id);
    if (answer.error) wait[1](new Error(answer.error.message)); else wait[0](answer.result);
  };
  const cdp = (method, params = {}) => new Promise((done, lost) => {
    waits.set(++sent, [done, lost]);
    link.send(JSON.stringify({id: sent, method, params}));
  });
  const js = async code => {
    const {result, exceptionDetails: bad} = await cdp("Runtime.evaluate", {expression: code, returnByValue: true, awaitPromise: true});
    if (bad) throw new Error("Помилка на сторінці: " + ((bad.exception || {}).description || bad.text));
    return result.value;
  };
  return {
    js,
    async open(url, wide = 1920, high = 1080, phone = false) {
      await cdp("Emulation.setDeviceMetricsOverride", {width: wide, height: high, deviceScaleFactor: 1, mobile: phone});
      await cdp("Emulation.setTouchEmulationEnabled", {enabled: phone});
      await cdp("Page.navigate", {url});
      for (let i = 0; i < 100; i++) {
        await new Promise(done => setTimeout(done, 100));
        if (await js(`location.href === ${JSON.stringify(url)} && document.readyState === "complete"`)) return;
      }
      throw new Error("Сторінка не завантажилась: " + url);
    },
    still: () => cdp("Emulation.setEmulatedMedia", {features: [{name: "prefers-reduced-motion", value: "reduce"}]}),
    shot: async () => Buffer.from((await cdp("Page.captureScreenshot", {format: "png"})).data, "base64"),
    async close() {
      const gone = new Promise(done => process_.on("exit", done));
      await cdp("Browser.close").catch(() => {});
      link.close();
      await Promise.race([gone, new Promise(done => setTimeout(done, 5000))]);
      if (process_.exitCode === null) process_.kill();
    },
  };
}

// files: адреса → [вміст, тип] чи функція, що це повертає
export async function serve(files) {
  const server = createServer((ask, answer) => {
    const found = files(new URL(ask.url, "http://x").pathname);
    if (!found) { answer.writeHead(404).end(); return; }
    answer.writeHead(200, {"Content-Type": found[1], "Cache-Control": "no-store"}).end(found[0]);
  });
  await new Promise(done => server.listen(0, "127.0.0.1", done));
  return {url: "http://127.0.0.1:" + server.address().port, close: () => { server.closeAllConnections(); server.close(); }};
}
