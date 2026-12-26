# maps

Build-time edits to original maps; each reads the player's own disc, nothing of the original game is stored here.

- `mapbase.py`: shared helpers (where the extracted disc is, a base map scrubbed of everything that is not the floor).
- `hunter_sightings.py`: marks the floor near each rumour hunter for its first-sighting line.
- `ogre02-arrival.py`, `omoc01-brick.py`, `trop02-exit.py`: small walkability fixes on Ogre Fortress, Toy Town and Tropical Jungle.
- `spore-area-link.py`: links the unused Mt. Panorama Spore Area variant (MIHA03, screen 21) into the world.

The story mod's own maps (screens 300 and up) left the game; the method for adding a map again is in `docs/mods/new-maps.md`.
