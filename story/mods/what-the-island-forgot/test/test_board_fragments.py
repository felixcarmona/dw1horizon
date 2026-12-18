"""The Chaos Generals' stations pay their DV Chip on every win and Board Fragment 1, 2 and 3 once a playthrough: each
mod handler replays the base's section 60 line for line and adds, after a won fight, while the fragment is
neither in the bag nor at the Item Keeper, the fragment, then the chip (with a full bag, the Frig Key's item menu until it fits); the
fragments can't be dropped, sold or used, so owning one is the saved record. The Back Dimension portal skips the
stations whose fragment is owned."""
import json
import re
import subprocess
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / 'story/mods/what-the-island-forgot'
sys.path.insert(0, str(ROOT / 'tools'))
from dws.checks import walk_targets as W
STATIONS = {   # mod file -> (base script, fragment, DV Chip, the portal value that sends the tamer there)
    'fragment-fortress.py': ('story/base/zones/ogre-fortress/s047-47/script.py', 128, 29, 3),
    'fragment-sanctuary.py': ('story/base/zones/ice-sanctuary/s100-104/script.py', 129, 30, 1),
    'fragment-basement.py': ('story/base/zones/mansion-basement/s063-66/script.py', 130, 31, 2),
}


def lower(path):
    r = subprocess.run([sys.executable, str(ROOT / 'tools/dws.py'), 'lower', str(path)], capture_output=True, text=True, cwd=ROOT)
    if r.returncode: raise AssertionError(r.stdout + r.stderr)
    return [re.sub(r'\s*//.*$', '', l).strip() for l in r.stdout.splitlines()]


def block(lines, head):
    """The statements inside the `{` of the first line that starts with head, without the outer braces."""
    start = next(i for i, l in enumerate(lines) if l.startswith(head))
    depth, out = 0, []
    for l in lines[start:]:
        depth += l.count('{') - l.count('}')
        out.append(l)
        if depth == 0: break
    return [l for l in out[1:-1] if l]


def split_else(lines, at):
    """The `if` opening at lines[at]: the indexes of its own `} else {` and closing brace."""
    depth, other = 0, None
    for i in range(at, len(lines)):
        if depth == 1 and lines[i] == '} else {':
            other = i
        depth += lines[i].count('{') - lines[i].count('}')
        if depth == 0:
            return other, i
    raise AssertionError(lines[at])


def bits(lines, state):
    """Run lowered `if` / `else if` / `else` on recruit bits: lines of is_recruited, recruit and unrecruit only."""
    i, run = 0, [True]
    taken = []
    for l in lines:
        m = re.fullmatch(r'(\} else )?if \((!?)is_recruited\(species\((\d+)\)\)\) \{', l)
        if m:
            if not m.group(1):
                taken.append(False)
                outer = run[-1]
                run.append(outer)
            outer = run[-2]
            go = outer and not taken[-1] and ((int(m.group(3)) in state) != bool(m.group(2)))
            taken[-1] = taken[-1] or go
            run[-1] = go
        elif l == '} else {':
            run[-1] = run[-2] and not taken[-1]
        elif l == '}':
            run.pop(); taken.pop()
        else:
            m = re.fullmatch(r'(un)?recruit\(species\((\d+)\)\);', l)
            assert m, l
            if run[-1]:
                (state.discard if m.group(1) else state.add)(int(m.group(2)))
    return state


ALL_THREE = ' && '.join(f'has(item({i}), keeper: true)' for i in (128, 129, 130))


def outcomes(lines, owned):
    """Every portal value the lowered roll can end on, over every draw, with the items in `owned` owned."""
    def run(draws):
        state = {'p': 0, 'n': 0}

        def test(c):
            c = c.strip()
            if c.startswith('!'): return not test(c[1:])
            m = re.fullmatch(r'has\(item\((\d+)\), keeper: true\)', c)
            if m: return int(m.group(1)) in owned
            m = re.fullmatch(r'back_dimension_portal == (\d+)', c)
            if m: return state['p'] == int(m.group(1))
            raise AssertionError(c)

        def body(i, run_it):
            """Run (or skip) the statements from i to the closing brace; returns the index after it."""
            while i < len(lines):
                l = lines[i]
                if l == '}' or l.startswith('} else'): return i
                m = re.fullmatch(r'if \((.*)\) \{', l)
                if m:
                    taken = False
                    cond = m.group(1)
                    while True:
                        go = run_it and not taken and (cond is None or test(cond))
                        i = body(i + 1, go)
                        taken = taken or go
                        m = re.fullmatch(r'\} else if \((.*)\) \{', lines[i])
                        if m: cond = m.group(1); continue
                        if lines[i] == '} else {': cond = None; continue
                        i += 1; break
                    continue
                if run_it:
                    m = re.fullmatch(r'store_random\(back_dimension_portal, (\d+)\);', l)
                    if m:
                        if state['n'] == len(draws): raise Need(int(m.group(1)))
                        state['p'] = draws[state['n']]; state['n'] += 1
                        assert state['p'] <= int(m.group(1))
                    elif (m := re.fullmatch(r'back_dimension_portal (\+?)= (\d+);', l)):
                        state['p'] = state['p'] + int(m.group(2)) if m.group(1) else int(m.group(2))
                    else:
                        raise AssertionError(l)
                i += 1
            return i

        body(0, True)
        return state['p']

    class Need(Exception):
        pass

    seen, todo = set(), [[]]
    while todo:
        draws = todo.pop()
        try:
            seen.add(run(draws))
        except Need as n:
            todo += [draws + [v] for v in range(n.args[0] + 1)]
    return seen


class BoardFragments(unittest.TestCase):
    # one more Chain Melon owed: a count in two recruit bits, Punimon (15) its 1 and Tanemon (44) its 2
    owe = ['if (!is_recruited(species(15))) {', 'recruit(species(15));', '} else if (!is_recruited(species(44))) {',
           'unrecruit(species(15));', 'recruit(species(44));', '}']

    def test_each_general_owes_one_chain_melon(self):
        count = lambda state: (15 in state) + 2 * (44 in state)
        state = set()
        for want in (1, 2, 3, 3):                                    # saturates at three
            self.assertEqual(count(bits(self.owe, state)), want)
        for house in ('jijimons-house.py', 'jijimons-house-205.py'):
            with self.subTest(house):
                mod = lower(MOD / 'city' / house)
                talk = block(mod, 'on talk(jijimon)')
                self.assertEqual(talk[0], 'if ((is_recruited(species(15)) || is_recruited(species(44))) && '
                                          '!is_recruited(species(2)) && engine.game_beaten) {')
                scene = block(talk, talk[0])
                self.assertIn('give(item(70));', scene)
                end = next(i for i, l in enumerate(scene) if l.startswith('say(tamer, ') and 'sec5.u12' in l)
                at = scene.index(f'if (back_dimension_portal == 0 && {ALL_THREE}) {{')
                pay = scene[end + 1:at]
                tail = block(scene[at:], 'if (')
                self.assertEqual(scene[at + len(tail) + 1:], ['}', 'return;'])
                self.assertFalse([l for l in scene if l.startswith('say(narrator')])    # Analogman is the stations'
                owed = set(state)
                for want in (2, 1, 0):                              # one scene, one melon less
                    self.assertEqual(count(bits(pay, owed)), want)
                # the summit's line: after the last melon, and on its own at every later talk; the talk's menu after it
                line = [l for l in tail if 'what-the-island' in l]
                again = block(talk, f'if (engine.game_beaten && back_dimension_portal == 0 && !is_recruited(species(2)) && {ALL_THREE}) {{')
                self.assertEqual([l for l in again if 'what-the-island' in l], line)
                self.assertIn('jump_to_file(210, 51);', again)
                enter = block(mod, 'on enter {')                    # off: nothing owed
                off = block(enter, 'if ((is_recruited(species(15)) || is_recruited(species(44))) && !is_recruited(species(2))')
                self.assertEqual(off, ['call_digimon_routine(routine("new_digimon_check"));', 'if (engine.arg == 0) {',
                                       'unrecruit(species(15));', 'unrecruit(species(44));', '}'])

    def test_each_station_replays_the_base_and_adds_the_rewards(self):
        def full_bag(lines, item):      # give; with a full bag the Frig Key's line, then its menu until the item fits
            self.assertEqual(lines[:3], [f'give(item({item}));', 'if (engine.item_did_not_fit) {', 'say(tamer, text("s063.sec5.u13"));'])
            self.assertEqual(lines[3], 'while (engine.item_did_not_fit) {')   # a cancel or a greyed row: the menu again
            self.assertEqual(block(lines[3:], 'while ('),
                             ['engine.picker_mode = false;', 'call_routine(routine("choose_item"));',
                              'call_routine(routine("remove_all_chosen_item"));', f'give(item({item}));'])
            self.assertEqual(lines[8:11], ['}', '}', f'engine.arg = {item};'])
            self.assertTrue(lines[11].startswith('say(narrator, '), lines[11])   # "Received the ..." in every case
            return lines[12:]

        for name, (base, fragment, chip, portal) in STATIONS.items():
            with self.subTest(name):
                mod = lower(MOD / 'arcs/postgame' / name)
                section = block(mod, 'section(60)')
                self.assertEqual(section[0], f'if (back_dimension_portal == {portal}) {{')   # the only way in
                body = section[1:-1]
                won = body.index('if (engine.result == 1) {')                   # the battle was won
                camera = ['if (won) {', 'camera_on(tamer, speed: 10);', 'await camera;', '}']    # fight() adds it
                self.assertEqual(body[won - len(camera):won], camera)
                fought = body[won - len(camera) - 1]
                self.assertTrue(fought.startswith('battle(foes: ['), fought)     # at once
                given = block(body[won:], 'if (engine.result == 1) {')
                moves = body[won + len(given) + 2]                  # the General walks and falls only afterwards
                self.assertTrue(moves.startswith('walk(chaos'), moves)
                # the General stands in its idle animation while the boxes are up, and the box closes before it moves
                general = moves[len('walk('):moves.index(',')]
                self.assertEqual(given[0], f'animate({general}, anim.idle);')
                self.assertEqual(given[-1], 'fadeout_hud(0);')
                inner, given = given, given[1:-1]
                # the fragment once, first (ahead of the chip in the bag); then the chip on every win: with every
                # undroppable kind in the bag (maybe no row to throw out) the menu once, otherwise until it fits
                every = ' && '.join(f'has(item({i}))' for i in (115, 116, 117, 118, 119, 120, 123, 128, 129, 130))
                menu = ['engine.picker_mode = false;', 'call_routine(routine("choose_item"));',
                        'call_routine(routine("remove_all_chosen_item"));', f'give(item({chip}));']
                frig = 'say(tamer, text("s063.sec5.u13"));'
                self.assertEqual(given[0], f'if (!has(item({fragment}), keeper: true)) {{')   # the fragment: once
                paid = block(given, given[0])
                self.assertEqual(full_bag(paid, fragment), [])
                rest = given[len(paid) + 2:]
                self.assertEqual(rest[:21], [
                    f'give(item({chip}));', 'if (engine.item_did_not_fit) {', f'if ({every}) {{', frig, *menu,
                    '} else {', frig, 'while (engine.item_did_not_fit) {', *menu, '}', '}', '}',
                    'if (!engine.item_did_not_fit) {', f'engine.arg = {chip};', rest[20]])
                self.assertTrue(rest[20].startswith('say(narrator, '), rest[20])
                self.assertEqual(rest[21:], ['}'])
                self.assertEqual(body[-1], 'gosub back_to_the_city;')
                replay = body[:won] + body[won + len(inner) + 2:-1] + block(mod, 'shared back_to_the_city')
                # the Analogman cycle: no Koromon; one more Chain Melon owed; with the three fragments owned the summit is
                # next (Analogman's one line), otherwise the shared roll, without a word. Off, the base's lines (and an owed
                # melon's Punimon bit dropped, so that Jijimon's own scene plays)
                check = replay.index('call_digimon_routine(routine("new_digimon_check"));')
                cycle = check + 1
                self.assertEqual(replay[cycle], 'if (engine.arg != 0) {')
                other, end = split_else(replay, cycle)
                branch = replay[cycle + 1:other]
                self.assertEqual(branch[0], 'recruit(species(43));')
                last = branch.index(f'if ({ALL_THREE}) {{')
                self.assertEqual(branch[1:last], self.owe)
                summit, close = split_else(branch, last)
                self.assertEqual(close, len(branch) - 1)
                self.assertEqual(branch[last + 1:summit], ['back_dimension_portal = 0;', 'days_since_passed_out = 0;'])
                self.assertFalse([l for l in branch if l.startswith('say(')])     # nothing said while the portal moves on
                roll = block(lower(MOD / 'arcs/postgame/fragment-portal.py'), 'shared roll_the_portal')
                self.assertEqual(branch[summit + 1:close], roll)
                self.assertEqual(replay[other + 1], 'unrecruit(species(15));')
                replay = replay[:check] + replay[other + 2:end] + replay[end + 1:]
                # Analogman's line: only the cycle's third General (the portal closed, no Koromon), the scene's very last
                # box, after the tamer's closing line and before the warp
                at = replay.index('if (back_dimension_portal == 0 && !is_recruited(species(2))) {')
                self.assertTrue(replay[at - 1].startswith('say(tamer, ') and '.u8"' in replay[at - 1], replay[at - 1])
                self.assertTrue(replay[at + 1].startswith('say(narrator, page('), replay[at + 1])
                self.assertEqual(replay[at + 2], '}')
                self.assertTrue(replay[at + 3].startswith('wait('), replay[at + 3])
                self.assertFalse([l for l in replay[at + 3:] if l.startswith('say(')])
                del replay[at:at + 3]
                # the one addition before the fight: a Chaosdramon partner is greeted and sent home (no fight, nothing
                # changed; test_chaos_partner.py)
                at = replay.index('if (partner.is(species(289))) {')
                _, close = split_else(replay, at)
                greeting = replay[at + 1:close]
                self.assertFalse([l for l in greeting if l.startswith('battle(') or '=' in l.split('(')[0]])
                self.assertEqual(greeting[-2:], ['warp_to(218, 0, 255);', 'return;'])
                del replay[at:close + 1]
                original =block(lower(ROOT / base), 'on step(9) replace')
                # one change: the General's walk after the fight aims at its tile's centre (the base's point lies on a
                # tile edge, which a longer stride can circle forever: tools/dws/checks/walk_targets.py)
                walk = next(i for i, l in enumerate(original) if re.match(r'walk\(chaos\w+, ', l))
                x, z = (int(v) for v in re.findall(r'-?\d+', original[walk])[-2:])
                self.assertEqual(replay[walk], original[walk].replace(f'{x}, {z})', '%d, %d)' % W.centre(x, z)))
                self.assertGreaterEqual(W.margin(*W.centre(x, z)), 49)
                self.assertEqual(replay[:walk] + replay[walk + 1:], original[:walk] + original[walk + 1:])

    def test_the_keeper_condition_is_encoded_in_the_wide_item_test(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        from dws import bytecode
        b = bytecode.enc_if_clause('item16 130 < 1 keeper', {}, 'test', False)
        self.assertEqual(b, bytes([0x26, 0, 130, 0, 5, 1, 1, 0]))                  # byte 3 of the clause: bit 0
        self.assertEqual(bytecode.dis_if_clause(b, 2, b[0], {}), 'item16 130 < 1 keeper')
        plain = bytecode.enc_if_clause('item16 130 < 1', {}, 'test', False)
        self.assertEqual(plain[5], 0)

    def test_the_portal_skips_the_stations_whose_fragment_is_owned(self):
        # portal value -> the fragment its station pays: 3 the fortress, 1 the ice hall, 2 the basement
        station = {3: 128, 1: 129, 2: 130}
        portal = lower(MOD / 'arcs/postgame/fragment-portal.py')
        roll = block(portal, 'shared roll_the_portal')
        self.assertEqual(roll, block(lower(MOD / 'arcs/summit/summit.py'), 'shared roll_the_portal'))  # one roll
        for owned in [{i for i in (128, 129, 130) if mask >> (i - 128) & 1} for mask in range(8)]:
            with self.subTest(owned=sorted(owned)):
                missing = {p for p, item in station.items() if item not in owned}
                want = missing if missing and owned else {1, 2, 3}       # none or all three owned: the game's draw
                self.assertEqual(outcomes(roll, owned), want)
        # the 20 days: the base's guard and unrecruits, then the roll; the base empties the chests on the fortress
        base = block(lower(ROOT / 'story/base/zones/file-city/s162-168-169-170/script.py'), 'on enter replace')
        enter = block(portal, 'on enter {')
        moves = enter[enter.index(base[0]):]                                # after the cycle's entry (its own test)
        self.assertEqual(moves[:3], base[:3])                               # the guard, Koromon and Punimon leave
        self.assertEqual(moves[3:len(roll) + 3], roll)                      # the roll, in place
        chests = block(moves[len(roll) + 3:], 'if (back_dimension_portal == 3) {')
        self.assertEqual(chests, block(base[3:], 'if (back_dimension_portal == 0) {')[1:])

    def test_the_analogman_cycle_in_the_city(self):
        # File City's entry, in order: entering the cycle (NEW DIGIMON on, an original station beaten: Koromon recruited,
        # the portal closed), leaving the cycle with the door open (off), the closed portal without Koromon (off: handed
        # to the 20 days; on: Analogman's return), then the base's 20 days (never in the cycle: Koromon is sent away)
        enter = block(lower(MOD / 'arcs/postgame/fragment-portal.py'), 'on enter {')
        top, depth = [], 0
        for l in enter:
            if depth == 0 and l.startswith('if ('):
                top.append(l)
            depth += l.count('{') - l.count('}')
        self.assertEqual(top, [
            'if (engine.game_beaten && back_dimension_portal == 0 && is_recruited(species(2))) {',
            'if (back_dimension_portal == 4) {',
            'if (engine.game_beaten && back_dimension_portal == 0 && !is_recruited(species(2))) {',
            'if (is_recruited(species(2)) && is_recruited(species(15)) && days_since_passed_out >= 20) {'])
        check = 'call_digimon_routine(routine("new_digimon_check"));'
        join = block(enter, top[0])
        self.assertEqual(join[:9], [check, 'if (engine.arg != 0) {', 'unrecruit(species(2));', 'unrecruit(species(15));',
                                    'unrecruit(species(44));', 'days_since_passed_out = 19;', 'if (garurumon_promise_days < 20) {',
                                    'if (is_recruited(species(22)) || !garurumon_duel_promised) {',
                                    'garurumon_promise_days = 20;'])
        leave = block(enter, top[1])
        self.assertEqual(leave, [check, 'if (engine.arg == 0) {', 'back_dimension_portal = 0;', '}'])
        rest = block(enter, top[2])
        # off: Koromon and Punimon come back with the 20 days due, so the base's 20 days (next) roll the portal at once
        self.assertEqual(rest[:6], [check, 'if (engine.arg == 0) {', 'recruit(species(2));', 'recruit(species(15));',
                                    'days_since_passed_out = 20;', '} else if (days_since_passed_out >= 20) {'])
        back = rest[rest.index('} else if (days_since_passed_out >= 20) {') + 1:]
        # a General drawn without a word and the chests emptied; none with the three fragments owned
        self.assertEqual(back[0], 'if (%s) {' % ' || '.join(f'!has(item({i}), keeper: true)' for i in (128, 129, 130)))
        opens = block(back, back[0])
        roll = block(lower(MOD / 'arcs/postgame/fragment-portal.py'), 'shared roll_the_portal')
        self.assertEqual(opens[:len(roll)], roll)
        base = block(lower(ROOT / 'story/base/zones/file-city/s162-168-169-170/script.py'), 'on enter replace')
        self.assertEqual(opens[len(roll):], block(base[3:], 'if (back_dimension_portal == 0) {')[1:])
        self.assertFalse([l for l in rest if l.startswith('say(')])
        # the ending (arcs/summit/summit.py): on, no station and Analogman a day away; off, the original's roll
        summit = lower(MOD / 'arcs/summit/summit.py')
        at = summit.index('days_since_passed_out = 19;')
        self.assertEqual(summit[at - 2:at], [check, 'if (engine.arg != 0) {'])

    def test_the_summit_takes_the_fragments_and_holds_the_door(self):
        lines = lower(MOD / 'arcs/postgame/chaos-lord.py')
        step = block(lines, 'on step(0)')
        self.assertEqual(step[0], 'if ((back_dimension_portal == 0 || back_dimension_portal == 4) && trigger(50) && '
                         'is_recruited(species(%d)) && !is_recruited(species(2))) {'
                         % int(re.search(r'species\((\d+)\)', step[0]).group(1)))
        self.assertEqual([l for l in step if l.startswith('take(')],
                         ['take(item(128));', 'take(item(129));', 'take(item(130));'])
        self.assertLess(step.index('take(item(130));'), step.index('back_dimension_portal = 4;'))
        self.assertIn('back_dimension_portal = 0;', step)     # the NeoCrimson win
        self.assertLess(step.index('back_dimension_portal = 0;'), step.index('days_since_passed_out = 0;'))

    def test_the_games_own_ending_starts_the_cycle_too(self):
        # the game's own summit rolls a station; its farewell (script 192, section 51) closes it again with the option on
        lines = lower(MOD / 'arcs/summit/farewell.py')
        sec = block(lines, 'section(51)')
        self.assertEqual(sec[0], 'if (engine.game_beaten && back_dimension_portal != 0 && days_since_passed_out == 0 && '
                         '!is_recruited(species(2))) {')
        body = sec[:sec.index('if (key_given) {')]
        self.assertEqual(body[1:5], ['call_digimon_routine(routine("new_digimon_check"));', 'if (engine.arg != 0) {',
                                     'back_dimension_portal = 0;', 'days_since_passed_out = 19;'])
        self.assertIn('garurumon_promise_days = 20;', body)

    def test_the_fragments_cannot_leave_the_bag(self):
        for item in (128, 129, 130):
            (f,) = (ROOT / 'content/items').glob(f'{item}-*.json')
            r = json.loads(f.read_text())
            self.assertEqual((r['droppable'], r['value'], r['meritValue']), (0, 0, 0), f.name)

    def test_lines_are_translated(self):
        en = json.loads((MOD / 'text/en.json').read_text())
        keys = [k for k, v in en.items() if not k.startswith('_') and 'BoardFragment' in str(v)]
        self.assertEqual(len(keys), 3)
        keys += [k for k, v in en.items() if not k.startswith('_') and 'Item.DVChip' in str(v)]
        self.assertEqual(len(keys), 6)
        new = ('chaotic Mega Digimon', 'sign of my gratitude', 'If Analogman returns', 'really returned', 'Take the three fragments to his machine',
               'Come to Mt. Infinity, kid')
        keys += [k for k, v in en.items() if not k.startswith('_') and any(s in str(v) for s in new)]
        self.assertEqual(len(keys), 12)
        for lang in ('ca', 'de', 'es', 'fr', 'id', 'it', 'ja', 'pt-br', 'zh-hans', 'zh-hant'):
            tr = json.loads((MOD / f'text/{lang}.json').read_text())
            self.assertEqual([k for k in keys if k not in tr], [], lang)


if __name__ == '__main__':
    unittest.main()
