// web/test (not deployed): the page's Discord invite (LINKS.discord in js/app.js) must be a permanent one.
//
//   node web/test/links.mjs [--live URL]
//
// Asks Discord about the invite: it fails when the invite no longer exists or carries an expiry date (the menu's
// default invite lasts 7 days; the page needs one made with "never expire" and no use limit). --live URL reads the
// link from a served page's js/app.js instead of this checkout's. A network failure or a rate limit is a warning,
// not a failure: only Discord's own answer about the invite decides.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const live = process.argv.indexOf('--live');
const source = live < 0 ? fs.readFileSync(path.join(ROOT, 'js/app.js'), 'utf8')
  : await (await fetch(new URL('js/app.js', process.argv[live + 1]), { cache: 'no-store' })).text();
const code = /discord:\s*'https:\/\/discord\.gg\/([A-Za-z0-9-]+)'/.exec(source)?.[1];
if (!code) { console.log('FAIL no discord.gg invite in LINKS (js/app.js)'); process.exit(1); }

let answer, status;
for (let attempt = 0; attempt < 4 && !answer; attempt++) {
  try {
    const got = await fetch(`https://discord.com/api/v10/invites/${code}?with_expiration=true`);
    status = got.status;
    if (status === 200 || status === 404) answer = await got.json();
    else await new Promise((done) => setTimeout(done, 5000 * (attempt + 1)));
  } catch (error) { status = String(error); }
}
if (!answer) { console.log(`warn Discord did not answer about the invite (${status}): not checked`); process.exit(0); }
if (status === 404) { console.log(`FAIL the invite ${code} no longer works: ${answer.message}`); process.exit(1); }
if (answer.expires_at) { console.log(`FAIL the invite ${code} expires on ${answer.expires_at}: use a permanent one`); process.exit(1); }
console.log(`ok   the invite ${code} is permanent (${answer.guild?.name})`);
