// Checks docs/ as GitHub Pages will serve it. Usage: node check.mjs [chromium] [firefox] [webkit]
// Screenshots go to out/homepage/.
import { createServer } from 'node:http';
import { existsSync, mkdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as playwright from 'playwright';

const repo = fileURLToPath(new URL('../..', import.meta.url));
const docs = join(repo, 'docs');
const shots = join(repo, 'out/homepage');
const base = '/plasmux/'; // the path Pages serves the project under
const sizes = [['desktop', 1440, 900], ['tablet', 900, 1100], ['phone', 390, 844], ['small', 320, 640]];
const types = { '.html': 'text/html', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.png': 'image/png', '.txt': 'text/plain', '.json': 'application/json' };
const problems = [];
const expect = (ok, text) => { if (!ok) problems.push(text) };

const file = url => join(docs, normalize(decodeURIComponent(url.slice(base.length)) || 'index.html'));
const server = createServer((req, res) => {
  const url = req.url.split('?')[0];
  const path = url.startsWith(base) ? file(url) : '';
  if (!path || !existsSync(path) || !statSync(path).isFile()) return res.writeHead(404).end();
  res.writeHead(200, { 'content-type': types[extname(path)] ?? 'application/octet-stream' }).end(readFileSync(path));
});
await new Promise(done => server.listen(0, '127.0.0.1', done));
const origin = `http://127.0.0.1:${server.address().port}`;

// The page's themes are the ones in themes.json, and their text is readable (WCAG AA).
const html = readFileSync(join(docs, 'index.html'), 'utf8');
const roles = { bg: 'background', fg: 'foreground', mu: 'muted', bd: 'border', ac: 'accent', oa: 'onAccent', al: 'alert', ol: 'onAlert', dr: 'drop', li: 'dropLit' };
const light = hex => {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => { const [hi, lo] = [light(a), light(b)].sort((x, y) => y - x); return (hi + 0.05) / (lo + 0.05) };
for (const [id, theme] of Object.entries(JSON.parse(readFileSync(join(docs, 'brand/themes.json'), 'utf8')).themes)) {
  const rule = html.match(new RegExp(`\\[data-theme="${id}"\\]\\{([^}]*)\\}`))?.[1] ?? '';
  for (const [short, role] of Object.entries(roles)) expect(rule.includes(`--${short}:${theme[role]}`), `theme ${id}: ${role} on the page is not ${theme[role]}`);
  for (const [text, ground] of [['foreground', 'background'], ['muted', 'background'], ['accent', 'background'], ['onAccent', 'accent'], ['onAlert', 'alert']]) {
    const c = contrast(theme[text], theme[ground]);
    expect(c >= 4.5, `theme ${id}: ${text} on ${ground} has contrast ${c.toFixed(2)}, below 4.5`);
  }
}

// The benchmark charts show the numbers in bench/RESULTS.md, and each bar has the length its number calls for.
const results = readFileSync(join(repo, 'bench/RESULTS.md'), 'utf8').split('\n').map(l => l.split('|').map(cell => cell.trim()));
const charts = [...html.matchAll(/<table data-row="([^"]+)">(.*?)<\/table>/gs)];
expect(charts.length > 0, 'no benchmark charts found');
for (const [, row, body] of charts) {
  const measured = results.find(cells => cells[1] === row)?.slice(2, 7).map(cell => cell.split(' ')[0]);
  const shown = [...body.matchAll(/width:([\d.]+)%"><\/i><\/td><td>([^<]+)</g)];
  expect(measured?.join() === shown.map(m => m[2]).join(), `chart "${row}" shows ${shown.map(m => m[2])}, RESULTS.md says ${measured}`);
  const most = Math.max(...shown.map(m => +m[2]));
  for (const [, width, value] of shown) expect(Math.abs(width - value / most * 100) < 0.1, `chart "${row}": the bar for ${value} is ${width}% long`);
}

async function check(engine, [size, width, height]) {
  const at = `${engine.name()} ${size}: `;
  const browser = await engine.launch();
  try {
    const page = await browser.newPage({ viewport: { width, height } });
    page.setDefaultTimeout(10_000);
    let bytes = 0;
    page.on('pageerror', e => problems.push(at + e.message));
    page.on('console', m => { if (m.type() === 'error') problems.push(at + m.text()) });
    page.on('requestfailed', r => problems.push(`${at}could not load ${r.url()}`));
    page.on('response', r => {
      expect(r.url().startsWith(origin), `${at}loads something from another site: ${r.url()}`);
      expect(r.ok(), `${at}${r.status()} for ${r.url()}`);
      // Only Firefox reports the request for the tab icon, so the size leaves it out.
      if (r.ok() && r.url().startsWith(origin) && !r.url().includes('/favicon.')) bytes += statSync(file(new URL(r.url()).pathname)).size;
    });
    await page.goto(origin + base, { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);

    const seen = await page.evaluate(() => {
      const pv = document.querySelector('#pv'), box = pv.getBoundingClientRect();
      return {
        overflow: document.documentElement.scrollWidth - innerWidth,
        shape: box.width / box.height,
        sideBySide: document.querySelector('.side').getBoundingClientRect().right <= document.querySelector('.pane').getBoundingClientRect().left + 2,
        fonts: [...document.fonts].filter(f => f.status !== 'loaded').map(f => `${f.family} ${f.weight}`),
        title: document.title, lang: document.documentElement.lang, h1: document.querySelectorAll('h1').length,
        nameless: [...document.querySelectorAll('a,button')].filter(e => !e.textContent.trim() && !e.ariaLabel).length,
        links: [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')),
        ids: [...document.querySelectorAll('[id]')].map(e => e.id),
        size: Number(document.body.textContent.match(/about (\d+) KB/)?.[1]),
      };
    });
    expect(seen.overflow <= 0, `${at}the page is ${seen.overflow}px wider than the screen`);
    expect(seen.shape > 1.5 && seen.shape < 1.95 && seen.sideBySide, `${at}the terminal picture lost its desktop shape (width / height ${seen.shape.toFixed(2)})`);
    expect(!seen.fonts.length, `${at}fonts not loaded: ${seen.fonts}`);
    expect(seen.title && seen.lang && seen.h1 === 1 && !seen.nameless, `${at}needs a title, a language, one h1 and a name on every link and button`);
    expect(new Set(seen.ids).size === seen.ids.length, `${at}repeated id`);
    expect(Math.abs(seen.size - bytes / 1000) <= 2, `${at}the page says ${seen.size} KB but loads ${(bytes / 1000).toFixed(1)} KB`);
    for (const link of seen.links) {
      const source = link.match(/^https:\/\/github\.com\/juanpalopez\/plasmux\/blob\/main\/([^#]+)/)?.[1];
      if (link.startsWith('#')) expect(seen.ids.includes(link.slice(1)), `${at}no section for ${link}`);
      else if (source) expect(existsSync(join(repo, source)), `${at}${link} is not in the repo`);
      else if (!/^https:/.test(link)) expect(existsSync(join(docs, link)), `${at}broken link ${link}`);
    }
    mkdirSync(shots, { recursive: true });
    await page.screenshot({ path: join(shots, `${engine.name()}-${size}.png`), fullPage: true });

    // The preview: mouse, keyboard, themes.
    const panes = page.locator('#panes'), count = () => panes.locator('.pane').count();
    const press = async key => { await panes.focus(); await page.keyboard.press(key) };
    const start = await count();
    await press('x');
    expect(await count() === start - 1, `${at}x does not close a pane`);
    await page.locator('[data-do=reset]').click();
    expect(await count() === start, `${at}reset does not restore the panes`);
    const active = () => panes.locator('.pane.on > span b').textContent();
    const before = await active();
    await press('ArrowRight');
    expect(await active() !== before, `${at}the arrow keys do not move`);
    await page.locator('[data-do=reset]').click();
    await press('"');
    expect(await count() === start + 1, `${at}" does not split`);
    for (const button of await page.locator('[data-set]').all()) {
      const id = await button.getAttribute('data-set');
      await button.click();
      expect(await page.locator('#pv').getAttribute('data-theme') === id && await button.getAttribute('aria-pressed') === 'true', `${at}theme ${id} does not apply`);
    }
  } catch (e) {
    problems.push(at + e.message);
  } finally {
    await browser.close();
  }
}

const engines = process.argv.length > 2 ? process.argv.slice(2) : ['chromium', 'firefox', 'webkit'];
for (const name of engines) for (const size of sizes) await check(playwright[name], size);
server.close();
if (problems.length) {
  console.error(problems.map(p => `- ${p}`).join('\n'));
  process.exit(1);
}
console.log(`Homepage fine in ${engines.join(', ')} at ${sizes.map(s => s[1]).join(', ')} px.`);
