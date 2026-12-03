#!/usr/bin/env python3
"""The previews of the online map menu (Horizon Play --online-previews DIR): each arena screen's background, from the
player's own disc data (extracted/ and the build's maps, as `dws slots` reads them), shrunk to fit 256 x 192 and written
as DIR/screen-NNN.bmp (24-bit, what SDL_LoadBMP reads). Made at build time (python3 -m tools.dev build, stage "online
previews"), never committed: the pictures are the disc's art.

  python3 tools/online/previews.py OUT_DIR [SCREEN...]    (no SCREEN: every screen of tools/online/arenas.txt)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))

W, H = 256, 192


def arena_screens():
    rows = [l.split('#')[0].strip() for l in open(os.path.join(ROOT, 'tools/online/arenas.txt'), encoding='utf-8')]
    return sorted({int(r.split(':')[0]) for r in rows if r})


def preview(screen):
    """the screen's background (day palette) as an RGB image (tools.image), fitted into W x H"""
    import dwmap
    from tools.image import Image
    from tools.dws import backend
    src = backend.map_source(screen)
    if not src:
        raise RuntimeError(f'screen {screen}: no map')
    src = os.path.join(ROOT, src)
    m = dwmap.MapFile(open(src, 'rb').read())
    tp = dwmap.find_tfs(src) or (dwmap.original_file(src) or src)[:-4] + '.TFS'
    t = dwmap.TfsFile(open(tp, 'rb').read())
    w, h, idx = t.image_indices(m)
    pal = t.palette_rgb(0)
    img = Image.frombytes('RGB', (w, h), bytes(b for row in idx for v in row for b in pal[v]))
    k = min(W / w, H / h)
    return img.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)


def write_bmp(img, path):
    """a 24-bit BMP (bottom-up rows, BGR, each row padded to 4 bytes): what SDL_LoadBMP reads"""
    import struct
    w, h = img.size
    rgb = img.convert('RGB').tobytes()
    pad = b'\0' * (-w * 3 % 4)
    rows = []
    for y in range(h - 1, -1, -1):
        row = bytearray(rgb[y * w * 3:(y + 1) * w * 3])
        row[0::3], row[2::3] = row[2::3], row[0::3]
        rows.append(bytes(row) + pad)
    pixels = b''.join(rows)
    head = struct.pack('<2sIHHI', b'BM', 54 + len(pixels), 0, 0, 54)
    info = struct.pack('<IiiHHIIiiII', 40, w, h, 1, 24, 0, len(pixels), 2835, 2835, 0, 0)
    with open(path, 'wb') as f:
        f.write(head + info + pixels)


def main(argv):
    if not argv or argv[0].startswith('-'):
        print(__doc__)
        return 2
    out = argv[0]
    screens = [int(s) for s in argv[1:]] or arena_screens()
    os.makedirs(out, exist_ok=True)
    for s in screens:
        p = os.path.join(out, f'screen-{s:03d}.bmp')
        write_bmp(preview(s), p)
        print(p)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
