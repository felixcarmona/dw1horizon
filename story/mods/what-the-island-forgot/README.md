# What the island forgot

Horizon's story mod, in the Python story language (`docs/mods/story-language.md`): Jijimon's house and the city's extras, the
resident challenges after the ending, the weather and hunters, the card rivals, the Analogman cycle, the Andromon and
Machinedramon arcs and the rest of the arcs below. Everything in this folder is ours; nothing of the game is in it. The
maps and screens the mod once added (screens 300 and up, the new city district, nineteen recruits) were removed on
2026-12-26 (content reset; history has them); the mod now only changes original screens. The story bible
([story-bible.md](story-bible.md)) still tells the whole original design.

    story/mods/what-the-island-forgot/build.sh          build/what-the-island-forgot.cue
    DEV=1 story/mods/what-the-island-forgot/build.sh    plus the playtest hook (Tokomon in Jijimon's house recruits the residents)

What is built, and in which order, is the recipe `tools/derive/recipes/everything.json` (its `story` sources and its
`maps`): a new story file or map recipe is added there.

| Folder | What it holds |
|---|---|
| `early-game.py`, `arcs/<arc>/*.py`, `city/`, `state.py` | the story: screens, characters, battles, save flags (`save.lock` keeps their numbers) |
| `text/` | the mod's lines in the languages of the game (`dws text sync` keeps the keys) |
| `maps/*.py` | the recipes that retouch original maps |
| `dev/` | the playtest hook of `DEV=1` |
| `test/` | the story's regressions (`test/README.md`) |

A save from release 0.0.15 or earlier that was on a removed screen is moved to Jijimon's house, and the recruits that were
removed are forgotten, on its first load (`docs/reference/engine-patches.md`, "Save layout 4").

The rumour hunters in Native Forest (screen 2) and Gear Savanna (70) receive one short tamer line per save, shared through
`hunter_noticed`. The line runs on nearby floor step tiles, after the night hunter model is loaded; `on_enter` runs during the
arrival transition. `maps/hunter_sightings.py` marks only ordinary floor within 800 units of the unchanged spawn points.

File City has 51 residents, all original species, owned by `content/tables/city-residents.json`. First wild victories and
silent scripted recruits announce their arrival with a jingle and a narrator line, using the `city.join` template in each
language. Repeated victories, fleeing and losing recruit nobody. Wild species such as ModokiBetamon, Goblimon or Gururumon
remain enemies; the Kennel keeper (a MetalTyrannomon) and hunters keep their roles.
