#!/usr/bin/env python3
"""android_resume.py PC_STATE OUT --version V --disc-size N [--wide W] [--media PATH]: a PC Horizon Play resume state
made loadable by the Android app.

The Android app resumes `saves/resume.state` only when its header names the same program version (plus " W<width>"
when the wide picture is on) and the embedded disc's size, and the core loads the state only when the disc path inside
it is one it can open. A PC state is made with the disc the APK carries (its `assets/horizon.bin` copied out as
`embedded.bin` beside a cue named `embedded.cue`, so the core's title is the same), then this rewrites:
- the Horizon Play header: version and disc size;
- the core state's media path: to the app's `files/disc/embedded.cue` (the length may change: the later offsets are
  moved and the buffer keeps its size, the core's serialize size, by giving up trailing padding).
Used for the handheld live fight (docs/handoff/online-battles-plan.md 2.11).
"""
import argparse
import struct
import zipfile

ANDROID_CUE = '/storage/emulated/0/Android/data/com.dw1horizon.play/files/disc/embedded.cue'
HP_HEADER = 64           # char magic[8], version[40]; int64 disc_size, state_size
CORE_HEADER = 216        # SwanStation SAVE_STATE_HEADER (version 57)
CORE_MAGIC = b'DUCC'


def embedded_disc(apk):
    """(offset, size) of the APK's stored assets/horizon.bin: what --embedded and the header's disc size take"""
    z = zipfile.ZipFile(apk)
    i = z.getinfo('assets/horizon.bin')
    if i.compress_type != zipfile.ZIP_STORED:
        raise SystemExit('assets/horizon.bin is compressed')
    with open(apk, 'rb') as f:
        f.seek(i.header_offset)
        h = f.read(30)
    n, e = struct.unpack('<HH', h[26:30])
    return i.header_offset + 30 + n + e, i.file_size


def convert(data, version, disc_size, media=ANDROID_CUE):
    if data[:8] != b'HPRESUME':
        raise SystemExit('not a Horizon Play resume state')
    state_size = struct.unpack('<q', data[56:64])[0]
    core = bytearray(data[HP_HEADER:HP_HEADER + state_size])
    if core[:4] != CORE_MAGIC:
        raise SystemExit('the core state does not start with its header')
    f = list(struct.unpack('<12I', core[168:CORE_HEADER]))
    name_len, name_at = f[0], f[1]
    new = media.encode()
    delta = len(new) - name_len
    rest = core[name_at + name_len:]
    if delta > 0:
        if any(rest[len(rest) - delta:]):
            raise SystemExit('no padding left at the end of the core state for the longer path')
        rest = rest[:len(rest) - delta]
    else:
        rest = rest + bytes(-delta)
    for k in (7, 11):   # offset_to_screenshot, offset_to_data
        if f[k] > name_at:
            f[k] += delta
    f[0] = len(new)
    core[168:CORE_HEADER] = struct.pack('<12I', *f)
    core = core[:name_at] + new + rest
    assert len(core) == state_size
    head = bytearray(HP_HEADER)
    head[:8] = b'HPRESUME'
    v = version.encode()
    if len(v) >= 40:
        raise SystemExit('version too long for the header')
    head[8:8 + len(v)] = v
    head[48:64] = struct.pack('<qq', disc_size, state_size)
    return bytes(head) + bytes(core)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('state')
    ap.add_argument('out')
    ap.add_argument('--version', required=True, help="the APK's HORIZON_VERSION (build_apk.py --version)")
    ap.add_argument('--disc-size', type=int, help='the embedded disc size (default: from --apk)')
    ap.add_argument('--apk', help='the APK with its disc embedded, for the disc size')
    ap.add_argument('--wide', type=int, default=0, help="the app's wide width when its wide picture is on (0: off)")
    ap.add_argument('--media', default=ANDROID_CUE)
    a = ap.parse_args()
    size = a.disc_size or (embedded_disc(a.apk)[1] if a.apk else None)
    if not size:
        raise SystemExit('give --disc-size or --apk')
    version = f'{a.version} W{a.wide}' if a.wide else a.version
    with open(a.state, 'rb') as f:
        out = convert(f.read(), version, size, a.media)
    with open(a.out, 'wb') as f:
        f.write(out)
    print(f'{a.out}: {version}, disc {size}, media {a.media}')


if __name__ == '__main__':
    main()
