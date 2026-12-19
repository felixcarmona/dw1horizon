// The web engine's C module in a real browser: a module Worker loads Pyodide, writes the checkout's tools/ Python files,
// content/tables/ and the module into Pyodide's memory file system (FS.writeFile, as js/engine/worker.js writes the
// code pack), imports it from there and runs tools/native/test_equivalence.py. Chromium by default, Firefox with FIREFOX.
//
//   node web/test/native-browser.mjs PYODIDE_DIR MODULE [RANDOM]
//
// PYODIDE_DIR: the npm Pyodide the engine vendors; MODULE: web/enginebuild/native.py's output. Exits 1 on any difference
// or when the module does not load. Needs puppeteer-core (web/test/browser.mjs) and Chromium (CHROMIUM).
import { createServer } from 'node:http';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { basename, dirname, extname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from './browser.mjs';

const [pyodide, module, random = '200'] = process.argv.slice(2);
if (!module) {
  console.error('usage: node web/test/native-browser.mjs PYODIDE_DIR MODULE [RANDOM]');
  process.exit(2);
}
const checkout = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const files = new Map();                                    // path in the worker's tree -> file here
function walk(d, keep) {
  for (const name of readdirSync(d)) {
    const p = join(d, name);
    if (name === '__pycache__' || name.startsWith('dwnative.')) continue;
    if (statSync(p).isDirectory()) walk(p, keep);
    else if (keep(name)) files.set(relative(checkout, p), p);
  }
}
walk(join(checkout, 'tools'), (name) => name.endsWith('.py'));
walk(join(checkout, 'content', 'tables'), () => true);
files.set(`tools/${basename(module)}`, resolve(module));

const WORKER = `
const { loadPyodide } = await import('/pyodide/pyodide.mjs');
onmessage = async ({ data: { names, random } }) => {
  const out = [];
  const py = await loadPyodide({ indexURL: '/pyodide/', env: { PYTHONDONTWRITEBYTECODE: '1' },
                                  stdout: (s) => out.push(s), stderr: (s) => out.push(s) });
  for (const n of names) {
    const b = new Uint8Array(await (await fetch('/f/' + n)).arrayBuffer());
    const p = '/check/' + n;
    py.FS.mkdirTree(p.slice(0, p.lastIndexOf('/')));
    py.FS.writeFile(p, b, { canOwn: true });
  }
  const code = py.runPython(\`
import os, runpy, sys, traceback
sys.dont_write_bytecode = True
os.chdir('/check')
sys.path.insert(0, '/check')
sys.argv = ['tools/native/test_equivalence.py', '--random', '\${random}']
code = 0
try:
    runpy.run_path(sys.argv[0], run_name='__main__')
except SystemExit as e:
    if e.code not in (None, 0):
        print(e.code); code = 1
except BaseException:
    traceback.print_exc(); code = 1
code\`);
  postMessage({ code, out, version: py.version });
};
postMessage('ready');
`;
const PAGE = `<!doctype html><script type="module">
const w = new Worker('/worker.js', { type: 'module' });
window.result = new Promise((ok) => {
  w.onmessage = ({ data }) => data === 'ready' ? w.postMessage({ names: ${JSON.stringify([...files.keys()])}, random: ${Number(random)} }) : ok(data);
  w.onerror = (e) => ok({ code: 1, out: [String(e.message)] });
});
</script>`;
const TYPES = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json' };
const server = createServer((req, res) => {
  const url = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  try {
    let body, type = 'application/octet-stream';
    if (url === '/') { body = PAGE; type = 'text/html'; }
    else if (url === '/worker.js') { body = WORKER; type = 'text/javascript'; }
    else if (url.startsWith('/pyodide/') && !url.includes('..')) {
      const p = join(pyodide, url.slice(9));
      body = readFileSync(p); type = TYPES[extname(p)] || type;
    } else if (url.startsWith('/f/') && files.has(url.slice(3))) body = readFileSync(files.get(url.slice(3)));
    else { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'content-type': type });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
const firefox = process.env.FIREFOX;
const browser = firefox
  ? await puppeteer.launch({ browser: 'firefox', executablePath: firefox, headless: true })
  : await puppeteer.launch({ executablePath: process.env.CHROMIUM || '/snap/bin/chromium', headless: 'new' });
let code = 1;
try {
  const page = await browser.newPage();
  const ua = await browser.version();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const r = await page.evaluate(() => window.result);
  console.log(r.out.join('\n'));
  code = r.code;
  console.log(`native-browser: ${files.size} files and ${basename(module)} in ${ua}, Pyodide ${r.version}: ${code ? 'FAILED' : 'same bits'}`);
} finally {
  await browser.close();
  server.close();
}
process.exit(code);
