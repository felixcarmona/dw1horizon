#!/usr/bin/env python3
"""The Pier (screen 369, files PIER01): GREY-BOX test screen of the Net Harbor arc, for the fishing minigame only.
Everything visual is a placeholder: a flat grey picture, dark where the water is (top of the screen) and light where
the wooden pier is (bottom). The structure (tile layout, TIMs) is FRZL18's, read from the player's own disc at build
time. Reached only by the dev hook (dev/pier-hook.py).

    python3 pier.py OUT_DIR        writes OUT_DIR/PIER01.MAP, OUT_DIR/PIER01.TFS and OUT_DIR/369-pier.json
"""
import os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'what-the-island-forgot', 'maps'))
from mapbase import base_map, import_png, check_arrivals, Cam  # noqa: E402

W, H = 384, 256                  # FRZL18: 3 x 2 blocks of 128
WATER = (96, 96, 100)
PLANKS = (176, 176, 170)
PIER_U = (40, 344)               # the walkable strip, in picture pixels
PIER_V = (132, 236)
WATER_V = 118                    # the picture is water above this row


def main(out):
    from PIL import Image
    os.makedirs(out, exist_ok=True)
    m = base_map('FRZL18', 7200, 65); m.projection = 900
    cam = Cam(m)
    img = Image.new('RGB', (W, H), PLANKS)
    for v in range(WATER_V):
        for u in range(W):
            img.putpixel((u, v), WATER)
    png = os.path.join(out, 'PIER01.png')
    img.save(png)
    m.collision = [0x80] * 10000
    free = 0
    for tz in range(100):
        for tx in range(100):
            p = cam.pixel((tx - 50) * 100 + 50, (49 - tz) * 100 + 50)
            if p and PIER_U[0] <= p[0] <= PIER_U[1] and PIER_V[0] <= p[1] <= PIER_V[1]:
                m.collision[tz * 100 + tx] = 0; free += 1
    x, z = cam.world(192, 200)
    m.warps[0].update({'x': x, 'y': 0, 'z': z, 'rotation': 0, 'targetMap': -1, 'targetExit': -1})
    import_png('FRZL18', png, os.path.join(out, 'PIER01.TFS'))
    os.remove(png)
    check_arrivals(m, 'PIER01')
    open(os.path.join(out, 'PIER01.MAP'), 'wb').write(m.build())
    shutil.copyfile(os.path.join(HERE, '..', 'screens', '369-pier.json'), os.path.join(out, '369-pier.json'))
    print(f'PIER01: free tiles {free}, arrival {(x, z)}')


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
