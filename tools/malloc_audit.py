#!/usr/bin/env python3
"""Every malloc3 in the executable's C sources has its failure handled, or is listed with the reason it cannot fail.

Usage: python3 tools/malloc_audit.py TREE [--list]

malloc3 (the heap of libapi) returns NULL when no free block is big enough, and a screen with little heap left does
exactly that (docs/reference/memory.md "Heap"). An unchecked result goes to a disc read or a write at address 0: the
0.0.15 Look page crashed that way on a gym screen with 5,160 bytes free, and the same read of the partner's texture
had been unchecked since the original game. The scan reads TREE/src and TREE/include (the patched decompilation a build
links) and fails on any call whose result is not compared with NULL within the next lines, unless
tools/malloc_unchecked_known.txt lists it ("path: target  # reason"; `return` for a call returned to the caller).
--list prints every call with its verdict. A call in a comment or a declaration is not a call.
"""
import re
import sys
from pathlib import Path

KNOWN = Path(__file__).resolve().parent / 'malloc_unchecked_known.txt'
CALL = re.compile(r'\bmalloc3\s*\(')
WINDOW = 8   # lines after the call in which the target must be compared with NULL


def strip_comments(text):
    """The text with comments and string literals blanked out, same length and line breaks."""
    def blank(m):
        return re.sub(r'[^\n]', ' ', m.group(0))
    return re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"', blank, text, flags=re.S)


def target_of(code, at):
    """What the call's result goes to: the left side of the assignment it sits in, 'return', or None."""
    start = max(code.rfind(c, 0, at) for c in ';{}') + 1
    head = code[start:at]
    if re.search(r'\breturn\b', head):
        return 'return'
    # the last assignment before the call: `a = b ? c : malloc3(` and `(x = malloc3(` both name the nearest left side
    m = None
    for m in re.finditer(r'([A-Za-z_][\w\s\.\->\[\]\*\(\)]*?)\s*=(?!=)', head):
        pass
    if not m:
        return None
    name = re.sub(r'\s+', '', m.group(1)).lstrip('(*').rstrip(')')
    return name or None


def compared(code, at, name):
    """Is `name` compared with NULL/0 in the statement or the WINDOW lines after the call?"""
    stmt_start = max(code.rfind(c, 0, at) for c in ';{}') + 1
    end = at
    for _ in range(WINDOW + 1):
        nl = code.find('\n', end)
        if nl < 0:
            end = len(code)
            break
        end = nl + 1
    text = code[stmt_start:end]
    n = re.escape(name)
    for pat in (rf'\(\s*{n}\s*=\s*malloc3\s*\([^;]*\)\s*\)\s*(==|!=)\s*(NULL|0)\b', rf'!\s*\(\s*{n}\s*=\s*malloc3',
                rf'!\s*\(?\s*{n}\b(?!\s*[\.\[\-=])', rf'\b{n}\s*(==|!=)\s*(NULL|0)\b', rf'(NULL|0)\s*(==|!=)\s*{n}\b',
                rf'\bif\s*\(\s*{n}\s*\)', rf'\b{n}\s*\?', rf'&&\s*{n}\b', rf'\b{n}\s*&&', rf'\|\|\s*{n}\b'):
        if re.search(pat, text):
            return True
    return False


def scan(tree):
    """[(path, line, target, verdict)] verdict 'checked' / 'unchecked'."""
    out = []
    for sub in ('src', 'include'):
        for path in sorted((Path(tree) / sub).rglob('*')):
            if path.suffix not in ('.c', '.h', '.inc') or not path.is_file():
                continue
            raw = path.read_text(errors='replace')
            code = strip_comments(raw)
            for m in CALL.finditer(code):
                line = code.count('\n', 0, m.start()) + 1
                before = code[max(code.rfind('\n', 0, m.start()), 0):m.start()]
                if re.search(r'\b(void|int|char|u?int\d+_t)\s*\*?\s*$', before.strip() + ' ') and ';' in code[m.start():m.start() + 40].split('\n')[0] \
                        and '=' not in before:
                    continue                                    # a declaration: void *malloc3(uint32_t size);
                name = target_of(code, m.start())
                if name == 'return' or name is None:
                    out.append((str(path.relative_to(tree)), line, name or '?', 'unchecked'))
                    continue
                out.append((str(path.relative_to(tree)), line, name, 'checked' if compared(code, m.start(), name) else 'unchecked'))
    return out


def read_known():
    known = {}
    for line in KNOWN.read_text().splitlines():
        if line.strip() and not line.startswith('#'):
            entry, _, why = line.partition('  #')
            known[entry.strip()] = why.strip()
    return known


def check(tree, known=None):
    known = read_known() if known is None else known
    calls = scan(tree)
    errors = []
    for path, line, name, verdict in calls:
        if verdict == 'unchecked' and f'{path}: {name}' not in known:
            errors.append(f'{path}:{line}: the result of malloc3 ({name}) is not compared with NULL: a screen with little '
                          f'heap returns NULL and the next read or write goes to address 0. Check it, or list '
                          f'"{path}: {name}" in tools/malloc_unchecked_known.txt with the reason it cannot fail')
    return calls, errors


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 2
    calls, errors = check(argv[0])
    if '--list' in argv:
        for path, line, name, verdict in calls:
            print(f'{path}:{line}: {name}: {verdict}')
    print(f'{argv[0]}: {len(calls)} malloc3 calls, {sum(c[3] == "checked" for c in calls)} checked, '
          f'{len(errors)} unchecked and not listed')
    for e in errors:
        print('FAIL ' + e)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
