"""The in-game world map's file: ETCDAT/WMAP.DAT (tools/world_map.py): a thumbnail of every screen's background and the
links between the screens, made from the player's own maps (and the story's new ones) at build time. Nothing of it is
committed but the layout (content/tables/world-map.json)."""
import os

from .. import recipe as R
from tools import world_map

NAME = 'worldmap'
DESCRIPTION = 'World map thumbnails'
AFTER = ('maps', 'retouch', 'screens', 'story')


def outputs(ctx):
    return [('WMAP.DAT', 'ETCDAT/WMAP.DAT')]


def build(ctx):
    maps = R.maps_out(ctx.out)
    data = world_map.pack(ctx.root, maps if os.path.isdir(maps) else None,
                          world_map.load_table(os.path.join(ctx.root, 'content', 'tables', 'world-map.json')))
    with open(ctx.path('WMAP.DAT'), 'wb') as f:
        f.write(data)
