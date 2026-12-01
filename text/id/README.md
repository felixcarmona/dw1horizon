# Indonesian

Indonesian (Bahasa Indonesia) is language ID 9, the tenth language, `LANGID.BIN` on the disc. The first-boot picker and
OPTIONS show it as INDONESIA, with a red-over-white flag and the heading BAHASA. It uses the Latin font with no extra
glyphs and runs on an original 2 MB console.

The translation is in progress. It follows our English text (`text/ours`), checked against the original Japanese; no
disc text and no fan-patch dialogue is used. Until it is complete, `id` is listed in `DRAFTS` in `tools/languages.py`
and the coverage checks that require a complete translation skip it. Dialogue keys this folder lacks are read from our
English (`tools/dws/textbank.py`); the release recipe does not select `id` yet, because its executable strings,
translated textures and signs are still to be made (the cup banners use the English art meanwhile,
`tools/cup_banners.py` `STAND_IN`).

- `names.json`: executable strings and names, keyed as in `text/ours/names.json`. The language picker's own strings are
  done.
- `places.json`: the place-name glossary; settle a name here before dialogue, captions or signs use it.
- `dialogue/`: script utterances, one file per zone, keyed as in `text/ours/dialogue/`.
- `../id.json`: common mod text, keyed as in `text/en.json`.

See [translating](../../docs/mods/translating.md) and [game languages](../../docs/mods/language.md).
