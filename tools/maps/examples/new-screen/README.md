# Worked example: one new screen from a description

`cart-hall.json` (design, camera, three exits) and `art/cart-hall.png` (the finished art)
exercise the whole `tools/maps/gallery.py` pipeline: `guide`, `layout` (collision, exits,
reachability, zones image) and `screen`. It is not part of the disc: the screen it describes
(id 340, `MINE07`) is not in the game, and no build step, `screens_from` list or story source
reads this folder. It needs numpy, cv2 and the player's extracted disc (donor `TUNN02`).

```sh
python3 tools/maps/gallery.py --dir tools/maps/examples/new-screen --out build/new-screen guide cart-hall build/new-screen/guide.png
```

`tools/maps/test_gallery.py` runs all three commands into a temporary folder.
