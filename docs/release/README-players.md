# Digimon World: Horizon - how to install it

This mod changes Digimon World (PlayStation). It does **not** include the game: you supply **your own four discs** and patch your copy of Digimon World, and the patcher makes a new, modded disc image. Your original file is never changed.

The release is the "everything" version: every feature of the mod, the story mod *What the island forgot*, English, Spanish, Brazilian Portuguese, French, German, Italian, Japanese and Catalan, and every new Digimon (the OPTIONS menu chooses).

There are three ways to make the disc, all with the same four discs and the same checks:

- the browser builder at [dw1horizon.com](https://dw1horizon.com): nothing to install, and after the build it can
  also make an Android, Windows, Mac or Linux installer with Horizon Play and your disc inside;
- the desktop app, Horizon Patcher, for Windows, macOS and Linux: no Python needed (below);
- the command-line patcher in this package, with Python (from "Bring your own disc" on).

## The desktop app

1. From [dw1horizon.com](https://dw1horizon.com) (the "Recommended" card, above the browser builder) or the release page
   on GitHub, download `Horizon-Patcher-Windows.zip`, `Horizon-Patcher-macOS.zip` (one app
   for Apple silicon and Intel Macs) or, from the release page, `Horizon-Patcher-Linux-x86_64.tar.gz`, and unpack it. On Windows keep the whole `Horizon Patcher` folder together and
   open `Horizon Patcher.exe` in it.
2. Add your four discs: "Add discs..." takes several files at once and puts each in its game's place, or use
   "Choose..." next to a game. The `.cue` or the `.bin` both work. The app checks each disc as you add it and
   remembers them for next time (if you move or change a file, it asks for it again).
3. Press "Build my disc". The first time, the app downloads the latest release from GitHub (about 90 MB) and checks
   every file of it; then it builds your disc, showing the step, the percentage and about how long is left. Stop
   stops it and writes nothing. The new disc goes into a `patched` folder next to your Digimon World disc ("Change..."
   picks another folder); "Open the folder" shows it.

The app only goes on the internet when you press Download, "Check for a new release" or Build, and then only to
download the release from GitHub. Your discs never leave your computer. No internet? "Use a package file..." takes a
`horizon-package.tar.gz` downloaded elsewhere (put its `horizon-checksums.json` next to it so the app can check it).

**The first time you open it.** The app is not yet signed with a certificate your system knows, so it warns you
before the first start:

- Windows: "Windows protected your PC" (SmartScreen). Click **More info**, then **Run anyway**.
- macOS: "Horizon Patcher cannot be opened because Apple cannot check it" or "is damaged". Right-click (or
  Control-click) the app, choose **Open**, then **Open** again. On macOS 15 and later that may not offer Open: try to
  open the app once, then go to **System Settings > Privacy & Security**, scroll down and click **Open Anyway** next to
  Horizon Patcher, and confirm. If macOS still says the app "is damaged", run `xattr -dr com.apple.quarantine
  "/path/to/Horizon Patcher.app"` in Terminal.

Releases whose app is signed (and, on macOS, notarized) open without these steps.

The app keeps its settings and the downloaded release in `%APPDATA%\Horizon Patcher` and `%LOCALAPPDATA%\Horizon
Patcher` on Windows, `~/Library/Application Support/Horizon Patcher` on macOS. It needs the same disk space as
below (about 2 GB free for the temporary files, 1 GB where the new disc goes) and checks before it starts. If
something goes wrong it says why in the window (the same messages as in the table at the end) and "Open the log"
shows the details.

The rest of this page is the command-line release.

## Language beta

The new translations are beta drafts with partial editorial review. They need
contextual linguistic and in-game review. This is our own Japanese adaptation
from our Spanish text; it does not reuse the original Japanese script. Catalan
is translated directly from our Spanish. The first launch asks for a language
with native names and flags when no saved preferences exist. Saving remembers
it; OPTIONS can change it later. Without a saved game it asks again on restart.

## Quick care controls

In the field, press **Square** when the pink Square badge is available to open
quick care, even when your partner is far away. Opening the list does not use an
item: choose an entry and confirm to give it. Circle with JAPANESE CONTROLS on,
or Cross with it off, talks to people and interacts with machines and objects.
Square keeps its existing uses inside menus and battles, including evolution
requirements, Item Bank `all`, and the finisher.

The badge appears beside the lower-right need bubble when you have an item or
command that can help now. A need still shows its bubble when you lack the item,
but there is no care badge. With no current need or available action, no badge appears.

## Bring your own disc

You need a copy of one of these discs, dumped from your own disc as a `.bin` + `.cue` (raw image, "MODE2/2352"),
exactly as listed on redump.org. The patcher recognises which one you have and checks it.

| Disc | Serial | redump.org | SHA-1 of the `.bin` |
|---|---|---|---|
| Digimon World (USA) (also the Greatest Hits disc) | SLUS-01032 | http://redump.org/disc/14957/ | `5611645da66183e30d11fb6c11a2784ff47e1fdb` |
| Digimon World (Europe) | SLES-02914 | http://redump.org/disc/4264/ | `9c2922445280309f3d9c62bb70b57d6ad6da015a` |
| Digimon World (France) | SLES-03435 | http://redump.org/disc/28228/ | `adfaa62f6756d1e363c50bd414d60a45f1f864b2` |
| Digimon World (Germany) | SLES-03434 | http://redump.org/disc/3059/ | `408fa08bf1b8a72f421d6caa02f146cf43513133` |
| Digimon World (Spain) | SLES-03436 | http://redump.org/disc/10761/ | `b90a8efa596771ad84f678d64786fcc5fdd65889` |
| Digimon World (Italy) | SLES-03437 | http://redump.org/disc/46143/ | `1478a99829fe3c385d8b342ced861f1fa1be3188` |
| DigimonWorld (Japan) (Rev 1) | SLPS-01797 | http://redump.org/disc/37502/ | `1d10389deee8c9849136623785c256071f2f9473` |

The first Japanese pressing (the disc before Rev 1) does not work: some of its models, effects and maps differ from
every other release. Already-modified copies (another patch or hack applied), trimmed images and conversions
that change the raw sectors do not work either. The mod's features and selected translations are shared across bases.
Opening movies and some title artwork keep your disc's regional content.

The package contains build tools, authored changes and binary differences applied to
files from your own discs. Models, maps, scripts and sound banks are rebuilt locally;
program files use differences against your regional disc. Every result is checked
against the release hashes. Reconstruction and checksum equality do not establish
copyright provenance: the package's publication audit must pass before distribution.
See the source repository's patcher guide for the audit's scope and remaining limits.

Single-disc, unencrypted PSP `.pbp` images also work in the desktop app and command-line patcher,
for all four games. They must contain the same raw sectors as a supported dump. Conversion uses
at least 700 MB of free cache space in the app (temporary space for the CLI), in addition to the
build space below. Conversions are reused during the session and deleted on exit. Multi-disc or
encrypted PBPs are unsupported. The desktop app and CLI also accept CD-ROM v5 `.chd` images
using CD zlib/LZMA or plain zlib/LZMA/uncompressed hunks. Tracks are concatenated into one raw
BIN, with CHD padding and subcode removed. Parent CHDs, older headers, cooked tracks and FLAC
(`cdfl`) hunks require conversion with `chdman extractcd` first. CHD conversions use the same
temporary space, session cache and cleanup as PBP. The browser still requires `.bin`/`.cue` for CHD.

## What you need

1. Your Digimon World `.bin` and `.cue` (see above), plus your **Digital Card Battle**, **Digimon World 2** and
   **Digimon World 2003 (Europe) or Digimon World 3 (USA or Japan)** image.
   See the [generated supported-release matrix](../data/source-releases.md). The imported Digimon are generated from these images on your computer.
2. **Python 3.10 or newer** (tested with 3.10, 3.11, 3.12 and 3.14).
   Install it from [python.org](https://www.python.org/downloads/) or your operating
   system's package manager. On Windows, tick **Add python.exe to PATH**.
3. The patcher and bundled replay use only Python's standard library; no
   additional Python packages are required.
4. Several GB of free disk space for the output image and temporary build files,
   plus about 2 GB of memory. Output size depends on the release; temporary files
   are removed after the build.
5. A PlayStation emulator that loads `.cue` files, for example DuckStation or PCSX-Redux.

## Step by step

1. Unzip the release into a folder. It contains `dwpatch.py`, `discformats.py`, `isowriter.py`, `manifest.json`,
   `everything.dwp`, the `bases` and `bundle` folders, `audit.txt` and this README. Keep them together.
2. Open a terminal in that folder:
   - Windows: open the folder, click the address bar, type `cmd` and press Enter.
   - macOS: right-click the folder in Finder, "New Terminal at Folder".
   - Linux: right-click, "Open in Terminal".
3. Run (put the path to **your** `.cue`, `.bin`, `.chd` or `.pbp` between the quotes; you can drag the file into the terminal
   window to paste its path):

   ```
   py dwpatch.py apply "C:\Games\Digimon World (USA).cue" --source-disc "dcb=C:\Games\Card Battle.bin" --source-disc "dw2=C:\Games\World 2.bin" --source-disc "dw2003=C:\Games\World 2003.bin"
   ```

   On macOS and Linux type `python3` instead of `py`.

   Replace all four paths with your own files. Keep the three `--source-disc` options: the patch contains our model
   edits, and the patcher applies them to models converted from your own discs.
4. Wait. A progress bar shows what is being done and about how long is left:

   ```
   Digimon World Mod (everything): patching Digimon World (USA).bin
   [############..................]  41%  building the new maps  1:12 so far, about 1:45 left
   ```

   It checks your disc, reads the files it needs from it, builds the modded files (the Digimon models, the maps, the
   story, the translated images...), writes the new disc and checks it. How long it takes depends on your processor;
   converting the 175 imported Digimon adds several minutes to the earlier releases' build time. At the end:

   ```
   [##############################] 100%  done in 2:55

   Done. Load this file in your emulator:
     C:\Games\patched\Digimon World Mod (everything).cue
   (and keep Digimon World Mod (everything).bin next to it; what was done is in Digimon World Mod (everything).log)
   ```

5. Open that `.cue` in your emulator. Keep the `.bin` next to the `.cue`.

The modded disc goes into a `patched` folder next to your disc. Want it somewhere else? Add `-o FOLDER`:
add `-o "C:\Games\Modded"` to the command above.

Every detail of what was done (each step, its time, the checks) is written to a `.log` file next to the modded disc.
`--verbose` shows those details on the screen instead of the bar.

## If something goes wrong

The patcher stops, says why, and says where the log is. Nothing is written over your disc, and a modded disc is only
written once every file has been checked.

| Message says | What to do |
|---|---|
| "is not a clean ... disc" | Your copy was changed (another patch or hack, a save or cheat tool) or is a bad dump. Use an untouched dump of your disc; it must match its redump.org page (table above). |
| "has ... bytes" / "looks like the right game but a different or modified dump" | The image was trimmed, padded or patched. Make a clean dump. |
| "the first pressing of SLPS-01797" | That Japanese disc cannot be used (see "Bring your own disc"); any other release can. |
| "is Digimon World 2" / another game, or "This release needs one of: ..." | Use one of the discs in the table above. |
| "is a 2048-byte-per-sector ISO" | Dump the disc again as `.bin`/`.cue` (raw, 2352 bytes per sector). |
| "CHD not supported" / "is a CHD" (browser) | Convert it to `.bin`/`.cue` with `chdman extractcd -i game.chd -o game.cue`. |
| "is a 7z archive" / "is a zip archive" ... | Extract it to `.bin`/`.cue` first. |
| "the cue sheet names 2 files" | Digimon World is one data track: use a redump-style single `.bin`. |
| "points to ..., which does not exist" | The `.cue` names a `.bin` that is not there: rename the `.bin` back, or edit the `.cue`. |
| "needs Python 3.10 or newer" | Install a newer Python from python.org or your operating system's package manager. |
| "is damaged" (about `everything.dwp`) | Download the release again. |
| "came out different from the release" / "building the files from your disc failed" | The `bundle` folder was changed or is incomplete: unzip the release again and use the `dwpatch.py` that came with it. If it happens again, send us the `.log` file. |
| "the output would overwrite your original disc" | Choose another folder with `-o`. |
| "No space left on device" | Free some disk space (see step 4 of "What you need") and run it again. |
| `py` / `python3` is not recognised | Install Python (step 2 of "What you need") and, on Windows, tick "Add python.exe to PATH". |

To check your disc without patching: `py dwpatch.py check "Digimon World (USA).cue"`.

## Frame rate

AUTO adjusts drawing to the current scene, trying 60, then evenly spaced 30
and 20 frames per second as needed. It works without a CPU overclock. A faster
emulated CPU (for example 250%) can help sustain higher rates if your device
keeps up. FRAME RATE in title OPTIONS defaults to AUTO; choose 60 or 20 to
override it. Forced 60 may show fewer frames when a scene is too costly.
Logic and controls remain at 20 Hz; smoothing shows the picture up to 50 ms
later. Extra RAM does not choose the frame rate. At Press Start, the game shows
an enhancement popup only if it detects 8 MB RAM or a fast CPU; a standard
2 MB, normal-CPU boot leaves the title clear. Older saves start on AUTO.

## Saves

Use the emulator's memory cards as usual. Published Horizon saves are checked for compatibility during release packaging.
Keep a copy of your memory card before switching builds. Emulator save states
hold the old executable and cached disc offsets; boot the new disc and load a
memory-card save instead.

Saves from 0.0.7 load in 0.0.8. New saves use one memory-card block; older
two-block files still load and retain their allocation. Back up your card before
updating. Revised technique lists preserve learned techniques, but removed
selections may be replaced or unequipped. BlackKingNumemon has ambiguous old
selections that are cleared rather than guessed. Check equipped techniques after
Continue. Saves written by 0.0.8 must not be loaded with older versions; older
VS loaders also cannot safely read the revised registrations.
