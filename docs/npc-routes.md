# NPC route audit

`python3 tools/check_npc_routes.py` guards every `new_screen` declaration (no screen is declared since the 2026-12-26
content reset, so it reports zero) so that an NPC placed on a new screen never cuts an arrival, exit or interaction off from
the rest of the walkable ground. It reads shared story predicates, each clock hour, partial recruitment and disappearance
after wild fights; day and night replacements are never combined.

Sizes use the 10-unit walking lattice and both entity radii. A cut is a defect when it separates a used arrival, exit or
interaction, even if winning a wild battle can later remove the enemy. A preliminary 50-unit scan is refined before it is
rejected. Accepted empty pockets have explicit world bounds and size ceilings in `EMPTY_POCKETS`; an interaction or arrival
inside one still fails. NPC visibility is set by MAPHEAD on screen load (`map.c:changeMap`).

The tool needs no disc: it reads collision and arrivals from the authored JSON and foreground edits as the recipes do.
`--maps DIR` also checks an occupied screen's generated collision against those inputs. Selftest runs both forms when a
build exists.
