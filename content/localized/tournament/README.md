# Translated tournament banners

`delta/<language>/` contains our RGB edits for the nine languages other than Simplified Chinese. The localization
step adds each delta modulo 256 to the player's banner pixels before quantization.
No full player-disc banner is a committed input.

Full authoring images live locally under ignored `build/localized-src/tournament/`.
After changing them, regenerate the deltas with
`python3 tools/localize/build.py --make-deltas` and review the resulting textures.
See [localization tools](../../../tools/localize/README.md) for input overrides.
Historical prompt helpers are authoring aids, not release build steps.

## The twenty-two new cups

`new-cups/<language>/<CUP>.png` are the banners of the cups after the original's (the Attribute, Field and
new Specialty cups; the Grade E and V-H banners are composed, below; the Champion, Ultimate and Mega
cups have no picture: their slots are blank): whole pictures, ours, 256x128 with 256 colours, colour 0 the transparent background.
`tools/cup_banners.py` packs them into `STDDAT/GRADE/NEWCUPS.BIN`. `new-cups/prompts.py` keeps the prompts they
were generated from: the English one first, with three of the translated original banners as style references,
and each language from the English one. A name that reads like the English one (Data, Vaccine) came out right
only when drawn without the English picture as a reference. `ABERRATION_CUP.png` was drawn by a script, not
generated: every language keeps the English logo pixel for pixel and only its two captions are translated.

### Composed from the player's banners

Two banners have no picture here: the build composes them from the player's own.

- **Grade E** (`ROOKIE_CUP`, cup 23, `tools/grade_e.py`): each language's Grade A banner as `tools/localize`
  makes it, captions written for E, with the last letter swapped for the E of the English GRADE and recoloured
  orange over the board of the other Grade banners. The `localize` step leaves it in
  `lang-tex/<language>/STDDAT/GRADE/GRADEE.TIM` (no disc file of its own) and `tools/cup_banners.py` puts it in
  `NEWCUPS.BIN`. A disc without translations shows the English one.
- **V-H** (`VERSION_H_CUP`, cup 44, `tools/vh_cup.py`): the V0 banner with an H built from the V1 banner's
  pipe and bolts. One picture for every language: the Version cup banners are not translated.
