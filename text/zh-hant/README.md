# Traditional Chinese (Hong Kong)

Generated from `text/zh-hans/` (and the `zh-hans.json` bank beside each mod) by
`tools/chinese_convert.py`: OpenCC `s2hk` plus the small override list in that script
(Hong Kong wording: 數碼暴龍, 檔案城/檔案島, 軟碟/磁碟/光碟). Do not edit these files by
hand: change the Simplified source or the overrides and regenerate
(`--check` fails when they drift). OpenCC is an authoring tool only, never a build dependency.

`catalog.json` holds the baked-label wording of `tools/localize/chinese_catalog.py`, converted
the same way, so the glyph repertoire covers it. Species spellings are mechanical conversions of
the Simplified encyclopedia names and need native Hong Kong review.

The fonts are Fusion Pixel `zh_hk` subsets (`tools/font/chinese-hant*.json`); this variant is
not registered as a playable language yet.

```sh
python3 -m tools.chinese --language zh-hant audit --layout
python3 -m tools.chinese --language zh-hant font build/zh-hant/FONTZH.BIN
```
