// web/test (not deployed): the beta channel on the page (js/beta.js), headless Chromium, no discs. node web/test/beta.mjs URL
// engine/current.json and the GitHub release list are fixtures (the stable release is v0.0.5; no real prerelease exists).
//   1. the rule (no browser): highest vX.Y.Z, drafts and "(withdrawn)" titles left out, junk tags ignored, numeric order
//   2. a visitor without ?channel=beta: no request to api.github.com at all, no line, even when a beta is listed
//   3. ?channel=beta with a newer beta: a line that links to the beta's release page, in the page's language
//   4. ?channel=beta once the beta was promoted (stable is the newest): no line (no loop)
//   5. ?channel=beta with only a withdrawn or draft newer release, or the list refused: no line
import puppeteer from './browser.mjs';
import { pickBeta, newer, wantsBeta } from '../js/beta.js';
import fs from 'node:fs';
import path from 'node:path';
const [url] = process.argv.slice(2);
const web = path.join(path.dirname(new URL(import.meta.url).pathname), '..');
const read = (p) => JSON.parse(fs.readFileSync(path.join(web, p), 'utf8'));
const en = read('i18n/en.json'), es = read('i18n/es.json');
const BUILD = path.join(web, '../build');
fs.mkdirSync(BUILD, { recursive: true });
const profile = fs.mkdtempSync(path.join(BUILD, 'beta-profile-'));
const FAKE_REPO = 'https://github.com/example/dw1horizon';
let failed = 0;
const ok = (cond, what) => { console.log(`${cond ? 'ok  ' : 'FAIL'} ${what}`); if (!cond) failed++; };

const rel = (tag, extra = {}) => ({ tag_name: tag, name: tag, draft: false, prerelease: false, ...extra });
const LIST = [rel('v0.0.19', { draft: true }), rel('v0.0.18', { name: 'v0.0.18 (withdrawn)', prerelease: true }),
  rel('v0.0.17', { prerelease: true }), rel('v0.0.16'), rel('v0.0.15')];
ok(pickBeta(LIST) === 'v0.0.17', 'the rule: the beta, not the draft or the withdrawn one');
ok(pickBeta([rel('v0.0.9'), rel('v0.0.10'), rel('nightly'), rel('v1.2')]) === 'v0.0.10', 'the rule: numeric order, junk tags ignored');
ok(pickBeta([]) === null && pickBeta(null) === null && pickBeta({ message: 'rate limited' }) === null, 'the rule: nothing, or an error body');
ok(newer('v0.0.10', 'v0.0.9') && !newer('v0.0.9', 'v0.0.9') && !newer('v0.0.8', 'v0.0.9'), 'newer: strictly, numerically');
ok(wantsBeta('?channel=beta') && !wantsBeta('') && !wantsBeta('?channel=stable') && !wantsBeta('?x=channel=beta'), 'only ?channel=beta opts in');

const current = { version: '0123456789ab', release_version: '0.0.5', release_date: '2026-11-04', commit: 'c'.repeat(40), release_tag: 'v0.0.5' };
const b = await puppeteer.launch({ executablePath: process.env.CHROMIUM || '/snap/bin/chromium', headless: 'new', args: ['--no-sandbox', '--disable-gpu'], userDataDir: profile });
const visit = async ({ query = '', list, status = 200, lang = 'en' }) => {
  const p = await b.newPage();
  p.apiCalls = [];
  await p.setRequestInterception(true);
  p.on('request', async (r) => {
    const u = new URL(r.url());
    if (u.hostname === 'api.github.com') {
      p.apiCalls.push(u.pathname + u.search);
      return r.respond({ status, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(list) });
    }
    if (u.pathname.endsWith('/engine/current.json')) return r.respond({ contentType: 'application/json', body: JSON.stringify(current) });
    if (r.resourceType() === 'document') {
      const html = await (await fetch(r.url())).text();
      const meta = /<meta name="source-repository"[^>]*>\n?/;
      return r.respond({ contentType: 'text/html', body: meta.test(html) ? html : html.replace('</head>', `  <meta name="source-repository" content="${FAKE_REPO}">\n</head>`) });
    }
    r.continue();
  });
  await p.evaluateOnNewDocument((l) => { localStorage.setItem('horizon.lang', l); }, lang);
  await p.goto(url + query, { waitUntil: 'networkidle0' });
  await new Promise((r) => setTimeout(r, 300));
  return p;
};
const line = (p) => p.evaluate(() => { const e = document.querySelector('#beta-banner');
  return { shown: !!e && !e.hidden && e.getClientRects().length > 0, text: e?.textContent || '', href: e?.querySelector('a')?.href || '' }; });

{
  const p = await visit({ list: LIST });
  const s = await line(p);
  ok(p.apiCalls.length === 0 && !s.shown, 'no ?channel=beta: no request to GitHub, no line, though a beta is listed');
  await p.close();
}
for (const lang of ['en', 'es']) {
  const p = await visit({ query: '?channel=beta', list: LIST, lang });
  const s = await line(p);
  const t = lang === 'en' ? en : es;
  ok(p.apiCalls.length === 1 && p.apiCalls[0].startsWith('/repos/example/dw1horizon/releases?'), `beta (${lang}): the release list asked once`);
  ok(s.shown && s.href === `${FAKE_REPO}/releases/tag/v0.0.17`, `beta (${lang}): the line links to the beta's release page`);
  ok(s.text === t['beta.banner'].replace('{tag}', 'v0.0.17').replace('{link}', t['beta.link'].replace('{tag}', 'v0.0.17')), `beta (${lang}): the page's language`);
  await p.close();
}
{
  const p = await visit({ query: '?channel=beta', list: [rel('v0.0.5'), rel('v0.0.4')] });
  ok(!(await line(p)).shown && p.apiCalls.length === 1, 'promoted: stable is the newest, no line');
  await p.close();
}
for (const [what, opts] of [['a withdrawn and a draft newer release', { list: [rel('v0.0.7', { draft: true }), rel('v0.0.6', { name: 'v0.0.6 (withdrawn)' }), rel('v0.0.5')] }],
  ['the list refused', { list: { message: 'rate limit' }, status: 403 }]]) {
  const p = await visit({ query: '?channel=beta', ...opts });
  ok(!(await line(p)).shown, `?channel=beta with ${what}: no line`);
  await p.close();
}
await b.close();
fs.rmSync(profile, { recursive: true, force: true });
console.log(failed ? `${failed} FAILED` : 'all ok');
process.exit(failed ? 1 : 0);
