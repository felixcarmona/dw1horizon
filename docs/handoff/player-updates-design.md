# Player updates: from one release to the next without the source discs

Status: design, written 2026-11-30. Implementation follows this file.

## Goal

A player who made a disc with the patcher (or got an installer, APK or app with the disc inside) can move to a newer
release from inside Horizon Play: no source discs, no patcher run. Moving from 0.0.12 to 0.0.15 works by itself.
Saves are never touched.

The first release that can do it is the first one with this code. Installs made by earlier releases (0.0.11 and before)
can only show the existing "NEW VERSION" notice and send the player to the patcher once; after that one run they
update by themselves.

## What was measured (2026-11-30)

Discs built from the tags v0.0.10 and v0.0.11 (938 MB each, same base):
`zstd -19 --long=31 --patch-from=OLD NEW` gives **4.7 MB** (48 s), applies in 1.1 s and reproduces NEW byte for byte.
The whole disc compressed is 236 MB. Moving sectors do not enlarge the delta.

## Pieces

### 1. The delta: one per output disc

The patcher's output depends on the base disc the player owns (`us`, `de`, `es`, `eu`, `fr`, `it`, `jp1`) and on the
source variant (`dw3-us`), so there is no single "disc of release N". A delta is therefore keyed by the **SHA-1 of the
whole disc `.bin`** it starts from, never by base name. The player hashes its disc (about 3 s) and looks the hash up.

The release machine owns every source disc, so it is the only place the deltas can be made. The cut already builds the
output of every base to record its SHA-1 in the manifest; the new step keeps those discs and, for each one, diffs it
against the same base's disc of the previous release.

`tools/update/make_update.py` (standard library plus the `zstd` command):

```
make_update.py add --prev-manifest horizon-update.json --from-version 0.0.12 --from-disc BASE.bin \
                   --to-version 0.0.13 --to-disc BASE.bin --out DIR
make_update.py check horizon-update.json DIR     # every edge applies and reproduces its target
```

`add` writes `DIR/update-<from_sha1_12>-<to_sha1_12>.zst` and adds an edge to the manifest. It can be called once per
base and per version; the manifest accumulates edges for every release.

### 2. The manifest: `horizon-update.txt`

A release asset, plain lines (the player has no JSON parser and needs none). One manifest per release, holding every
edge ever published, so the newest one is all a player needs.

```
horizon-update 1
latest 0.0.13
edge <from_sha1> <to_sha1> <to_version> <asset_name> <size> <sha256> <tag>
...
player <platform> <asset_name> <size> <sha256>
...
```

- `edge`: applying `asset_name` (a zstd patch-from, window log 31) to a disc with SHA-1 `from_sha1` gives a disc with
  SHA-1 `to_sha1`; the asset lives in the release `tag`; `to_version` is that release's X.Y.Z.
- `player`: the program of the latest release for `platform` (`windows`, `macos`, `linux`, `android`), as one archive
  that replaces the program and nothing else (below).
- To go from disc H to the latest: follow edges from H, breadth first, until the disc is one whose release is
  `latest`; no edge means "not updatable here" (a disc that is not one of ours, a variant never published): the player
  says so and offers the website. A later release may also publish a direct edge across several versions; the player
  takes the shortest path, so chaining and shortcuts need no change in the player.
- Every file has its SHA-256 and every disc its SHA-1; nothing is used that does not match.

### 3. The player

New files `tools/player/update.c` and `update.h`, used by the menu and, on Android, by the Java side through JNI.

1. **Check** (exists today: the latest-release request, at every start and every 6 hours while the program runs; a
   release found later shows the screen once more, and LATER holds it until a newer one or 24 hours of running):
   when a newer release is found, the existing notice gets a third
   card, UPDATE (the website card stays for players with no path).
2. **Plan**: download `horizon-update.txt` (the asset of the latest release), find the path from this disc's SHA-1.
3. **Space check**: one disc beyond the current one (a disc is 938 MB), the biggest patch, the player archive three
   times and 64 MB. Not two discs for a chain: each step commits (below).
4. **Apply**, for each edge in order: download the asset to a `.part` file, verify its SHA-256, then stream `zstd`
   decompression with the current disc **mapped read-only as the reference prefix** and the output written to a new
   file beside it; verify the output's SHA-1. **Each verified step commits**: the current disc is renamed aside, the
   new one renamed into its place, and only then the old one deleted (a crash leaves one of the two as the disc, never
   none). The next step starts from the disc just committed, so the peak is two discs plus the current patch, never
   three. A failure or a cancel at step k leaves the player on the disc of step k-1, playable; the error screen says
   which version it reached, and a retry plans again from the disc's SHA-1 and goes on from there. Needs the 64-bit
   decoder with `windowLogMax` 31; the mapped reference costs address space, not memory. (Desktop: the game is saved and
   unloaded when UPDATE starts, because a disc cannot be replaced while the emulator holds it; afterwards, done, failed
   or LATER, the program starts again on the disc it has.)
5. **Program**: download the platform's `player` archive, verify SHA-256, unpack to a staging folder.
6. **Swap** (platform specific, below) of the program files only, after the last disc step; the disc is already in
   place, so for a moment the new disc may run under the old program (the player reads every one of our discs).
7. **Restart** into the new program. On an error the screen says what failed and which version the disc reached;
   that disc keeps working.

Network: nothing new in the stack. Windows WinHTTP, macOS and Linux `curl` (already required by the notice), Android
`HttpsURLConnection` in Java (already has `INTERNET`). Downloads resume from the `.part` file with `Range`.

The one-time progress screen is drawn by the overlay (bar, current step, cancel). Its strings are English capitals
only, in the menu's own table (the menu's font has no other letters); the Android screen is Java and has English and
Spanish strings in `res/values*`.

### 4. Platforms

| | Disc lives | Update of the disc | Update of the program |
|---|---|---|---|
| Windows (setup exe) | `<install>/<name>.bin`/`.cue` | new `.bin.new`, renamed over (the `--unpack` pattern) | the running `horizon-play.exe` is renamed to `.old` (allowed while it runs), the new files written, `.old` removed at the next start |
| Linux (`.run`, tarball) | install folder | as Windows | files replaced in place (an unlinked running binary is fine); `.so` and `system/` too |
| macOS (`.app`) | `Contents/Resources/<name>.bin` | as Windows | the files inside the bundle are replaced and the app **re-signed ad hoc** (`codesign --force --deep -s -`), as the patcher already does on the player's Mac; then `open` |
| Android | **inside the APK** (`assets/horizon.bin`) | see below | the new template APK is installed over the old one |

#### Android

Implemented in `UpdateActivity`/`Updater`/`UpdateProvider` (Java) and `update_android.c` (JNI, `libhorizonupd.so`); the
notice's UPDATE card calls `HorizonActivity.startUpdate`. The marker `files/disc/updated` says the app plays
`files/disc/horizon.bin` (the old APK keeps playing its embedded disc until the new template replaces it).

The disc is inside the signed APK and cannot change. The first update therefore **moves the disc out**:

1. The patch is applied with the APK's `assets/horizon.bin` (at its recorded offset) as the reference; the new disc is
   written to `files/disc/horizon.bin`, the file the template APK already reads when no disc is inside it.
2. The template APK (`Horizon-Play.apk`, a release asset, 2 MB) of the new release is downloaded, verified, and handed to
   the system installer (`ACTION_VIEW` on a content URI served by `UpdateProvider`, a small read-only provider that
   stands in for androidx's `FileProvider` (no support libraries); the app declares `REQUEST_INSTALL_PACKAGES`;
   Android asks the player once to allow installs from this app, then to confirm).
3. It installs over the old APK because it is signed with the project's shared key (`tools/patcher/android-key.json`),
   so the saves stay, the 938 MB the old APK held are freed, and the new app starts on the disc in `files/disc`.

Later updates on Android patch `files/disc/horizon.bin` in place (new file, rename) and install the new template APK.
Peak storage during the first update is the old APK plus the new disc (about 1.9 GB); the space check says so before it
starts. If the installer is cancelled, the new disc stays and the next attempt skips straight to the install.

The template APK in releases must be signed with the shared key (checked in CI: the patcher's `apk.py` signature check
on `Horizon-Play.apk`). The release already attaches it.

### 5. Release changes

- `player.yml` also publishes `Horizon-Play-Windows.zip` and `Horizon-Play-macOS-app.zip`-style archives that hold only
  the program (the `player` lines of the manifest point at them; the existing names keep working).
- The cut (tools/release.py, run by hand on the release machine) calls `make_update.py add` for every output disc it
  built and the previous disc of the same base, then `check`, then uploads `horizon-update.txt` and the `.zst` files
  with the other assets. The previous release's discs are kept in a local cache folder so the next cut can diff against
  them; a base with no cached previous disc is built from the previous package once (slow, one time) or gets no edge.
- `tools/update/make_update.py check` is part of the cut's gate: every edge must apply on the cached disc and give the
  recorded SHA-1.

### 6. Safety

- Nothing is executed from the download; every file is hashed before use and the `.zst` is only read by the decoder.
- The manifest is trusted as much as the release (same origin as the program itself). It is not signed in this
  version; the SHA-1/SHA-256 only guard against corruption and a wrong base. A signed manifest is a later step.
- The swap keeps the old disc until the new program has run; a failed first start of the new program is not rolled back
  automatically in this version (the player can run the patcher), a note for later.

## Tests

- `tools/update/test_make_update.py`: tiny synthetic discs, path finding (chain, shortcut, no path), wrong hash refused.
- `horizon-play --update-selftest MANIFEST DIR`: applies a manifest against a local folder (no network) and checks the
  result; used by CI on all three desktop systems with a synthetic 16 MB "disc".
- Windows/Linux/macOS swap: scripted in CI with a fake install folder.
- Android: the Java download and the install intent are exercised on a device (the handheld on the LAN); the apply step
  is the same C code as the desktop and is covered by the self-test.
