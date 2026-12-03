#!/usr/bin/env python3
"""The PlayStation's division in the combat module: rewrites an LLVM IR file in place so every 32-bit division and
remainder by a value that is not a non-zero constant calls __mips_sdiv/__mips_srem/__mips_udiv/__mips_urem
(stubs_wasm.c) instead of the wasm instruction.

The game is built for the R3000 with no zero check (`div` then `mflo`): a division by zero gives LO = -1 (dividend
0 or more) or 1 (negative dividend), HI = the dividend, and INT_MIN / -1 gives INT_MIN; the game goes on. wasm's
i32.div_s / rem_s / div_u / rem_u trap on a zero divisor (and div_s on INT_MIN / -1), so an EFE script that divides by
a register holding 0 (screen 138's Yanmamon, tick 30: BTL_divideInt32Variable) stopped the referee where the games ran
on. C leaves both cases undefined; the module must do what the console does.

    mips_div.py FILE.ll
"""
import re
import sys

OPS = {'sdiv': '__mips_sdiv', 'srem': '__mips_srem', 'udiv': '__mips_udiv', 'urem': '__mips_urem'}
LINE = re.compile(r'^(\s*%[\w.]+ = )(sdiv|srem|udiv|urem)(?: exact)? i32 ([^,]+), (\S+)(.*)$')


def rewrite(text):
    out, used, n = [], set(), 0
    for line in text.split('\n'):
        m = LINE.match(line)
        if m and not (re.fullmatch(r'-?\d+', m.group(4)) and int(m.group(4)) not in (0, -1)):
            head, op, a, b, rest = m.groups()
            line = f'{head}call i32 @{OPS[op]}(i32 {a}, i32 {b}){rest}'
            used.add(op)
            n += 1
        out.append(line)
    decl = [f'declare i32 @{OPS[op]}(i32, i32)' for op in sorted(used) if f'@{OPS[op]}(' not in text]
    return '\n'.join(out + decl) + ('\n' if decl else ''), n


def main():
    for path in sys.argv[1:]:
        with open(path) as f:
            text, n = rewrite(f.read())
        with open(path, 'w') as f:
            f.write(text)


if __name__ == '__main__':
    main()
