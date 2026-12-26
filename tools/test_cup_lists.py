#!/usr/bin/env python3
"""Every raisable species can register for at least one arena cup.

The cup lists are data blocks reached through a table of five entries per cup (text, requirement, over-level list,
eligible list, rivals). Four scripts carry their own copy (the Arena Lobby's, Beetle Land's and two libraries'); the
registration reads the copy of the script loaded at the time, so the copies must agree. Each `data(...)` block ends at its
own 0xFF; 254 ends a list early. Registration (`cupListHasType`, dget.c) matches an executable original only by its
id; a record original or a DIGI.DAT species takes the place of the originals of its level (nine or more of them in
the list, a Mega counting as an Ultimate) or of the original it borrows its effects from; in an over-level list that
original counts only at the species' own level.

A list that begins with 253 states a rule instead (include/dw/cup_rules.h): `253, kind, value`, then the ids that enter
whatever the rule says. Kind 0 is the list and nothing else (the Version cups: the twelve Digimon of that V-Pet), 1 a
level, 2 an attribute, 3 a first specialty, 4 a Field; the rule reads the species' cup tag (species.cup_tag). Kind 5 (the
Version 0 Cup until 2026-12-17) takes the ids after it and every species of that level, and reads those ids as a list
without the mark as well (the species that stand in for them). Kind 6 takes a mask of levels (bit 3 Rookie .. bit 6 Mega,
the Grade cups): the species of those levels and nothing else; its rivals are drawn from the rival list.
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))  # tools/ modules resolve under `python -m unittest tools.<name>`
import json
import re
import unittest
from pathlib import Path

import species as S
from dws.py import lower as PL

ROOT = Path(__file__).resolve().parents[1]
ZONES = ROOT / 'story/base/zones'
SCRIPT = ZONES / 'arena-lobby/s168-208-223/script'
COPIES = [ZONES / f'{z}/script' for z in ('beetle-land/s102-106', 'libraries/s209', 'libraries/s213')]
LEVELS = {'fresh': 1, 'in-training': 2, 'rookie': 3, 'champion': 4, 'ultimate': 5, 'mega': 6}
CUPS = ('D C B A S R Version1 Version2 Version3 Version4 Version0 Fire Grapple ThunderWind Cool Nature Metalic Filth '
        'Dino Wing Animal Human Beetle Rookie Champion Ultimate Mega Vaccine Data Virus NatureSpirits DeepSavers '
        'NightmareSoldiers WindGuardians MetalEmpire VirusBusters DragonsRoar JungleTroopers Dark Holy Aqua Blade Gaia Aberration VersionH').split()
RULE_MARK = 253
SPECIALTY_UPPER = {'Fire': 'fire', 'Grapple': 'battle', 'ThunderWind': 'air', 'Cool': 'ice', 'Nature': 'nature', 'Metalic': 'mech',
                   'Dark': 'dark', 'Holy': 'light', 'Aqua': 'water', 'Blade': 'weapon', 'Gaia': 'earth'}
# 2026-12-18 (council): FeralGreymon, WereGururumon, MetalGururumon, ZwartOmnimon, Citramon, Magemon and Kogamon keep their types
# in their species files but are in no type cup and no cup's rival (content/tables/cup-types.json `_excludedFromCups`)
# 2026-12-26 (content reset): the recruits that left the roster; content/tables/retired-residents.json keeps their recruit-only tag
RETIRED = set(json.load(open(ROOT / 'content/tables/retired-residents.json'))['ids'])
TYPE_CUP_EXCLUDED = {483, 484, 485, 486, 487, 488, 489}
VERSION_CUPS = {'Version1': [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14], 'Version2': range(17, 29), 'Version3': range(31, 43), 'Version4': range(45, 57)}


def cup_lists(text, parts=(1, 2)):
    """[(over-level list, eligible list)] by cup, from one view of a script holding the cup table (`parts`: other entries of
    the cup's record, 0 its requirement)."""
    start = text.index('shared L')    # the cup table is the last stretch of gotos before the data blocks
    data = text[start:]
    stream, labels = [], {}
    for line in data.splitlines():
        if m := re.search(r'shared (L\d+):', line):
            labels[m.group(1)] = len(stream)
        if m := re.search(r'data\(([^)]*)\)', line):
            stream += [int(x) for x in m.group(1).split(',')] + [0xFF]

    def read(label):
        o, out = labels[label], []
        while stream[o] < 0xFE:
            out.append(stream[o])
            o += 1
        return out
    entries = re.findall(r'goto (L\d+);', text[:start])[-4 * len(CUPS):]
    assert len(entries) == 4 * len(CUPS), len(entries)
    return [tuple(read(entries[4 * c + p]) for p in parts) for c in range(len(CUPS))]


def cup_opens(requirement, last, set_, beaten=False):
    """isTournamentEnabled (dget.c) for the resident triggers `set_` (ids), `last` being the cup's last list, `beaten` the
    ending's flag (trigger 50, engine.game_beaten), which kind 100 (the VH Cup, since 2026-12-26) asks for."""
    least, wins, kind = requirement
    if least == 0:
        return True
    if kind == 100:
        return beaten
    # the first count: the list's own ids, or every flag when it is empty
    if sum(t in set_ for t in last) < least if last else len(set_) < least:
        return False
    if kind < 3:
        return True
    if not last:                        # empty: every id up to the kind
        return sum(t <= kind for t in set_) >= wins
    count = 0
    for t in last:                      # the C stops at the first id past the kind, not at the list's end
        if t > kind:
            break
        count += t in set_
    return count >= wins


class CupLists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.species = {s['id']: s for s in S.load_content().values()}
        cls.lists = cup_lists((SCRIPT.with_suffix('.py')).read_text())

    def level(self, t):
        return LEVELS.get(self.species[t]['level'], 0) if t in self.species else 0

    def holds(self, lst, t, over=False):
        s = self.species[t]
        if lst[:1] == [RULE_MARK] and lst[1] == 5:
            if t in lst[3:] or (S.cup_tag(s) >> 15 & 7) == lst[2]:
                return True
            lst = lst[3:]
        elif lst[:1] == [RULE_MARK]:
            kind, value, ids = lst[1], lst[2], lst[3:]
            tag = S.cup_tag(s)
            return t in ids or {0: False, 1: (tag >> 15 & 7) == value, 2: (tag >> 10 & 3) == value,
                                3: (tag >> 19 & 15) == value, 4: bool(tag >> value & 1),
                            6: bool(value >> (tag >> 15 & 7) & 1),
                            7: bool(S.cup_specialty_tag(s) >> 18 + value & 1) and (tag >> 15 & 7) >= 5,
                            8: bool(tag >> value & 1), 9: bool(tag >> value & 1), 10: bool(tag >> value & 1)}[kind]
        if t < S.NUM_ORIGINAL and not S.is_record_original(s):
            return t in lst
        level = min(self.level(t), 5)
        donor = s.get('effects_like', t)
        return (sum(self.level(x) == level for x in lst) >= 9
                or donor in lst and (not over or min(self.level(donor), 5) == level))

    def entrants(self, cup):
        eligible = self.lists[CUPS.index(cup)][1]
        return [t for t, s in self.species.items() if 'partner' in s and self.level(t) >= 3 and self.holds(eligible, t)]

    def test_python_and_dws_views_hold_the_same_lists(self):
        self.assertEqual(self.lists, cup_lists(PL.lower_file(str(SCRIPT.with_suffix('.py')))[1]))

    def test_every_copy_of_the_table_holds_the_same_lists(self):
        for copy in COPIES:
            view = copy.with_suffix('.py')       # story/base keeps the Python view only; the DWS is what it lowers to
            self.assertEqual(self.lists, cup_lists(view.read_text()), copy)
            self.assertEqual(self.lists, cup_lists(PL.lower_file(str(view))[1]), copy)

    def test_every_raisable_species_has_a_cup(self):
        raisable = [t for t, s in self.species.items() if 'partner' in s and self.level(t) >= 3]
        self.assertGreater(len(raisable), 200)
        none = [self.species[t]['name'] for t in sorted(raisable)
                if not any(self.holds(eligible, t) for _, eligible in self.lists)]
        self.assertEqual(none, [])

    def test_aberration_cup_takes_exactly_its_listed_partners(self):
        # 2026-12-17 (Panon's list): the Aberration cup takes the partner species with the type, Champion and up
        listed = {t for t, s in self.species.items() if 'partner' in s and 'aberration' in s['types'] and self.level(t) >= 4
                  and t not in TYPE_CUP_EXCLUDED}
        self.assertGreaterEqual(len(listed), 50)
        self.assertEqual(set(self.entrants('Aberration')), listed)
        self.assertEqual(self.lists[CUPS.index('Aberration')][1], [RULE_MARK, 8, 23])

    def test_the_type_cups_take_champion_and_up_of_their_type_as_partners_and_rivals(self):
        # 2026-12-17 (Panon): "The criteria for the player's partner and the rivals is the same: Champion, Ultimate or Mega of
        # that Type"; the types are the council's lists (a species in several lists has several types); the cup tag has one
        # bit per type (species.TYPE_BITS), the rule is kind 8 and the rival list is empty (no id list of its own)
        bits = {'Dino': ('dino', 27), 'Wing': ('wing', 28), 'Animal': ('animal', 29), 'Human': ('human', 30),
                'Beetle': ('beetle', 31), 'Aberration': ('aberration', 23)}
        self.assertEqual(S.TYPE_BITS, {k: b for k, b in bits.values()})
        for cup, (kind, bit) in bits.items():
            want = {t for t, s in self.species.items() if 'partner' in s and kind in s['types'] and self.level(t) >= 4
                    and t not in TYPE_CUP_EXCLUDED}
            self.assertGreaterEqual(len(want), 15, cup)
            self.assertEqual(set(self.entrants(cup)), want, cup)
            for view in [SCRIPT] + COPIES:
                lists = cup_lists(view.with_suffix('.py').read_text(), (2, 3))
                self.assertEqual(lists[CUPS.index(cup)], ([RULE_MARK, 8, bit], [RULE_MARK, 10, 13] if cup == 'Beetle' else []), (view, cup))
            for t, s in self.species.items():
                self.assertEqual(S.cup_tag(s) >> bit & 1, int(kind in s['types'] and self.level(t) >= 4 and t not in TYPE_CUP_EXCLUDED), (cup, s['name']))
        # a Rookie never has a type bit; the wiki's lists are the council's (a few names the lists spell differently are checked below)
        self.assertEqual([t for t, s in self.species.items() if self.level(t) < 4 and S.cup_type_bits(s)], [])
        by = {s['name']: s for s in self.species.values() if 'partner' in s}
        for name, kinds in (('Greymon', ['dino']), ('Kabuterimon', ['wing', 'beetle']), ('Kimeramon', ['dino', 'wing', 'animal', 'human', 'aberration', 'beetle']),
                            ('Garurumon', ['animal']), ('Angemon', ['wing', 'human']), ('Digmon', ['beetle']),
                            ('Suijinmon', ['aberration']), ('Lighdramon', ['animal'])):
            if name in by:
                self.assertEqual(sorted(by[name]['types']), sorted(kinds), name)

    def test_the_seven_new_species_keep_their_types_but_are_in_no_type_cup(self):
        # 2026-12-18 (council): they are partner species whose types stay in the species data (wiki, tags) but they neither
        # enter nor are drawn in the Dino, Beast, Human and Aberration cups: their type-cup bits are unset
        names = {483: 'FeralGreymon', 484: 'WereGururumon', 485: 'MetalGururumon', 486: 'ZwartOmnimon', 487: 'Citramon',
                 488: 'Magemon', 489: 'Kogamon'}
        self.assertEqual(TYPE_CUP_EXCLUDED, set(names))
        doc = json.load(open(ROOT / 'content/tables/cup-types.json'))
        self.assertEqual(set(doc['_excludedFromCups']), set(names))
        for t, name in names.items():
            s = self.species[t]
            self.assertEqual(s['name'], name)
            self.assertTrue(s['types'], name)   # the types stay
            self.assertEqual(S.cup_tag(s) >> 23 & 1, 0, name)
            self.assertEqual(S.cup_tag(s) >> 27 & 0x1f, 0, name)
            for cup in ('Dino', 'Animal', 'Human', 'Aberration', 'Wing', 'Beetle'):
                self.assertNotIn(t, self.entrants(cup), (name, cup))

    def test_the_seven_new_species_are_a_rival_of_no_cup_for_any_partner_stage(self):
        # 2026-12-18 (council): rivals come from the cup tag's rival bit 18 (every rule kind of STD_pickOpponents asks it: the
        # tag pool, the Beetle Cup's six and its final) or from an id the cup's own lists name. The seven have the bit unset
        # even when they are in the archive's partner list, and no list of any cup names them: no partner stage draws them
        seven = TYPE_CUP_EXCLUDED
        for t in seven:
            s = self.species[t]
            self.assertIn('partner', s, t)   # still partner species: they may be raised and enter
            self.assertEqual(S.cup_tag(s, True) >> 18 & 1, 0, t)
            self.assertEqual(S.cup_tag(s, True) >> 23 & 1, 0, t)
            self.assertEqual(S.cup_tag(s, True) >> 27 & 0x1f, 0, t)
            self.assertEqual(S.cup_tag(s, True) >> 14 & 1, 0, t)   # not a Beetle final
        others = [t for t, s in self.species.items() if 'partner' in s and self.level(t) >= 3 and t not in seven]
        self.assertTrue(all(S.cup_tag(self.species[t], True) >> 18 & 1 for t in others))   # nobody else lost the bit
        for view in [SCRIPT] + COPIES:
            for c, lists in zip(CUPS, cup_lists(view.with_suffix('.py').read_text(), (0, 1, 2, 3))):
                for lst in lists:
                    self.assertFalse(seven & set(lst), (view, c))
        patch = (ROOT / 'mods/patches/Rule-cups-a-species-obtained-by-recruiting-an-NPC-is.patch').read_text()
        beetle = (ROOT / 'mods/patches/Beetle-Cup-six-rivals-from-every-Beetle-type-Rookie-.patch').read_text()
        grade = (ROOT / 'mods/patches/Grade-cups-the-rivals-are-every-partner-species-of-t.patch').read_text()
        self.assertIn('CUP_TAG_RIVAL', patch + beetle + grade)
        self.assertIn('STD_GRADE_RIVALS_PARTNERS_ONLY\t1', grade)   # the Grade cups need the rival bit too

    def test_beetle_cup_rivals_are_every_beetle_rookie_to_ultimate_and_a_final_of_two(self):
        # 2026-12-18 (Panon): six rivals at random from all Beetle-type species of Rookie, Champion and Ultimate (not Mega, not
        # Baby), recruited or not, and the final is HerculesKabuterimon or GranKuwagamon (+15 % on every stat); the partner entry
        # (kind 8, bit 31: Champion and up) does not change. The rival rule is kind 10 (CUP_RULE_TAG_FINAL) on bit 13 in the
        # rival list; bit 14 marks the two finalists; the pool needs the arena's rival mark (bit 18), a partner species
        pool = {t for t, s in self.species.items() if 'partner' in s and 'beetle' in s['types'] and 3 <= S.LEVELS.index(s['level']) <= 5}
        finalists = {t for t, s in self.species.items() if 'partner' in s and s['name'] in ('HerculesKabuterimon', 'GranKuwagamon')}
        self.assertEqual(len(finalists), 2)
        self.assertEqual({self.species[t]['level'] for t in finalists}, {'mega'})
        self.assertEqual(len(pool), 20)
        self.assertEqual({s['level'] for t, s in self.species.items() if t in pool}, {'rookie', 'champion', 'ultimate'})
        self.assertTrue(finalists <= {t for t, s in self.species.items() if 'beetle' in s['types']})
        for t, s in self.species.items():
            tag = S.cup_tag(s, 'partner' in s)
            self.assertEqual(tag >> 13 & 1, int('beetle' in s['types'] and s['level'] in ('rookie', 'champion', 'ultimate')), s['name'])
            self.assertEqual(tag >> 14 & 1, int('beetle' in s['types'] and s['name'] in ('HerculesKabuterimon', 'GranKuwagamon')), s['name'])
            if tag >> 13 & 3:
                self.assertEqual(tag >> 18 & 1, int('partner' in s), s['name'])      # the rival mark: a partner species, Rookie or higher
            self.assertFalse(tag >> 13 & 1 and tag >> 14 & 1)
        # a rival of the pool may be any recruitment state: none of them is bound to the recruit mark by the rule (the C filter skips it for kind 10)
        for view in [SCRIPT] + COPIES:
            lists = cup_lists(view.with_suffix('.py').read_text(), (2, 3))
            self.assertEqual(lists[CUPS.index('Beetle')], ([RULE_MARK, 8, 31], [RULE_MARK, 10, 13]), view)
        # the entrants stay the Champion-and-up partner species of the type (the type-cup test above); the rival list never lets one in
        self.assertEqual(self.holds([RULE_MARK, 8, 31], next(iter(finalists))), True)

    def test_version_h_cup_takes_exactly_its_twenty_and_opens_when_the_game_is_finished(self):
        # 2026-12-17 (Panon): entrants and rivals are the same twenty species (rule kind 9, bit 24); the cup opens once every
        # one of them the player recruits was recruited; since 2026-12-26 (content reset: the 19 recruits are gone) it opens when the
        # game is finished (requirement kind 100, trigger 50). Bit 25 is retired: no species carries it, the list stays as the slot
        import json
        types = json.load(open(ROOT / 'content/tables/cup-types.json'))
        names = ('Veemon Hawkmon Armadillomon Candlemon Mushroomon Floramon Tapirmon Kotemon Bearmon Digmon Wizardmon Starmon '
                 'Kiwimon Clockmon Phantomon Triceramon Zudomon Pumpkinmon Datamon Knightmon').split()
        want = sorted(t for t, s in self.species.items() if 'partner' in s and s['name'] in names)
        self.assertEqual(len(want), 20)
        self.assertEqual(sorted(types['versionH']), want)
        self.assertEqual(sorted(self.entrants('VersionH')), want)
        self.assertEqual(self.lists[CUPS.index('VersionH')][1], [RULE_MARK, 9, 24])
        self.assertNotIn('versionHRecruit', types)
        self.assertEqual(types['unused25'], [])
        self.assertEqual(list(k for k in types if not k.startswith('_')).index('filth'), 3)   # bit 26: unchanged
        for view in [SCRIPT] + COPIES:
            lists = cup_lists(view.with_suffix('.py').read_text(), (0, 3))
            self.assertEqual(lists[CUPS.index('VersionH')][0], [1, 0, 100], view)
        for t in want:       # the arena draws only species it may raise: every one of them is a rival species
            self.assertTrue(S.cup_tag(self.species[t], True) >> 24 & 1)
            self.assertEqual(S.cup_tag(self.species[t]) >> 25 & 1, 0)

    def test_machinedramon_enters_the_metalic_cup(self):
        machinedramon = next(t for t, s in self.species.items() if s['name'] == 'Machinedramon')
        self.assertTrue(self.holds(self.lists[CUPS.index('Metalic')][1], machinedramon))

    def test_no_grade_cup_has_an_over_level_list(self):
        # a grade cup takes only the levels it is named for, so nobody who can enter it is over its level
        for cup in ('D', 'C', 'B', 'A', 'S'):
            self.assertEqual(self.lists[CUPS.index(cup)][0], [], cup)

    def test_grade_cups_take_exactly_their_levels(self):
        for cup, levels in (('D', {3, 4}), ('C', {3, 4}), ('B', {4, 5}), ('A', {5, 6}), ('S', {6})):
            entrants = self.entrants(cup)
            self.assertEqual({self.level(t) for t in entrants}, levels, cup)
            every = [t for t, s in self.species.items() if 'partner' in s and self.level(t) in levels]
            self.assertEqual(sorted(entrants), sorted(every), cup)
        for name in ('Gigadramon', 'MetalEtemon'):    # shut out of B and A until 2026-12-17 (the original's list lacks 64, 65)
            t = next(t for t, s in self.species.items() if s['name'] == name and 'partner' in s)
            self.assertTrue(self.holds(self.lists[CUPS.index('A')][1], t), name)
            self.assertTrue(self.holds(self.lists[CUPS.index('S' if self.level(t) == 6 else 'B')][1], t), name)

    def test_grade_rivals_keep_to_the_level_of_the_cup(self):
        # Panon 2026-12-17: the rival list of a Grade cup is a rule (kind 6) of the stages of its enemies, not a list of ids:
        # D and E Rookie and Champion / Rookie only (as the entrants), C Champion, B Champion and Ultimate, A Ultimate, S Mega
        for copy in [SCRIPT] + COPIES:
            view = cup_lists(copy.with_suffix('.py').read_text(), (3,))
            for cup, mask in (('D', 24), ('C', 16), ('B', 48), ('A', 32), ('S', 64)):
                self.assertEqual(view[CUPS.index(cup)][0], [RULE_MARK, 6, mask], (copy.parent.name, cup))
            for cup in ('D', 'C', 'B', 'A', 'S'):     # no entry requirement either: the stage is the only criterion
                self.assertEqual(cup_lists(copy.with_suffix('.py').read_text(), (0,))[CUPS.index(cup)][0], [0, 0, 0], cup)

    def test_every_raisable_rookie_up_enters_a_grade_cup(self):
        for t, s in self.species.items():
            if 'partner' in s and self.level(t) >= 3:
                self.assertTrue(any(self.holds(self.lists[CUPS.index(c)][1], t) for c in 'DCBAS'), s['name'])

    def test_every_cup_opens_with_the_flags_the_build_can_set(self):
        # A cup is listed only when its requirement (minimum, wins, kind) holds: isTournamentEnabled (dget.c, as patched),
        # modelled by cup_opens below. The build sets the triggers 200 + id below 112 only for city residents (lower.py,
        # recruit and recruitable), so every requirement must be met by the residents alone. Not modelled: kind 2 also
        # counts the screen's own list (the original's). Kind 100 (the VH Cup) asks for the ending: closed until the game is finished.
        from dws import recruitment
        set_ = {t for t in recruitment.roster() if t < 112}
        for view in [SCRIPT] + COPIES:
            for cup, (requirement, last) in zip(CUPS, cup_lists(view.with_suffix('.py').read_text(), (0, 3))):
                self.assertEqual(cup_opens(requirement, last, set_), requirement[2] != 100, (view.parent.name, cup, requirement))
                self.assertTrue(cup_opens(requirement, last, set_, beaten=True), (view.parent.name, cup, requirement))

    def test_an_empty_requirement_list_counts_the_residents_up_to_the_kind(self):
        self.assertTrue(cup_opens([8, 4, 61], [], {1, 2, 3, 61, 100, 101, 102, 103}))
        self.assertFalse(cup_opens([8, 4, 61], [], {1, 2, 3, 62, 100, 101, 102, 103}))    # three up to id 61
        self.assertFalse(cup_opens([8, 4, 61], [], {1, 2, 3, 4, 5, 6, 7}))               # seven residents
        patch = (ROOT / 'mods/patches/Type-cups-open-again-an-empty-requirement-list-count.patch').read_text()
        self.assertIn('for (trigIdx = 0; trigIdx <= reqType; trigIdx++)', patch)

    def test_a_version_cup_takes_only_its_v_pet(self):
        for cup, ids in VERSION_CUPS.items():
            self.assertEqual(sorted(self.entrants(cup)), [t for t in ids if 'partner' in self.species[t]], cup)

    def test_the_version_cups_hold_the_council_pools_in_both_lists(self):
        # 2026-12-17 (Panon): one pool of twelve per Version cup, the entrants and the rivals alike, by the species' own names
        pools = {'Version1': 'Agumon Betamon Greymon Tyrannomon Meramon Devimon Airdramon Seadramon Numemon VirusGreymon Mamemon Monzaemon',
                 'Version2': 'Gabumon Elecmon Garurumon Kabuterimon Angemon Frigimon Birdramon Whamon Vegiemon SkullGreymon MetalMamemon Vademon',
                 'Version3': 'Patamon Kunemon Unimon Centarumon Ogremon Bakemon Shellmon Drimogemon Sukamon Andromon Giromon Etemon',
                 'Version4': 'Biyomon Palmon Monochromon Kokatorimon Leomon Kuwagamon Coelamon Mojyamon Nanimon Megadramon Piximon Digitamamon',
                 'Version0': 'Penguinmon Hagurumon ToyAgumon Gotsumon Ninjamon Tankmon MegaSeadramon Panjyamon Gigadramon Otamamon Gekomon Myotismon'}
        # species 63 is Panjyamon (named IceLeomon until 2026-12-18)
        by_name = {s['name']: t for t, s in self.species.items() if 'partner' in s and t < 224}
        for view in [SCRIPT] + COPIES:
            lists = cup_lists(view.with_suffix('.py').read_text(), (2, 3))
            for cup, names in pools.items():
                want = sorted(by_name[n] for n in names.split())
                self.assertEqual(len(set(want)), 12, cup)
                eligible, rivals = lists[CUPS.index(cup)]
                self.assertEqual(sorted(eligible[3:]), want, (view, cup))
                self.assertEqual(sorted(rivals), want, (view, cup))

    def test_a_version_cup_opens_only_with_every_recruitable_digimon_of_its_list(self):
        # 2026-12-17 (Panon): V1 to V4 need all twelve recruited; V0 needs Penguinmon, Ninjamon and Myotismon (the only
        # three of its list a player can recruit); the requirement counts the set flags of the rival list's ids
        from dws import recruitment
        roster = recruitment.roster()
        for view in [SCRIPT] + COPIES:
            lists = cup_lists(view.with_suffix('.py').read_text(), (0, 3))
            for cup in ('Version1', 'Version2', 'Version3', 'Version4', 'Version0'):
                (least, wins, kind), rivals = lists[CUPS.index(cup)]
                self.assertEqual((wins, kind), (0, 0), (view, cup))
                self.assertEqual(least, len(roster.intersection(rivals)), (view, cup))
            self.assertEqual(lists[CUPS.index('Version0')][0][0], 3)
            self.assertEqual(lists[CUPS.index('Version1')][0][0], 12)

    def test_an_attribute_cup_takes_every_partner_species_of_its_attribute(self):
        # 2026-12-17 (Panon): entrants and rivals are every partner species, Rookie and up, of the attribute (rule kind 2, no
        # rival list); the 29-30 recruitable originals among them are rivals only once recruited (STD_pickOpponents)
        for cup, value in (('Vaccine', 2), ('Data', 1), ('Virus', 3)):
            lists = self.lists[CUPS.index(cup)]
            self.assertEqual(lists[1], [RULE_MARK, 2, value], cup)
            for t, s in self.species.items():
                if 'partner' in s and self.level(t) >= 3:
                    self.assertEqual(t in self.entrants(cup), (S.cup_tag(s) >> 10 & 3) == value, (cup, s['name']))

    def test_a_level_cup_takes_only_that_level(self):
        for cup, level in (('Rookie', 3),):   # cup 23, shown as Grade E; the Champion, Ultimate and Mega cups no longer exist
            entrants = self.entrants(cup)
            self.assertTrue(entrants and all(self.level(t) == level for t in entrants), cup)

    def test_every_new_cup_fills_its_bracket(self):
        # the arena draws seven rivals from the species the rule takes; a level cup has only its own level to draw from
        # (the Ultimate-and-Mega specialty cups, any slot since 2026-12-22: Holy has 9 entrants, the rest 10 or more)
        short = set()
        for cup in CUPS[23:]:
            self.assertGreaterEqual(len(self.entrants(cup)), 5 if cup in short else 8, cup)

    def test_field_cups_draw_no_mega_rival_but_a_mega_may_enter(self):
        # Council 2026-12-17: STD_pickOpponents skips a Mega as a rival for rule kind 4 only (std_setup.c); the entry list is
        # unchanged, so Megas still enter. Every Field cup keeps at least seven non-Mega partner rivals (Rookie and up).
        field_cups = CUPS[30:38]
        self.assertEqual([c for c, (_, e) in zip(CUPS, self.lists) if e[:2] == [RULE_MARK, 4]], field_cups)
        for cup in field_cups:
            entrants = self.entrants(cup)
            self.assertTrue(any(self.level(t) == 6 for t in entrants), cup)
            rivals = [t for t in entrants if self.level(t) != 6]
            self.assertGreaterEqual(len(rivals), 7, cup)
        # a species of several Fields enters, and is a rival in, every Field cup of its Fields (the tag holds one bit per Field)
        multi = [t for t, s in self.species.items() if 'partner' in s and len(s.get('fields', [])) > 1 and self.level(t) in (3, 4, 5)]
        self.assertTrue(multi)
        for t in multi:
            for f in self.species[t]['fields']:
                self.assertIn(t, self.entrants(field_cups[S.FIELDS.index(f)]) if S.FIELDS.index(f) < 8 else [t], (t, f))

    def test_field_cups_rivals_are_every_rookie_champion_and_ultimate_of_the_field_whatever_the_partner(self):
        # 2026-12-18 (council): the eight Field cups use one rule (kind 4 of the Field's bit, no ids and no rival list of their
        # own); their rivals are all the Rookie, Champion and Ultimate species tagged with the Field, no Mega, in no window of
        # the partner's stage (the partner may be of any stage, a Mega too). STD_pickOpponents skips the stage window for kind 4
        field_cups = CUPS[30:38]
        for view in [SCRIPT] + COPIES:
            lists = cup_lists(view.with_suffix('.py').read_text(), (2, 3))
            for i, cup in enumerate(field_cups):
                self.assertEqual(lists[CUPS.index(cup)], ([RULE_MARK, 4, i], []), (view, cup))
        for i, cup in enumerate(field_cups):
            rivals = [t for t, s in self.species.items() if 'partner' in s and 3 <= self.level(t) <= 5
                      and S.cup_tag(s) >> i & 1]
            self.assertGreaterEqual(len(rivals), 7, cup)
            self.assertEqual(set(rivals), {t for t in self.entrants(cup) if 3 <= self.level(t) <= 5}, cup)
        patch = (ROOT / 'mods/patches/Beetle-Cup-six-rivals-from-every-Beetle-type-Rookie-.patch').read_text()
        self.assertIn('if (pass == 0 && kind != CUP_RULE_FIELD && (kind == CUP_RULE_ATTRIBUTE ?', patch)
        self.assertIn('if (kind == CUP_RULE_FIELD && level >= LEVEL_MEGA) {',
                      (ROOT / 'mods/patches/Field-cups-a-Mega-is-never-drawn-as-a-rival-the-part.patch').read_text())

    def test_version_0_takes_exactly_its_twelve(self):
        # 2026-12-17: the twelve of the card, by id; every other Mega has Grade S and A
        names = ('Penguinmon Hagurumon ToyAgumon Gotsumon Ninjamon Tankmon MegaSeadramon Panjyamon Gigadramon Otamamon '
                 'Gekomon Myotismon').split()
        want = sorted(t for t, s in self.species.items() if 'partner' in s and s['name'] in names)
        self.assertEqual(len(want), 12)
        self.assertEqual(sorted(self.entrants('Version0')), want)
        self.assertEqual(self.lists[CUPS.index('Version0')][1][:3], [RULE_MARK, 0, 0])

    def test_a_specialty_cup_takes_every_ultimate_and_mega_with_that_specialty_in_any_slot(self):
        for cup, element in (('Fire', 'fire'), ('Grapple', 'battle'), ('ThunderWind', 'air'), ('Cool', 'ice'),
                             ('Nature', 'nature'), ('Metalic', 'mech'), ('Dark', 'dark'),
                             ('Holy', 'light'), ('Aqua', 'water'), ('Blade', 'weapon'), ('Gaia', 'earth')):
            entrants = set(self.entrants(cup))
            # 2026-12-17: Ultimate and Mega only; 2026-12-22 (Panon): the specialty in any of the three slots
            for t, s in self.species.items():
                if 'partner' in s and self.level(t) >= 3 and element in s['specialties']:
                    self.assertEqual(t in entrants, self.level(t) >= 5, (cup, s['name']))

    def test_the_specialty_tag_table_follows_the_cup_tags_and_marks_every_slot(self):
        # 2026-12-22 (Panon): rule kind 7 reads a second table of DIGI.DAT, right after the cup tags (same sector count): bits 12,
        # 15-17 and 18 as in the cup tag, bit 18 + n for the specialty n (1..12) in any slot
        for t, s in self.species.items():
            if 'partner' not in s:
                continue
            tag, spec = S.cup_tag(s, True), S.cup_specialty_tag(s, True)
            self.assertEqual(spec & (1 << 12 | 7 << 15 | 1 << 18), tag & (1 << 12 | 7 << 15 | 1 << 18), t)
            self.assertEqual({S.ELEMENTS[n - 1] for n in range(1, 13) if spec >> 18 + n & 1}, {x for x in s['specialties'] if x}, t)
        bumps = [t for t, s in self.species.items() if 'partner' in s and self.level(t) >= 5 and 'fire' in s['specialties'][1:]
                 and s['specialties'][0] != 'fire']
        self.assertTrue(bumps)                                  # a later slot now counts
        self.assertTrue(set(bumps) <= set(self.entrants('Fire')))
        patch = (ROOT / 'mods/patches/Specialty-cups-every-Ultimate-and-Mega-with-the-spec.patch').read_text()
        self.assertIn('CUP_SPECIALTY_ANY(tag, value)', patch)
        self.assertIn('kind == CUP_RULE_SPECIALTY_UPPER ? (int32_t)(ref >> 24) : 0', patch)

    def test_the_filth_cup_takes_filth_in_any_position_from_champion_up(self):
        # 2026-12-17 (Panon): "Champions, Ultimates and Megas: Digimon with the Filth specialty in any position"; a cup-tag bit
        # (cup-types.json "filth", bit 26, rule kind 8), since the tag holds only the first specialty
        entrants = set(self.entrants('Filth'))
        want = {t for t, s in self.species.items() if 'partner' in s and 'filth' in s['specialties'] and self.level(t) >= 4}
        self.assertEqual(entrants, want)
        self.assertGreaterEqual(len(want), 8)
        self.assertTrue(any(self.species[t]['specialties'][0] != 'filth' for t in want))   # the later positions count
        self.assertTrue(all(self.level(t) in (4, 5, 6) for t in want))                      # no Rookie
        self.assertEqual(self.lists[CUPS.index('Filth')], ([], [RULE_MARK, 8, 26]))
        types = json.load(open(ROOT / 'content/tables/cup-types.json'))
        self.assertEqual(list(k for k in types if not k.startswith('_')).index('filth'), 26 - 23)
        for t in want:
            self.assertEqual(S.cup_tag(self.species[t]) >> 26 & 1, 1, t)

    def test_recruit_species_are_rivals_only_once_recruited_and_never_asked_of_the_partner(self):
        # 2026-12-17 (Panon): in the Grade, attribute, Field, specialty and type cups (every rule cup, STD_pickOpponents) a
        # species obtained by recruiting an NPC is drawn as a rival only once recruited: cup-tag bit 12 marks exactly the city
        # residents, the disc's and Horizon's; the rule itself (cupRuleHolds) ignores the bit, so the partner entry asks nothing
        residents = {r['id'] for r in json.load(open(ROOT / 'content/tables/city-residents.json'))} | RETIRED
        self.assertLess(len([k for k in json.load(open(ROOT / 'content/tables/cup-types.json')) if k[0] != '_']) + 23, 28)   # the json bits stop before the type cups' 27 to 31
        for t, s in self.species.items():
            self.assertEqual(S.cup_tag(s) >> 12 & 1, int(t in residents), t)
            self.assertEqual(S.cup_tag(s) & ~(1 << 12), S.cup_tag(s) ^ (int(t in residents) << 12))
        # every rule cup keeps entrants that are residents (the entry is not gated) and still has rivals before any recruit
        for cup in ('Fire', 'Grapple', 'ThunderWind', 'Cool', 'Nature', 'Metalic', 'Dark', 'Holy', 'Aqua', 'Blade', 'Gaia', 'Filth'):
            entrants = set(self.entrants(cup))
            free = entrants - residents
            self.assertGreaterEqual(len(free), 3, cup)
            self.assertTrue(entrants & residents or cup in ('ThunderWind', 'Holy', 'Filth'), cup)
        for cup in ('Vaccine', 'Data', 'Virus', 'Grade A', 'Aberration'):
            if cup in CUPS:
                self.assertGreaterEqual(len(set(self.entrants(cup)) - residents), 7, cup)

    def test_every_recruit_fights_with_15_percent_by_the_same_tag_bit_that_keeps_it_out_until_recruited(self):
        # 2026-12-18 (council): the +15 % of STD_initializeOpponent used to be for ids below NUM_RECRUITABLE_DIGIMON (112) only, so
        # Horizon's 19 recruits fought without it. It is now also given by cup-tag bit 12 (the bit of the recruit-only rule): the
        # two rules cannot disagree
        horizon = [184, 185, 193, 219, 229, 235, 241, 243, 257, 263, 273, 280, 282, 287, 290, 294, 321, 351, 353]
        residents = {r['id'] for r in json.load(open(ROOT / 'content/tables/city-residents.json'))} | RETIRED
        self.assertEqual(sorted(t for t in residents if t >= 112), horizon)
        for t in horizon:
            self.assertEqual(S.cup_tag(self.species[t]) >> 12 & 1, 1, t)
        patch = (ROOT / 'mods/patches/Beetle-Cup-six-rivals-from-every-Beetle-type-Rookie-.patch').read_text()
        self.assertIn('STD_isRecruitSpecies(type)', patch)
        self.assertIn('return (tag & CUP_TAG_RECRUIT) != 0;', patch)
        self.assertIn('type < NUM_RECRUITABLE_DIGIMON || (STD_CUP_FINALIST != 0 && type == STD_CUP_FINALIST) || STD_isRecruitSpecies(type)', patch)

    def pool(self, element):
        """2026-12-22 (Panon): every partner species, the disc's and Horizon's, that is an Ultimate or a Mega with that specialty in any slot."""
        return {t for t, s in self.species.items() if 'partner' in s and element in s['specialties'] and self.level(t) >= 5}

    def test_a_specialty_cup_has_no_ids_of_its_own_and_no_rival_list(self):
        # the rule alone says who enters and who is drawn: no id beyond the rule (it used to carry the Ultimates and Megas
        # of the cup's original list, SkullGreymon in the Grapple Cup, Whamon and MegaSeadramon in the Cool Cup), and the
        # rival list is empty so nobody is added to the draw by a list
        from dws import recruitment
        for view in [SCRIPT] + COPIES:
            lists = cup_lists(view.with_suffix('.py').read_text(), (2, 3))
            for cup, element in SPECIALTY_UPPER.items():
                eligible, rivals = lists[CUPS.index(cup)]
                self.assertEqual(eligible, [RULE_MARK, 7, S.ELEMENTS.index(element) + 1], (view, cup))
                self.assertEqual(rivals, [], (view, cup))

    def test_specialty_cups_have_no_entry_requirement(self):
        # 2026-12-17 (Panon, the council's proposal): the specialty cups and the Dirty Cup ask for nothing to enter: whoever
        # meets the rule (a partner species, the disc's or Horizon's) may enter; the pool that may enter is also the pool of
        # rivals (std_setup.c STD_pickOpponents)
        for view in [SCRIPT] + COPIES:
            reqs = cup_lists(view.with_suffix('.py').read_text(), (0,))
            for cup in list(SPECIALTY_UPPER) + ['Filth']:
                self.assertEqual(reqs[CUPS.index(cup)][0], [0, 0, 0], (view, cup))
        self.assertGreaterEqual(len(self.pool('battle')), 20)        # Grapple: plenty of partner species

    def test_species_types_are_valid_and_follow_the_council_lists(self):
        for t, s in self.species.items():
            self.assertEqual(sorted(set(s.get('types', [])) - set(S.TYPES)), [], s['name'])
        # Panon's lists (2026-12-17): a species named in a list has the type; Champion and up are what the Type cups take.
        # 2026-12-18: the Rookies have types too (Panon's Rookie list; no cup takes them), and the NPC species 483 to 489 copy
        # the type of the species they are (FeralGreymon Greymon, Citramon Nanimon, Magemon Wizardmon, Kogamon Ninjamon,
        # WereGururumon, MetalGururumon, ZwartOmnimon)
        self.assertIn('beetle', S.TYPES)
        counts = {k: sum(1 for t, s in self.species.items() if 'partner' in s and k in s['types'] and S.LEVELS.index(s['level']) >= 4) for k in S.TYPES}
        self.assertEqual({k: v for k, v in counts.items() if k != 'baby'}, {'dino': 44, 'wing': 59, 'animal': 59, 'human': 80, 'aberration': 57, 'beetle': 17})
        rookies = {k: sum(1 for t, s in self.species.items() if 'partner' in s and k in s['types'] and s['level'] == 'rookie') for k in S.TYPES}
        self.assertEqual({k: v for k, v in rookies.items() if k != 'baby'}, {'dino': 10, 'wing': 7, 'animal': 17, 'human': 1, 'aberration': 8, 'beetle': 5})
        for t, a in ((465, 122), (483, 129), (487, 53), (488, 241), (489, 175), (484, 62), (485, 191), (486, 461)):
            self.assertEqual(self.species[t]['types'], self.species[a]['types'], t)
        # Panon 2026-12-18: every Fresh and In-Training species is the type Baby, and only they; Baby is no cup type (no tag bit)
        self.assertEqual({t for t, s in self.species.items() if 'baby' in s['types']},
                         {t for t, s in self.species.items() if s['level'] in ('fresh', 'in-training')})
        self.assertNotIn('baby', S.TYPE_BITS)

    def test_every_species_grades_are_the_cups_it_can_enter(self):
        # Panon 2026-12-17: "grades" lists every Grade cup the species can enter, by the level windows of the cups' rule
        # (E Rookie; D and C Rookie and Champion; B Champion and Ultimate; A Ultimate and Mega; S Mega); none for Fresh or In-Training
        for t, s in self.species.items():
            want = [g for g in S.GRADES if s['level'] in S.GRADE_LEVELS[g]]
            self.assertEqual(s.get('grades', []), want, s['name'])
        for g, cup in zip(S.GRADES, 'EDCBAS'):
            if g == 'E':
                continue
            for t in self.entrants(cup):
                self.assertIn(g, self.species[t]['grades'], (cup, t))


class GradeE(unittest.TestCase):
    """The lowest grade is Grade E (the Rookie cup, 23), held every day; the game has no Grade R."""

    def test_grade_e_is_held_every_day_and_cup_5_never(self):
        root = Path(__file__).resolve().parents[1]
        days = json.loads((root / 'content/tables/tournaments.json').read_text())['tournaments']['schedule']
        self.assertEqual(len(days), 30)
        for day, row in enumerate(days):
            self.assertIn(23, row, day)
            self.assertNotIn(5, row, day)
            held = [c for c in row if c != 255]
            self.assertEqual(len(held), len(set(held)), day)

    def test_calendar_v3_every_cup_but_grade_e_is_held_on_days_n_and_n_plus_15(self):
        # Arena calendar v3 (Panon, 2026-12-18): row = DAY % 30 (player day N = row N - 1); days 16-30 repeat 1-15; every cup but
        # Grade E is held exactly on days N and N + 15; at most 5 cups a day; the Beetle Cup (22, held in Beetle Land), 24-26 and 5 are not in it
        root = Path(__file__).resolve().parents[1]
        days = json.loads((root / 'content/tables/tournaments.json').read_text())['tournaments']['schedule']
        self.assertEqual(days[15:], days[:15])
        expected = set(range(0, 5)) | set(range(6, 22)) | {23} | set(range(27, 45))
        seen = set()
        for n, row in enumerate(days):
            self.assertEqual(len(row), 6, n)
            held = [c for c in row if c != 255]
            self.assertEqual(row[:len(held)], held, n)             # 255 pads the tail only (the game stops reading at 0xff)
            self.assertLessEqual(len(held), 5, n)
            self.assertEqual(held[0], 23, n)
            seen |= set(held)
            for c in held[1:]:
                self.assertIn(c, days[(n + 15) % 30], (n, c))
                if c != 0:
                    self.assertNotIn(c, days[(n + 1) % 30], (n, c))      # no cup on consecutive days (Grade D apart)
        self.assertEqual(seen, expected)
        self.assertTrue(seen.isdisjoint({5, 22, 24, 25, 26}))
        for c in expected - {23, 0, 1, 2, 3, 4}:         # the Grade cups D to S come several times a cycle, the others once
            self.assertEqual(sum(c in row for row in days), 2, c)
        for c, per_cycle in ((0, 9), (1, 5), (2, 4), (3, 4), (4, 2)):
            self.assertEqual(sum(c in row for row in days[:15]), per_cycle, c)
        self.assertEqual(sum(23 in row for row in days), 30)

    def test_no_language_names_a_grade_r(self):
        root = Path(__file__).resolve().parents[1]
        for path in sorted((root / 'text').glob('*/names.json')):
            names = json.loads(path.read_text())
            if 'main.STR_TOURNAMENT_NAME_ROOKIE_CUP' not in names:      # the local disc extractions (us, jp, ...)
                continue
            self.assertEqual(names['main.STR_TOURNAMENT_NAME_ROOKIE_CUP'], names['main.STR_TOURNAMENT_NAME_GRADE_R'], path)
            self.assertNotRegex(names['main.STR_TOURNAMENT_NAME_ROOKIE_CUP'], r'R(?:級|级)?$', path)
        for path in sorted((root / 'text').glob('*/dialogue/*.json')):
            for key, pages in json.loads(path.read_text()).items():
                if re.match(r's(102|168|209|213)\.sec10\.u(5|22)$', key):
                    self.assertNotRegex(pages[0][0], r'R(?: ?-|級|级|－)', (path, key))


if __name__ == '__main__':
    unittest.main()
