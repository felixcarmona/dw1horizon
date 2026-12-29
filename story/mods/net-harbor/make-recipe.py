#!/usr/bin/env python3
"""The recipe of a Net Harbor build: tools/derive/recipes/everything.json (read now, so it never drifts from it) with
the nine port screens (screens/*.json, maps/harbor.py) and their wild Digimon (wild.dws) added, English only, and this mod's dev hook (Tokomon warps to the
Dock) in place of the island mod's.

    python3 story/mods/net-harbor/make-recipe.py [OUT.json]       default build/net-harbor-recipe.json
"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def main(out):
    with open(os.path.join(ROOT, 'tools/derive/recipes/everything.json')) as f:
        rec = json.load(f)
    rec['recipe'] = 'net-harbor'
    rec['about'] = 'The everything disc, English only, plus Net Harbor\'s nine grey-box screens (300-308) and the dev hook that reaches the Dock.'
    rec['environment']['LANGS'] = os.environ.get('NET_HARBOR_LANGS', '')   # English only; NET_HARBOR_LANGS=en,es,... for the heap check of the full-language build
    rec['story']['dev_sources'] = ['story/mods/net-harbor/dev/tokomon-hook.py']
    rec['story']['sources'].append('story/mods/net-harbor/wild.dws')   # the port's wild Digimon (after the island mod's sources)
    for name in ('coela-boat', 'dock', 'plaza', 'tavern', 'shipyard', 'reef', 'grotto', 'city-whamon', 'city-restaurant-214', 'city-restaurant-215',
                 'city-arena-lobby-223', 'city-treasure-hunt-209'):   # the story's places (one script each; state.py is imported)
        rec['story']['sources'].append(f'story/mods/net-harbor/src/{name}.py')
    rec['story']['dev_note'] = 'DEV=1: this mod\'s hook replaces the island mod\'s (two mods may not take over one hook)'
    maps = rec['maps']
    maps['screens_from'] = 'story/mods/net-harbor/screens/*.json'
    sys.path.insert(0, os.path.join(ROOT, 'story/mods/net-harbor/maps'))
    import harbor
    writes = []
    for s in harbor.SCREENS:
        writes += [f'screens/{s["file"]}.MAP', f'screens/{s["file"]}.TFS']
    maps['steps'].append({'script': '../net-harbor/maps/harbor.py', 'args': ['{screens}'], 'step': 'maps', 'writes': writes})
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w') as f:
        json.dump(rec, f, indent=1); f.write('\n')
    print(out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'build/net-harbor-recipe.json'))
