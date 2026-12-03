// Numeric release filtering, without a browser.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { releasedVersions, compareVersions } from '../js/changelog.js';
import { LANGS } from '../js/i18n.js';
const versions = ['1.0.0', '0.1.0', '0.0.10', '0.0.9', '0.0.1'].map((version) => ({ version }));
assert.deepEqual(releasedVersions(versions, 'v0.0.9').map((v) => v.version), ['0.0.9', '0.0.1']);
assert.deepEqual(releasedVersions(versions, 'v0.0.10').map((v) => v.version), ['0.0.10', '0.0.9', '0.0.1']);
assert.deepEqual(releasedVersions(versions, 'v0.0.0'), []);
for (const missing of [undefined, null, '', 'invalid']) assert.deepEqual(releasedVersions(versions, missing), versions);
assert.equal(compareVersions('v1.0.0', '0.99.99'), 1);
assert.equal(compareVersions('0.1.0', 'v0.1.0'), 0);
// every release has its notes in every page language: a missing one silently shows English
const log = JSON.parse(fs.readFileSync(new URL('../content/changelog.json', import.meta.url), 'utf8'));
for (const v of log.versions) for (const lang of LANGS) assert.ok(v[lang], `changelog ${v.version} has no ${lang} notes`);
console.log('all ok: numeric changelog release filtering');
