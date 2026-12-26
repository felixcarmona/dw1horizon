# Story integration regressions

These tests exercise the authored story with small AST harnesses. They do not start an emulator.

```sh
python3 -m unittest discover -s story/mods/what-the-island-forgot/test
```

`test_hunters.py` also checks the shared first-sighting flag in both encounter
orders, every hour and both rumour states. `test_hunter_tiles.py` builds the
sighting retouch and checks that only ordinary floor changes, keeping the
existing southern connection, exits, hunter records and backgrounds.
