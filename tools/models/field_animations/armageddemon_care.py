"""Armageddemon's care gestures, condition idles, eating, sleep, HP training and block on its spider legs (species 407).

The import's five care clips were the source game's: the body rocked on stiff legs, so four or all six soles left the
floor at once (up to about 230 units) while the tail and the legs went 170-260 units through it. They are authored again
on the six-legged rig of `armageddemon_gait.py`: the body moves over soles that stay planted (each leg solved from its
sole every tick, its lowest vertex on the floor), and at most two legs are in the air at any tick, one pair or two single
steps, the way the idle lifts a forefoot. Nothing goes under the floor.

- Happy gesture (slot 5, 57 ticks): a small dip, then the body rises and tips its head up, the forelegs tap the air one
  after the other, the jaw opens with the cry and the tail lifts and wags, a beat behind the body; it settles back.
- Unhappy gesture (slot 7, 47 ticks): a sigh, the body sinks, the neck and head droop and shake slowly, the tail sags
  (above the floor), one foreleg scuffs the ground, and it straightens again.
- Toilet (slot 10, 51 ticks): the rear lowers and the tail rises high, the body strains and shivers, then the relief at
  the second cue lifts it; the rear legs shuffle once each before it settles.
- Scolded (slot 12, 41 ticks): it flinches back and low with the first cue, the head ducks aside and both forelegs come
  up before the face, it cowers trembling and comes back up.
- Refuse (slot 13, 55 ticks): it leans back and turns away, shakes its head three times with the cue, stamps one
  foreleg and the tail flicks.
- Eat (slot 8, 41 ticks): the body lowers and the head goes down to the food, the jaw opens and snaps shut at each of
  the two bite cues and chews; it rises again. The import's clip pushed the head and forelegs 158 units through the floor.
- Asleep (slot 9, 60 ticks, its last pose held while it sleeps): a yawn at the cue, then the body settles 75 units
  down between its planted feet, the knees rising, the head resting low and the tail curled aside. It does not return to
  the idle. The import's clip folded the legs 274 units through the floor.
- HP training (0x1B, a 24-tick loop with two footfall cues; it played the battle walk 0x23, with four feet off the
  floor at once): it walks in place two legs at a time, front right with rear left, front left with rear right, then the
  middle pair, the body dipping as each pair lands. 0x23 keeps its own clip.
- Block (0x25, 19 ticks): it draws back and low, both forelegs come up before the face, the body jolts at the blow and
  straightens. The import's clip sank 51 units.

Every clip but the sleep starts and ends on the field idle's first pose, keeps the import's length and sound cues and has no root
travel (the scolded and refuse clips slid the whole spider about 100 units).

The condition idles had the same fault: sick, hungry, needs the toilet and sleepy (slots 14-17, one 30-tick clip) tipped
the body forward so the forefeet went 50-150 units through the floor and the hind feet hung in the air (the care-idle
stage's 80-unit lift then held four feet 75-140 units up), and the unhappy idle (19) reared up on its hind legs. They are
loops now, over the field idle's own 72-tick breathing and sway, with a held posture and a slow layer per condition,
every foot planted:

- Sick (14): low and hunched, the head hanging and turning slowly, two short shudders a loop.
- Hungry (15): the head low, looking down and from side to side, the jaw working twice.
- Needs the toilet (16): restless, the body sways from side to side with the tail up, each hind foot shuffles once.
- Sleepy (17): the head sinks slowly and catches itself twice a loop, one yawn.
- Unhappy (19): low, the head down, a slow sway of the head and body, a foreleg scuffs once.

The care-idle stage (content/models/imports/care-idles.json) no longer repairs 14-17 and 19 for this species; it still
retimes 1 and 18. Mesh and every other slot stay exact.

Offline only (player builds replay the pinned delta): `tools/models/edit.py get 407` on the commit before this change,
then `python3 -m tools.models.field_animations.armageddemon_care --source THAT.MMD --out AFTER.MMD` and `edit.py put 407
AFTER.MMD` (407 has no field overlay to repin).
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import animsheet  # noqa: E402
import mmd  # noqa: E402
import motioncyclelayer  # noqa: E402
import motionstorage  # noqa: E402
from motiondiscidentity import changed_programs  # noqa: E402
from tools.models.field_animations import armageddemon_gait as g  # noqa: E402
from tools.models.field_animations.lillymon_flight import Rig  # noqa: E402

SPECIES, NB = g.SPECIES, g.NB
SOURCE = 'bc6a7954abbe511a294fe950eb29576f6dd64e190c785153490058d7996bb9fc'   # edit.py get 407 before this change
BODY, NECK, HEAD, JAW, TAIL = g.BODY, g.NECK, g.HEAD, g.JAW, g.TAIL
MAX_LIFTED = 2          # legs in the air at one tick
LIFTED = 6.             # a sole this far over the floor is in the air
FLOOR = 1.              # no vertex lower than the idle's lowest by more than this
MAX_ERROR = 1.5

# Each clip: its length in ticks, keyed channels (tick, value) eased between keys, and the leg steps
# (leg, first tick, last tick, rise, forward reach, outward). Body: up (units), back (units, +z is back), side (units),
# pitch (degrees about x: + tips the head down and the tail up), yaw, roll. Neck/head: pitch and yaw. Jaw: opening.
# Tail: pitch (+ lifts it), yaw; each tail bone plays the curve TAIL_LAG ticks after the one before it.
TAIL_LAG = 2
CLIPS = {
    5: dict(n=57, keys=dict(
        up=[(0, 0), (6, -14), (15, 52), (22, 44), (29, 56), (37, 42), (47, -6), (53, 2), (57, 0)],
        pitch=[(0, 0), (6, 4), (15, -12), (25, -9), (36, -11), (47, 2), (57, 0)],
        roll=[(0, 0), (12, 0), (18, 5), (24, -5), (30, 5), (36, -5), (44, 1), (57, 0)],
        neck=[(0, 0), (7, 8), (16, -16), (24, -20), (37, -12), (48, 4), (57, 0)],
        head=[(0, 0), (8, 8), (17, -16), (25, -20), (38, -10), (49, 4), (57, 0)],
        head_yaw=[(0, 0), (18, 0), (24, 12), (30, -12), (36, 10), (44, 0), (57, 0)],
        jaw=[(0, 0), (18, 0), (22, 32), (28, 26), (33, 6), (38, 16), (43, 0), (57, 0)],
        tail=[(0, 0), (7, -3), (17, 26), (38, 22), (47, -2), (51, 0)],
        tail_yaw=[(0, 0), (13, 0), (18, 18), (24, -18), (30, 18), (36, -18), (42, 8), (47, -2), (51, 0)]),
        steps=[('RF', 12, 21, 95, 30, 10), ('LF', 19, 28, 95, 30, 10), ('RF', 26, 35, 90, 28, 10),
               ('LF', 33, 42, 80, 24, 10)]),
    7: dict(n=47, keys=dict(
        up=[(0, 0), (4, 10), (13, -42), (27, -46), (38, -30), (47, 0)],
        back=[(0, 0), (13, 18), (34, 20), (47, 0)],
        pitch=[(0, 0), (4, -3), (14, 4), (30, 4), (40, 2), (47, 0)],
        neck=[(0, 0), (4, -6), (15, 13), (32, 14), (42, 4), (47, 0)],
        head=[(0, 0), (5, -6), (16, 16), (33, 18), (43, 4), (47, 0)],
        head_yaw=[(0, 0), (15, 0), (20, 16), (26, -16), (32, 12), (37, 0), (47, 0)],
        jaw=[(0, 0), (2, 12), (6, 0), (15, 10), (19, 0), (47, 0)],
        tail=[(0, 0), (4, 4), (14, -4), (30, -4), (42, 0), (47, 0)],
        tail_yaw=[(0, 0), (16, 0), (24, 8), (32, -6), (40, 0), (47, 0)]),
        steps=[('RF', 24, 35, 40, -24, 6)]),
    10: dict(n=51, keys=dict(
        up=[(0, 0), (8, -26), (26, -32), (30, 14), (38, 6), (51, 0)],
        pitch=[(0, 0), (8, -12), (26, -14), (31, -2), (40, 0), (51, 0)],
        roll=[(0, 0), (14, 0), (16, 3), (18, -3), (20, 3), (22, -3), (24, 3), (26, 0), (51, 0)],
        neck=[(0, 0), (8, 6), (24, 8), (30, -8), (40, 2), (51, 0)],
        head=[(0, 0), (9, 6), (24, 8), (31, -10), (41, 2), (51, 0)],
        jaw=[(0, 0), (2, 14), (6, 0), (26, 0), (29, 18), (34, 0), (51, 0)],
        tail=[(0, 0), (10, 40), (26, 44), (32, 20), (44, 0), (51, 0)],
        tail_yaw=[(0, 0), (29, 0), (34, 12), (40, -8), (45, 0), (51, 0)]),
        steps=[('RR', 33, 41, 60, -24, 8), ('LR', 40, 48, 60, -24, 8)]),
    12: dict(n=41, keys=dict(
        up=[(0, 0), (4, 8), (9, -50), (24, -46), (34, -8), (41, 0)],
        back=[(0, 0), (4, -8), (9, 64), (24, 58), (35, 8), (41, 0)],
        pitch=[(0, 0), (4, -3), (9, 8), (24, 7), (34, 0), (41, 0)],
        roll=[(0, 0), (9, 3), (14, -2), (16, 2), (18, -2), (20, 2), (22, -2), (26, 0), (41, 0)],
        yaw=[(0, 0), (9, 12), (26, 10), (36, 0), (41, 0)],
        neck=[(0, 0), (4, -6), (9, 18), (24, 20), (35, 0), (41, 0)],
        neck_yaw=[(0, 0), (9, 22), (25, 18), (36, 0), (41, 0)],
        head=[(0, 0), (5, -6), (10, 20), (25, 18), (36, 0), (41, 0)],
        head_yaw=[(0, 0), (10, 16), (26, 12), (36, 0), (41, 0)],
        jaw=[(0, 0), (6, 0), (8, 20), (12, 2), (41, 0)],
        tail=[(0, 0), (5, 8), (11, -4), (26, -4), (35, 0), (41, 0)],
        tail_yaw=[(0, 0), (6, 0), (11, -28), (26, -24), (35, 0), (41, 0)]),
        steps=[('RF', 7, 28, 115, -10, -6), ('LF', 8, 29, 115, -10, -6)]),
    13: dict(n=55, keys=dict(
        up=[(0, 0), (6, 12), (14, 16), (40, 12), (48, 0), (55, 0)],
        back=[(0, 0), (8, 48), (36, 44), (46, 4), (55, 0)],
        pitch=[(0, 0), (8, -7), (36, -6), (46, 0), (55, 0)],
        yaw=[(0, 0), (9, -18), (36, -16), (46, 0), (55, 0)],
        neck=[(0, 0), (8, -10), (36, -8), (46, 0), (55, 0)],
        neck_yaw=[(0, 0), (9, -18), (36, -16), (47, 0), (55, 0)],
        head_yaw=[(0, 0), (9, -12), (13, 22), (18, -22), (23, 22), (28, -18), (33, 6), (40, -10), (48, 0), (55, 0)],
        head=[(0, 0), (9, -8), (36, -6), (47, 0), (55, 0)],
        jaw=[(0, 0), (8, 0), (10, 18), (14, 0), (55, 0)],
        tail=[(0, 0), (10, 12), (36, 10), (46, 0), (55, 0)],
        tail_yaw=[(0, 0), (12, 0), (16, 24), (20, -18), (25, 0), (34, 0), (38, 26), (43, -14), (49, 0), (55, 0)]),
        steps=[('LF', 30, 39, 90, 10, 6)]),
    8: dict(n=41, keys=dict(
        up=[(0, 0), (6, -12), (10, -32), (14, -26), (20, -30), (23, -32), (28, -24), (35, -8), (41, 0)],
        pitch=[(0, 0), (8, 9), (23, 11), (30, 6), (36, 1), (41, 0)],
        neck=[(0, 0), (8, 8), (11, 12), (15, 6), (20, 9), (24, 13), (28, 6), (36, 1), (41, 0)],
        head=[(0, 0), (9, 8), (12, 12), (16, 4), (21, 8), (25, 12), (29, 3), (37, 0), (41, 0)],
        jaw=[(0, 0), (6, 0), (9, 26), (11, 2), (13, 10), (15, 0), (19, 0), (22, 26), (24, 2), (26, 10), (28, 0), (30, 8),
             (32, 0), (34, 6), (36, 0), (41, 0)],
        tail=[(0, 0), (10, 6), (24, 6), (32, 0)],
        tail_yaw=[(0, 0), (20, 0), (24, 8), (27, -6), (30, 3), (32, 0)]),
        steps=[]),
    9: dict(n=60, hold=True, keys=dict(
        up=[(0, 0), (8, 6), (14, 10), (20, 0), (32, -40), (44, -68), (52, -75), (60, -75)],
        pitch=[(0, 0), (10, -5), (16, -5), (30, 1), (60, 2)],
        neck=[(0, 0), (10, -12), (15, -14), (22, 0), (40, 4), (52, 5), (60, 5)],
        head=[(0, 0), (10, -10), (15, -12), (22, 0), (42, 4), (54, 5), (60, 5)],
        jaw=[(0, 0), (8, 0), (13, 28), (18, 24), (22, 0), (60, 0)],
        tail=[(0, 0), (14, 6), (30, 2), (50, 4), (60, 4)],
        tail_yaw=[(0, 0), (40, 0), (54, 12), (60, 12)])),
    0x25: dict(n=19, keys=dict(
        up=[(0, 0), (4, -30), (6, -42), (13, -40), (17, -8), (19, 0)],
        back=[(0, 0), (4, 30), (6, 38), (8, 50), (10, 38), (13, 36), (17, 6), (19, 0)],
        pitch=[(0, 0), (4, 5), (13, 5), (17, 1), (19, 0)],
        roll=[(0, 0), (7, 0), (8, 2), (9, -2), (10, 1), (11, 0), (19, 0)],
        neck=[(0, 0), (1, 1), (5, 14), (13, 14), (18, 0), (19, 0)],
        head=[(0, 0), (1, 1), (5, 16), (13, 16), (18, 0), (19, 0)],
        tail=[(0, 0), (2, 1), (7, 12), (9, 12), (13, 0)],
        tail_yaw=[(0, 0), (6, 0), (8, 8), (10, -4), (12, 0)]),
        steps=[('RF', 2, 17, 100, -10, -6), ('LF', 2, 17, 100, -10, -6)]),
}
# The condition idles (sick 14, hungry 15, needs the toilet 16, sleepy 17, unhappy 19): loops over the field idle's own
# breathing and sway (its 72-tick cycle), with a held posture and a slow layer on top; every key ends where it starts.
IDLE_N = 72
LOOPS = {
    14: dict(n=72, keys=dict(
        up=[(0, -34), (18, -40), (36, -32), (54, -40), (72, -34)],
        back=[(0, 10), (72, 10)],
        pitch=[(0, 4), (72, 4)],
        roll=[(0, 0), (20, 0), (22, 2.5), (24, -2.5), (26, 2), (28, 0), (56, 0), (58, 2.5), (60, -2.5), (62, 2), (64, 0),
              (72, 0)],
        neck=[(0, 12), (20, 12), (23, 15), (28, 12), (56, 12), (59, 15), (64, 12), (72, 12)],
        head=[(0, 16), (36, 20), (72, 16)],
        head_yaw=[(0, -6), (36, 6), (72, -6)],
        tail=[(0, -3), (36, -1), (72, -3)],
        tail_yaw=[(0, 4), (36, -4), (72, 4)])),
    15: dict(n=72, keys=dict(
        up=[(0, -18), (36, -24), (72, -18)],
        pitch=[(0, 6), (72, 6)],
        neck=[(0, 16), (36, 20), (72, 16)],
        head=[(0, 20), (72, 20)],
        neck_yaw=[(0, -12), (36, 12), (72, -12)],
        head_yaw=[(0, -14), (36, 14), (72, -14)],
        jaw=[(0, 0), (44, 0), (47, 10), (50, 0), (53, 10), (56, 0), (72, 0)],
        tail=[(0, -2), (72, -2)])),
    16: dict(n=72, keys=dict(
        up=[(0, -12), (72, -12)],
        side=[(0, 0), (18, 22), (36, 0), (54, -22), (72, 0)],
        roll=[(0, 0), (18, -3), (36, 0), (54, 3), (72, 0)],
        yaw=[(0, 0), (18, 5), (36, 0), (54, -5), (72, 0)],
        pitch=[(0, -4), (72, -4)],
        neck_yaw=[(0, 0), (18, -12), (36, 0), (54, 12), (72, 0)],
        head_yaw=[(0, 0), (18, -10), (36, 0), (54, 10), (72, 0)],
        tail=[(0, 22), (36, 28), (72, 22)],
        tail_yaw=[(0, 0), (18, -10), (36, 0), (54, 10), (72, 0)]),
        steps=[('RR', 22, 31, 40, 0, 8), ('LR', 58, 67, 40, 0, 8)]),
    17: dict(n=72, keys=dict(
        up=[(0, -14), (24, -30), (29, -10), (36, -14), (60, -30), (65, -10), (72, -14)],
        pitch=[(0, 2), (24, 6), (29, 0), (36, 2), (60, 6), (65, 0), (72, 2)],
        neck=[(0, 6), (24, 18), (28, 2), (36, 6), (60, 18), (64, 2), (72, 6)],
        head=[(0, 8), (25, 22), (29, 0), (36, 8), (61, 22), (65, 0), (72, 8)],
        jaw=[(0, 0), (8, 0), (13, 22), (19, 0), (72, 0)],
        tail=[(0, -2), (24, -4), (30, 0), (36, -2), (60, -4), (66, 0), (72, -2)])),
    19: dict(n=72, keys=dict(
        up=[(0, -28), (36, -34), (72, -28)],
        back=[(0, 12), (72, 12)],
        pitch=[(0, 3), (72, 3)],
        roll=[(0, -4), (36, 4), (72, -4)],
        neck=[(0, 12), (72, 12)],
        head=[(0, 16), (72, 16)],
        neck_yaw=[(0, 8), (36, -8), (72, 8)],
        head_yaw=[(0, 10), (36, -10), (72, 10)],
        tail=[(0, -3), (72, -3)],
        tail_yaw=[(0, -6), (36, 6), (72, -6)]),
        steps=[('LF', 40, 50, 30, -20, 6)]),
}
# HP training (0x1B, a 24-tick loop with two footfall cues; it shared the battle walk 0x23): it walks in place, two legs
# at a time (front right with rear left, front left with rear right, then the middle pair), the body dipping as each
# pair comes down. Its steps wrap over the loop's seam; the base pose is the idle's first, so the loop closes.
LOOPS[0x1B] = dict(n=24, base=0, keys=dict(
    up=[(0, 2), (3, -10), (7, 4), (11, -10), (15, 4), (19, -10), (22, 2), (24, 2)],
    pitch=[(0, 3), (24, 3)],
    roll=[(0, 0), (3, 3), (11, -3), (19, 0), (24, 0)],
    neck=[(0, 4), (4, 8), (8, 2), (12, 8), (16, 2), (20, 8), (24, 4)],
    head=[(0, 2), (5, 6), (9, 0), (13, 6), (17, 0), (21, 6), (24, 2)],
    jaw=[(0, 0), (3, 6), (6, 0), (15, 6), (18, 0), (24, 0)],
    tail=[(0, 2), (12, 6), (24, 2)],
    tail_yaw=[(0, 6), (12, -6), (24, 6)]),
    steps=[('RF', -5, 3, 55, 0, 4), ('LR', -5, 3, 55, 0, 4), ('LF', 3, 11, 55, 0, 4), ('RR', 3, 11, 55, 0, 4),
           ('RM', 11, 19, 55, 0, 4), ('LM', 11, 19, 55, 0, 4)])
CLIPS.update({s: dict(c, loop=True) for s, c in LOOPS.items()})
SLOTS = tuple(CLIPS)


def ease(u):
    u = min(1., max(0., u))
    return u * u * (3 - 2 * u)


def curve(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    for (a, va), (b, vb) in zip(keys, keys[1:]):
        if t <= b:
            return va + (vb - va) * ease((t - a) / (b - a))
    return keys[-1][1]


def arc(t, a, b):
    """0 outside [a, b]; up and down within, quick to leave, a soft landing."""
    if not a < t < b:
        return 0.
    u = (t - a) / (b - a)
    return ease(min(1., u / .4)) * (1 - ease((u - .55) / .45))


class Care:
    def __init__(self, spider, idle_clip, slot):
        self.o, self.idle, self.c = spider, idle_clip, CLIPS[slot]
        self.n = self.c['n']
        self.offset = {}            # per body/neck/tail bone: the idle's encoded first pose less the solved one

    def settle(self, first, rig):
        """Make tick 0 of the authored motion the idle's first pose as the game plays it (its encoding rounds the
        upper body by a few degrees), so the clip leaves and returns to the idle without a pop."""
        start = self.idle.body_pose(0, rig)
        self.offset = {b: [a - s for a, s in zip(first[b], start[b])] for b in (BODY, NECK, HEAD, JAW) + TAIL}

    def k(self, name, t):
        keys = self.c['keys'].get(name)
        if self.c.get('loop'):
            t %= self.n
        return curve(keys, t) if keys else 0.

    def body(self, t, rig):
        breathing = self.c.get('loop') and self.c.get('base') is None
        pose = self.idle.body_pose(t % IDLE_N if breathing else 0, rig)
        for b, d in self.offset.items():
            pose[b] = [v + e for v, e in zip(pose[b], d)]
        rig.angles = {}
        k = lambda name: self.k(name, t)   # noqa: E731
        pose[BODY][6] += round(k('side'))
        pose[BODY][7] -= round(k('up'))
        pose[BODY][8] += round(k('back'))
        rig.turn(pose, BODY, x=k('pitch'), y=k('yaw'), z=k('roll'))
        # the neck leads, the head follows a tick later; the tail bones each a beat after the one before
        rig.turn(pose, NECK, x=k('neck'), y=k('neck_yaw'))
        rig.turn(pose, HEAD, x=self.k('head', t - 1), y=self.k('head_yaw', t - 1))
        rig.turn(pose, JAW, x=k('jaw'))
        for i, bone in enumerate(TAIL):
            lt = t - TAIL_LAG * i
            rig.turn(pose, bone, x=self.k('tail', lt) * (1. if i == 0 else .45), y=self.k('tail_yaw', lt) * (.5 + .25 * i))
        return pose

    def foot(self, leg, t):
        x0, z0 = self.o.foot[leg]
        y0 = self.idle.contact[leg]
        side = g.LEGS[leg][1]
        for name, a, b, rise, reach, out in self.c.get('steps', ()):
            tt = next((u for u in (t, t - self.n, t + self.n) if a < u < b), None) if self.c.get('loop') else t
            if name == leg and tt is not None and a < tt < b:
                s = arc(tt, a, b)
                return (x0 + side * out * s, y0 - rise * s, z0 - reach * s), False
        return (x0, y0, z0), True

    def pose(self, t, rig):
        o = self.o
        pose = self.body(t, rig)
        miss, air = 0., []
        for leg in g.LEGS:
            (x, y, z), stands = self.foot(leg, t)
            lift = 0.
            for _ in range(5):
                trial = copy.deepcopy(pose)
                o.solve(trial, leg, (x, y - lift, z))
                low = o.lowest(trial, leg)
                if (stands and abs(low) < .25) or (not stands and low < .5):
                    break
                lift += low
            miss = max(miss, o.solve(pose, leg, (x, y - lift, z)))
            if not stands:
                air.append(leg)
        return pose, miss, air


def measure(model, skeleton, slot, idle_low=None):
    """Lowest vertex (y down, the floor at the idle's lowest) and the most soles off the floor at once, over the clip."""
    o = g.Spider(model, skeleton, animsheet.slot_frames(model, NB, 0)[0][0])
    frames = animsheet.slot_frames(model, NB, slot)[0]
    if idle_low is None:
        idle_low = max(lowest_all(o, f) for f in animsheet.slot_frames(model, NB, 0)[0])
    sink, most = -1e9, 0
    for f in frames:
        sink = max(sink, lowest_all(o, f) - idle_low)
        most = max(most, sum(1 for leg in g.LEGS if o.lowest(f, leg) < -LIFTED))
    return sink, most


def lowest_all(o, pose):
    p = copy.deepcopy(pose)
    p[0] = [4096] * 3 + [0] * 6
    w = o.body.world(p)[1]
    return float(o.body.points(w, [b for b, (obj, _) in enumerate(o.skeleton) if obj >= 0])[:, 1].max())


def author(data, skeleton):
    if SOURCE and hashlib.sha256(data).hexdigest() != SOURCE:
        raise ValueError("Armageddemon's care clips are written over the reviewed model")
    mmd.exe().add_type(SPECIES, skeleton)
    old = mmd.MMD.parse(data, NB)
    old.type = SPECIES
    idle_frames = animsheet.slot_frames(old, NB, 0)[0]
    first = [[round(x) for x in v] for v in idle_frames[0]]
    base = [[round(x) for x in v] for v in idle_frames[0]]
    o = g.Spider(old, skeleton, base)
    neutral, contact = g.neutral_pose(o, base)
    idle = g.Clip(o, 'idle', neutral, contact)
    idle_low = max(lowest_all(o, f) for f in idle_frames)
    result = copy.deepcopy(old)
    checks = []
    for slot in SLOTS:
        care = Care(o, idle, slot)
        _, loop, events = animsheet.slot_frames(old, NB, slot)
        looping = care.c.get('loop', False)
        assert looping or loop is None, (slot, loop)
        rig = Rig(old, skeleton)
        care.settle(first, rig)
        out, worst, sink, most = [], 0., -1e9, 0
        for t in range(care.n + 1):
            if (t == 0 or (t == care.n and not care.c.get('hold'))) and not looping:
                pose = copy.deepcopy(first)
            elif t == care.n and looping:
                pose = copy.deepcopy(out[0])        # a loop closes on its own first pose
            else:
                pose, miss, air = care.pose(t, rig)
                worst = max(worst, miss)
                if worst > MAX_ERROR:
                    raise ValueError(f'slot {slot}: a leg misses its target by {worst:.1f} units at tick {t}')
            pose[0] = [4096] * 3 + [0] * 6
            pose = [[round(x) for x in v] for v in pose]
            sink = max(sink, lowest_all(o, pose) - idle_low)
            n_air = sum(1 for leg in g.LEGS if o.lowest(pose, leg) < -LIFTED)
            most = max(most, n_air)
            if lowest_all(o, pose) - idle_low > FLOOR:
                raise ValueError(f'slot {slot}: {lowest_all(o, pose) - idle_low:.1f} units under the floor at tick {t}')
            elif n_air > MAX_LIFTED:
                raise ValueError(f'slot {slot}: {n_air} legs in the air at tick {t}')
            out.append(pose)
        result.anims.table[slot] = len(result.anims.anims)
        result.anims.anims.append(mmd.encode_anim(out, NB, 0 if looping else None, list(events), tol=1))
        checks.append(dict(slot=slot, ticks=care.n, miss=round(worst, 2), under_floor=round(max(sink, 0.), 1), most_lifted=most))
    for anim in result.anims.anims:
        anim.tail = b''
    used = sorted({i for i in result.anims.table if i is not None})
    renumber = {i: k for k, i in enumerate(used)}
    result.anims.anims = [result.anims.anims[i] for i in used]
    result.anims.table = [None if i is None else renumber[i] for i in result.anims.table]
    result.anims.anims, result.anims.table = motioncyclelayer.share_identical_streams(result.anims.anims, result.anims.table)
    output = result.build()
    effective = mmd.MMD.parse(output, NB)
    effective.type = SPECIES
    assert effective.tmd.build() == old.tmd.build()
    changed = changed_programs(old, effective)
    assert set(changed) == set(SLOTS), changed
    for slot in SLOTS:
        sink, most = measure(effective, skeleton, slot, idle_low)
        if (sink > FLOOR + 1 or most > MAX_LIFTED):
            raise ValueError(f'slot {slot} after encoding: {sink:.1f} under the floor, {most} legs in the air')
    return output, dict(checks=checks, storage=motionstorage.require(output, NB), species=SPECIES, changed_slots=changed)


def build(data, skeleton):
    output, report = author(data, skeleton)
    return output, dict(report, output_sha256=hashlib.sha256(output).hexdigest())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    skeleton = json.loads((ROOT / 'content/species/407-armageddemon.json').read_text())['model']['skeleton']
    data, report = build(args.source.read_bytes(), skeleton)
    args.out.write_bytes(data)
    print(args.out, len(data), 'B', report['storage'], report['checks'])


if __name__ == '__main__':
    main()
