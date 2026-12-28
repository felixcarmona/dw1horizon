// The beta channel on the page: only for a visitor who opens it with ?channel=beta (stable visitors make no request).
// The newest published release, a beta included, by the rule every surface shares (the desktop patcher, Horizon Play):
// the highest vX.Y.Z of the release list, drafts and "(withdrawn)" titles left out. When it is newer than the release
// the site serves (engine/current.json), a line links to its release page. The browser's builder and the Horizon Play
// maker keep making the stable game: a beta's files are on its release page, not on the site.
import { i18n } from './i18n.js';

const parts = (tag) => { const m = /^v(\d+)\.(\d+)\.(\d+)$/.exec(String(tag || '')); return m ? m.slice(1).map(Number) : null; };
export const newer = (a, b) => { const x = parts(a), y = parts(b); if (!x || !y) return false; for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] > y[i]; return false; };

// The tag the rule picks from a release list, or null.
export function pickBeta(list) {
  let best = null;
  for (const r of Array.isArray(list) ? list : []) {
    if (!r || r.draft || /withdrawn/i.test(r.name || '') || !parts(r.tag_name)) continue;
    if (!best || newer(r.tag_name, best)) best = r.tag_name;
  }
  return best;
}

export const wantsBeta = (search = location.search) => new URLSearchParams(search).get('channel') === 'beta';

export async function setupBeta(currentRelease, repo, { search = location.search, get = (u) => fetch(u, { headers: { Accept: 'application/vnd.github+json' } }) } = {}) {
  if (!wantsBeta(search)) return;
  const cur = await currentRelease;
  const m = /github\.com\/([^/]+\/[^/]+?)\/?$/.exec(repo || '');
  if (!m || !cur?.release_tag) return;
  const res = await get(`https://api.github.com/repos/${m[1]}/releases?per_page=6`);
  if (!res.ok) return;
  const tag = pickBeta(await res.json());
  if (!tag || !newer(tag, cur.release_tag)) return;   // no beta newer than the stable one, or it was promoted: nothing to show
  offer = { tag, href: `${repo}/releases/tag/${tag}` };
  renderBeta();
}
let offer = null;
// (renderAll runs this on every language change)
export function renderBeta() {
  const box = document.querySelector('#beta-banner');
  if (!offer || !box) return;
  const [before, after = ''] = i18n.t('beta.banner', { tag: offer.tag }).split('{link}');
  const a = Object.assign(document.createElement('a'), { href: offer.href, textContent: i18n.t('beta.link', { tag: offer.tag }), target: '_blank', rel: 'noopener' });
  box.replaceChildren(before, a, after);
  box.hidden = false;
}
