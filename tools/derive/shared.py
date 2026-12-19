"""Data a build keeps for the whole process, outside the repository modules that fill it.

A step's units run with every repository module they imported forgotten afterwards (runner.run_script, species_tools), so
what such a module caches in its own globals is lost with it. The species files were read and validated again by every
unit that needed them; tools/species.py now keeps them here, where tools/derive's modules (which are never forgotten) hold
them. An entry is keyed by file and checked against the file's mtime and size by its reader, so a changed file is read
again."""
SPECIES_FILES = {}      # path -> ((mtime_ns, size), validated species file dict)
BUILT_MAPS = {}        # .MAP name under extracted/ -> (what it was made from, the path built_map_path returned: tools/content.py)
FITTED = {}          # (source file, its SHA-1, source, characters, font) -> (its values, {key: fitted value}): tools/dws/textbank.py
EXE_TABLES = {}      # (include imports?, the species files by size and time) -> mmd.Exe's tables: tools/mmd.py
