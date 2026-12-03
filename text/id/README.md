# Indonesian

Indonesian (Bahasa Indonesia) is language ID 9, the tenth language, `LANGID.BIN` on the disc. The first-boot picker and
OPTIONS show it as INDONESIA, with a red-over-white flag and the heading BAHASA. It uses the Latin font with no extra
glyphs and runs on an original 2 MB console.

The translation follows our English text (`text/ours`), checked against the original Japanese; no disc text and no
fan-patch dialogue is used. `id` is in `CODES` in `tools/languages.py`, so every complete-coverage check covers it, and
the release recipe (`tools/derive/recipes/everything.json`) selects it. Its executable strings, labels, signs,
tournament and cup banners, curling banner and card names are made like the other languages'.

- `names.json`: executable strings and names, keyed as in `text/ours/names.json`.
- `places.json`: the place-name glossary; settle a name here before dialogue, captions or signs use it.
- `dialogue/`: script utterances, one file per zone, keyed as in `text/ours/dialogue/`.
- `../id.json`: common mod text, keyed as in `text/en.json`.

See [translating](../../docs/mods/translating.md) and [game languages](../../docs/mods/language.md).
