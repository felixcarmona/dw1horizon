// web/test (not deployed): the page's Discord invite (LINKS.discord in js/app.js) must be a permanent one.
//
//   node web/test/links.mjs [--live URL]
//
// Asks Discord about the invite: it fails when the invite no longer exists or carries an expiry date (the menu's
// default invite lasts 7 days; the page needs one made with "never expire" and no use limit). --live URL reads the
// link from a served page's js/app.js instead of this checkout's. The invite the project's server hands out
// (LINKS.discordNow, kept alive by server/discord-invite) is checked the same way. A network failure or a rate limit
// is a warning, not a failure: only Discord's own answer about an invite decides.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const live = process.argv.indexOf('--live');
const source = live < 0 ? fs.readFileSync(path.join(ROOT, 'js/app.js'), 'utf8')
  : await (await fetch(new URL('js/app.js', process.argv[live + 1]), { cache: 'no-store' })).text();
const code = /discord:\s*'https:\/\/discord\.gg\/([A-Za-z0-9-]+)'/.exec(source)?.[1];
if (!code) { console.log('FAIL no discord.gg invite in LINKS (js/app.js)'); process.exit(1); }

const now = /discordNow:\s*'(https:\/\/[^']+)'/.exec(source)?.[1];
let bad = 0;
bad += await check(code, 'the page\'s own invite');
if (now) {
  let kept;
  try { kept = /^https:\/\/discord\.gg\/([A-Za-z0-9-]+)$/.exec((await (await fetch(now, { signal: AbortSignal.timeout(15000) })).json()).invite)?.[1]; }
  catch (error) { console.log(`warn ${now} did not answer (${error.message}): the button keeps the page's own invite`); }
  if (kept) bad += await check(kept, `the invite ${now} gives`);
  else if (kept !== undefined) { console.log(`FAIL ${now} gives no discord.gg invite`); bad++; }
}
process.exit(bad ? 1 : 0);

// 1 when Discord says the invite is gone or expires, else 0.
async function check(code, what) {
  let answer, status;
  for (let attempt = 0; attempt < 4 && !answer; attempt++) {
    try {
      const got = await fetch(`https://discord.com/api/v10/invites/${code}?with_expiration=true`);
      status = got.status;
      if (status === 200 || status === 404) answer = await got.json();
      else await new Promise((done) => setTimeout(done, 5000 * (attempt + 1)));
    } catch (error) { status = String(error); }
  }
  if (!answer) { console.log(`warn Discord did not answer about ${what}, ${code} (${status}): not checked`); return 0; }
  if (status === 404) { console.log(`FAIL ${what}, ${code}, no longer works: ${answer.message}`); return 1; }
  if (answer.expires_at) { console.log(`FAIL ${what}, ${code}, expires on ${answer.expires_at}: use a permanent one`); return 1; }
  console.log(`ok   ${what}, ${code}, is permanent (${answer.guild?.name})`);
  return 0;
}
