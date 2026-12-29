# art

The pictures of Net Harbor's nine port screens, at their final size (the donor screen's blocks x 128 px). `maps/harbor.py`
imports each one over its donor's tile layout at build time; the evening and night palettes are derived from the donor's
own the way `tools/dwmap.py import-png` does.

| File | Screen | Size |
|---|---|---|
| `dock.png` | 300 Dock | 768x640 |
| `plaza.png` | 301 Plaza | 768x640 |
| `tavern.png` | 302 Tavern | 512x384 |
| `tavern-anchor.png` | 302 Tavern, the anchor on the wall after the party: the rectangle that holds it, at (104, 58) | 68x88 RGBA, opaque |
| `shipyard.png` | 303 Shipyard | 640x512 |
| `reef.png` | 304 Reef, high tide | 640x768 |
| `reef-low-tide.png` | 304 Reef, low tide: the part of the low-tide picture that differs, at (308, 152) | 332x616 RGBA |
| `cave-mouth.png` | 305 Cave Mouth | 896x512 |
| `grotto.png` | 306 Grotto | 640x512 |
| `breakwater.png` | 307 Breakwater | 640x768 |
| `gallery.png` | 308 Gallery | 896x512 |

The pictures are made for this mod (generated pictures, accepted as they are) and are not changed by hand: the build only
quantises them to the screen palette, keys the near-black surround of the two interiors (Tavern and Shipyard) to pure
black, and cuts pieces out of them by mask.

- `reef-low-tide.png` keeps the low-tide picture's pixels; its alpha is the mask of where the two tide pictures differ
  (wet sand, the shallows), closed and grown so its edge falls where they agree. It is shown over the high-tide picture
  as hidden map objects that the Reef's script shows while the sea is out.
- `tavern-anchor.png` is the same mechanism for the anchor Hookmon hangs back on the Tavern wall: the rectangle keeps the
  accepted picture's pixels with the anchor in them (outside it the Tavern is `tavern.png` untouched), cut into three
  hidden map objects at background depth from one palette shared with the Tavern; the Tavern's script shows them when the
  party puts the anchor back and every time the screen is entered with the peace made (`src/tavern.py`). The anchor sits
  on the wall behind the bar, so it is behind every character and needs no depth of its own. The Tavern has a single
  palette (an interior), so the piece changes with the hour exactly as the room does: not at all.
- `foreground/PLAZ01-*.png`: the Plaza's market stand, scale and bell, cut with SAM (`tools/maps/cutout.py`) from the
  full-resolution picture; only their alpha is used, the pixels come from the imported background
  (`maps/foreground/PLAZ01.json`, `tools/maps/foreground_depth_a.py`).
