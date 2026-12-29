# maps/foreground

One JSON per screen with cut-outs, named after the screen file (`PLAZ01.json`, `COVE01.json`, `BRKW01.json`, `GALR01.json`): the pieces from `../../art/foreground/`,
where each sits in the picture and the pixel where it meets the ground, plus, on the Plaza, `depth_planes` (the size of the bands the depth
is split into).
`../harbor.py` applies them at build time with `tools/maps/foreground_depth_a.py`.
