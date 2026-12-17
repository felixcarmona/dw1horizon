"""WarGreymon's field gaits (species 373): idle, walk, tired walk and run driven by one gait phase on its own two legs.

WarGreymon is a heavy armoured dinosaur warrior. Bone 1 is the pelvis with the two legs (10-12 left, 13-15 right: thigh,
shin, foot; the foot has no toe bone), the loincloth 16 and the two side plates 17 (left) and 18 (right); the chest 2
carries the neck 3, the head 4 with its helmet 5, the shoulders 6 (left) and 8 (right) with the huge clawed forearms 7 and 9
under them, and the two back plates 19 and 20. There is no tail bone. Forward is -z.

The clips this module replaces (`war_greymon.py`, then the chibi proportions) were a single 22-tick cycle of plain sines:
both arms a mirrored 34 degree pendulum locked to the legs, a bob with a quick fourth harmonic that made the body spring,
an upper body that hardly turned, a head that only counter-pitched and back plates that moved 0.6 degrees. Everything
repeated exactly every step, and the 73-tick idle was a few tenths of a degree: a wind-up toy.

Here `quadruped.py` plants each foot (two-bone IK, the sole flat on the floor, the foot rolling over its ball) and the
legs step in turn half a cycle apart; one phase then drives everything above them (`body`): the pelvis shifts over the
loaded foot, turns its hips against the chest (which counter-rotates a little later) and rolls, the body sinks onto
each landing, each arm swings against the leg of its side with the heavy claw late, the head follows the chest late and
stays level, and the back plates, the loincloth and the side plates trail. Each walking clip is two cycles that differ (one
leg lifts higher or lands earlier, the weight sinks deeper, the arm swings looser) and are eased into one another; arms,
claws, head, plates and loincloth are then run through loose springs (a lag and a small overshoot each) and the chest
rides on a spring of the pelvis' height, so it sinks a moment after every landing. The battle idle (slot 33) plays the
source game's own clip, fitted to this rig (battle_idle).

The walk is a long, weighted stride of a warrior in no hurry, the tired walk a slumped, dragging step with the claws
hanging and the head down, the run a leaning charge with both feet off the floor between strides and the claws trailing.

`build` runs the chibi reshaping first and writes the clips on its result; nothing is stored but the overlay's recipe
name in content/models/imports/species.py. Offline: `python3 -m tools.models.field_animations.wargreymon_gait --source
EDIT.MMD --out AFTER.MMD` with EDIT.MMD the model `tools/models/edit.py get 373` makes.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import mmd  # noqa: E402
import motionstorage  # noqa: E402
from tools.models.field_animations import quadruped  # noqa: E402
from tools.models.field_animations.quadruped import mul, tr, rot, set_rot  # noqa: E402

SPECIES = 373
BATTLE_LEAN = 5                     # degrees the battle idle's chest leans back (battle_idle)
EXACT_SLOTS = {0, 1, 2, 3, 4, 0x21, 0x22, 0x23, 0x24, 0x35}   # field, battle and Buster Dive: never re-encoded
TAU = 2 * math.pi
DEG = 4096 / 360
PELVIS, CHEST, NECK, HEAD, HELMET = 1, 2, 3, 4, 5
CLOTH, TASSET_L, TASSET_R, PLATE_L, PLATE_R = 16, 17, 18, 19, 20
LEGS = {'LH': (10, 11, 12, -1, False), 'RH': (13, 14, 15, 1, False)}
THIGH = {'LH': 10, 'RH': 13}
ARMS = {'L': (6, 7, -1), 'R': (8, 9, 1)}        # shoulder, claw, side (+1 = x > 0)
# Conventions of the rotation matrices: a positive pitch leans forward and swings a hanging arm back; a positive yaw
# turns the left side back; a positive roll lifts the left side.

# The field idle (slot 0) is Meramon's own idle (species 9, 16 ticks) retargeted onto this rig, unchanged as the council
# decided (the head shake stays as Meramon's): each mapped bone turns in the world as Meramon's homologous bone does from
# his rest (spine and chest as his, the head half then fully, the shoulders and claws as his arms), the legs are solved by
# two-bone IK so both feet stay planted, the loincloth and the side plates follow through a damped spring. Stored as the
# resulting rotations of bones 1-20 per tick (16 ticks, closed loop), the pelvis position as its height over the loop.
IDLE_MERAMON = {
    1: [[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14]],
    2: [[56,32,33],[64,32,33],[71,32,33],[79,32,33],[86,33,33],[93,33,33],[101,33,32],[108,33,32],[116,33,32],[109,33,32],[101,33,32],[94,33,33],[86,33,33],[79,32,33],[71,32,33],[64,32,33]],
    3: [[-5,0,0],[2,0,0],[10,0,1],[17,-1,1],[25,-1,1],[32,-1,1],[39,-1,2],[47,-2,2],[54,-2,2],[47,-2,2],[40,-1,2],[32,-1,1],[25,-1,1],[17,-1,1],[10,0,1],[2,0,0]],
    4: [[-30,-9,-17],[-44,-9,-18],[-59,-8,-18],[-73,-8,-18],[-88,-7,-19],[-102,-7,-19],[-116,-6,-20],[-131,-6,-20],[-145,-5,-21],[-146,-5,-21],[-130,-6,-20],[-113,-6,-20],[-97,-7,-19],[-80,-7,-19],[-64,-8,-18],[-47,-8,-18]],
    5: [[0,0,0],[0,0,0],[1,0,0],[1,0,0],[2,0,0],[2,0,0],[2,0,0],[3,0,0],[3,0,0],[-11,0,0],[-10,0,0],[-8,0,0],[-7,0,0],[-5,0,0],[-4,0,0],[-2,0,0]],
    6: [[-23,7,67],[-33,-9,68],[-44,-25,68],[-54,-41,67],[-65,-57,64],[-82,-75,63],[-97,-93,61],[-113,-110,56],[-129,-126,52],[-161,-142,44],[-139,-123,52],[-116,-102,59],[-97,-81,62],[-75,-58,65],[-56,-34,65],[-39,-14,67]],
    7: [[-328,0,132],[-314,2,133],[-299,4,135],[-284,5,136],[-270,7,138],[-242,11,140],[-214,14,143],[-185,19,145],[-157,23,147],[-128,28,149],[-161,23,148],[-194,17,145],[-227,12,142],[-259,7,140],[-292,4,136],[-310,2,134]],
    8: [[-148,-13,-68],[-157,4,-66],[-167,20,-64],[-176,36,-60],[-186,52,-55],[-202,71,-52],[-216,89,-47],[-232,107,-40],[-247,123,-33],[-279,140,-24],[-257,121,-35],[-235,100,-44],[-216,78,-51],[-196,54,-57],[-178,29,-60],[-163,9,-65]],
    9: [[-424,0,-96],[-410,-2,-98],[-396,-5,-101],[-381,-7,-103],[-366,-9,-105],[-339,-14,-109],[-311,-19,-113],[-283,-25,-116],[-256,-30,-120],[-227,-36,-123],[-260,-29,-120],[-292,-22,-116],[-324,-16,-111],[-356,-10,-107],[-389,-5,-102],[-406,-2,-99]],
    10: [[-189,-63,200],[-189,-63,200],[-189,-63,200],[-189,-64,201],[-191,-64,201],[-191,-65,201],[-191,-64,201],[-192,-64,200],[-192,-64,201],[-191,-63,200],[-191,-63,199],[-191,-63,199],[-190,-62,199],[-189,-62,198],[-188,-61,198],[-188,-61,199],[-187,-62,199],[-188,-62,199],[-188,-62,199],[-189,-62,200]],
    11: [[702,-48,-124],[702,-48,-124],[705,-48,-124],[709,-48,-124],[714,-48,-124],[717,-48,-124],[714,-48,-124],[710,-48,-124],[706,-48,-124],[703,-48,-124],[699,-48,-124],[696,-48,-124],[692,-48,-124],[685,-48,-124],[679,-48,-124],[683,-48,-124],[687,-48,-124],[691,-48,-124],[694,-48,-124],[698,-48,-124]],
    12: [[-499,1,-74],[-499,1,-74],[-502,1,-74],[-504,0,-75],[-507,0,-76],[-510,-1,-75],[-507,0,-76],[-503,1,-74],[-501,1,-74],[-497,2,-73],[-494,2,-73],[-490,3,-72],[-487,3,-70],[-482,4,-71],[-478,4,-69],[-482,4,-70],[-485,3,-71],[-489,3,-71],[-492,2,-72],[-496,2,-73]],
    13: [[-214,31,-123],[-214,31,-123],[-214,31,-123],[-216,32,-124],[-218,32,-124],[-217,33,-124],[-218,32,-124],[-217,32,-123],[-217,32,-123],[-217,32,-123],[-216,32,-123],[-216,32,-122],[-215,31,-122],[-214,30,-122],[-213,29,-121],[-212,30,-122],[-213,31,-122],[-213,31,-123],[-213,31,-122],[-214,31,-123]],
    14: [[720,38,107],[720,38,107],[723,38,107],[727,38,107],[732,38,107],[735,38,107],[732,38,107],[728,38,107],[724,38,107],[720,38,107],[716,38,107],[714,38,107],[710,38,107],[703,38,107],[697,38,107],[701,38,107],[705,38,107],[708,38,107],[712,38,107],[716,38,107]],
    15: [[-502,19,38],[-502,19,38],[-505,20,38],[-507,21,38],[-509,20,39],[-513,21,39],[-509,20,39],[-507,20,38],[-503,19,38],[-500,19,37],[-496,19,37],[-493,19,36],[-489,18,36],[-485,18,35],[-481,17,33],[-484,18,35],[-488,18,35],[-492,18,35],[-495,19,37],[-499,19,37]],
    16: [[-317,0,0],[-320,0,0],[-321,0,0],[-316,0,0],[-319,0,0],[-328,0,0],[-335,0,0],[-337,0,0],[-335,0,0],[-338,0,0],[-338,0,0],[-337,0,0],[-332,0,0],[-327,0,0],[-321,0,0],[-317,0,0]],
    17: [[-77,0,34],[-82,0,34],[-83,0,34],[-78,0,34],[-78,0,34],[-85,0,34],[-91,0,34],[-92,0,34],[-89,0,34],[-91,0,34],[-92,0,34],[-93,0,34],[-89,0,34],[-85,0,34],[-81,0,34],[-76,0,34]],
    18: [[-101,0,-34],[-106,0,-34],[-107,0,-34],[-102,0,-34],[-102,0,-34],[-109,0,-34],[-114,0,-34],[-115,0,-34],[-112,0,-34],[-114,0,-34],[-115,0,-34],[-116,0,-34],[-113,0,-34],[-109,0,-34],[-104,0,-34],[-100,0,-34]],
    19: [[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237],[278,250,237]],
    20: [[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231],[286,-250,-231]],
}
IDLE_MERAMON_PELVIS = [[5,-178,15],[5,-178,15],[5,-178,16],[5,-178,17],[5,-177,17],[5,-177,18],[5,-177,19],[5,-176,20],[5,-176,20],[5,-176,19],[5,-176,19],[5,-176,18],[5,-177,18],[5,-177,17],[5,-177,17],[5,-177,16]]


# The poor-condition idle (slots 1, 14 and 18, one shared 20-tick clip: poor condition, sick or injured, tired) is Leomon's
# own poor-condition idle (species 48, slots 1/14/18, 16 ticks, resampled to 20) retargeted onto this rig: the spine,
# chest and head turn in the world as Leomon's do from his standing idle (the head half then fully), the pelvis moves as his
# (scaled to this rig's height), the arms hang where his arms hang (his arm directions' front/back swing on this rig's own
# side splay, no twist), the legs are solved by two-bone IK so both feet stay planted, the loincloth and side plates follow
# through a damped spring (the loincloth then sways a little against the chest's breathing, and nothing of the armour enters the legs or
# the hips) and the back plates keep a fifth of the chest's bend. Stored like IDLE_MERAMON: the rotations of
# bones 1-20 per tick (closed loop) and the pelvis position.
POOR_LEOMON = {
    1: [[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14],[2,-7,-14]],
    2: [[294,36,29],[309,36,29],[325,37,29],[341,37,28],[356,37,28],[372,37,28],[387,37,27],[403,38,27],[407,38,27],[398,38,27],[388,37,27],[379,37,28],[370,37,28],[360,37,28],[351,37,28],[341,37,28],[332,37,28],[323,37,29],[313,37,29],[304,36,29]],
    3: [[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3],[-82,2,-3]],
    4: [[-58,-8,-18],[-58,-8,-18],[-58,-8,-18],[-58,-8,-18],[-57,-8,-18],[-57,-8,-18],[-57,-8,-18],[-57,-8,-18],[-51,-8,-18],[-38,-9,-17],[-26,-9,-17],[-29,-9,-17],[-32,-9,-17],[-36,-9,-17],[-39,-9,-17],[-42,-9,-17],[-46,-8,-18],[-49,-8,-18],[-52,-8,-18],[-55,-8,-18]],
    5: [[132,-1,3],[148,-1,3],[164,-1,4],[180,-1,4],[195,-1,4],[211,-1,5],[227,-1,5],[243,0,5],[253,0,5],[256,0,6],[259,0,6],[247,0,5],[234,0,5],[222,-1,5],[209,-1,5],[196,-1,4],[184,-1,4],[171,-1,4],[158,-1,3],[145,-1,3]],
    6: [[-552,-204,131],[-554,-192,128],[-557,-181,126],[-561,-170,123],[-564,-160,121],[-569,-150,119],[-573,-141,117],[-579,-132,116],[-580,-130,115],[-577,-135,116],[-574,-141,117],[-571,-147,118],[-569,-152,119],[-566,-158,120],[-564,-164,122],[-562,-171,123],[-560,-177,125],[-558,-183,126],[-556,-190,128],[-554,-197,130]],
    7: [[155,181,35],[136,175,44],[117,168,53],[99,162,61],[81,156,68],[65,149,74],[50,144,79],[34,138,84],[31,137,85],[39,140,82],[48,144,80],[58,148,76],[68,151,73],[78,155,69],[88,159,65],[98,162,61],[109,166,57],[120,170,52],[131,174,46],[143,177,41]],
    8: [[-706,252,-154],[-706,238,-150],[-705,224,-145],[-705,212,-142],[-706,200,-139],[-707,189,-136],[-710,178,-134],[-712,169,-131],[-713,166,-131],[-711,172,-132],[-709,178,-133],[-708,184,-135],[-707,190,-136],[-706,196,-138],[-705,203,-140],[-705,211,-142],[-704,218,-143],[-704,225,-146],[-704,234,-148],[-705,242,-151]],
    9: [[131,-199,30],[106,-191,16],[82,-183,4],[59,-174,-7],[38,-166,-16],[18,-157,-24],[-1,-150,-31],[-18,-142,-37],[-21,-140,-38],[-11,-144,-35],[-1,-149,-31],[10,-154,-27],[22,-158,-23],[33,-163,-18],[46,-168,-13],[59,-173,-7],[72,-178,-1],[86,-183,5],[100,-188,13],[115,-194,21]],
    10: [[-185,-67,213],[-185,-67,213],[-185,-67,213],[-186,-67,213],[-188,-68,213],[-188,-68,213],[-188,-68,213],[-188,-68,213],[-188,-68,214],[-187,-67,214],[-187,-67,214],[-187,-67,214],[-186,-67,214],[-185,-66,214],[-183,-66,214],[-183,-66,214],[-183,-66,214],[-184,-66,214],[-184,-66,213],[-185,-66,213]],
    11: [[697,-59,-143],[697,-59,-143],[700,-60,-142],[704,-60,-141],[709,-61,-141],[712,-61,-140],[709,-61,-141],[705,-60,-142],[701,-60,-143],[697,-60,-144],[693,-59,-145],[690,-59,-146],[686,-58,-146],[679,-58,-147],[673,-57,-148],[677,-57,-147],[681,-58,-146],[685,-58,-145],[689,-58,-144],[693,-59,-143]],
    12: [[-497,-2,-66],[-497,-2,-66],[-500,-2,-66],[-503,-2,-67],[-506,-2,-67],[-509,-2,-67],[-506,-2,-67],[-502,-2,-66],[-499,-2,-66],[-495,-2,-65],[-492,-3,-65],[-488,-3,-64],[-485,-3,-63],[-480,-3,-63],[-476,-3,-62],[-480,-3,-63],[-483,-3,-63],[-487,-3,-64],[-490,-3,-65],[-494,-2,-65]],
    13: [[-211,36,-135],[-211,36,-135],[-211,36,-135],[-213,37,-135],[-215,37,-135],[-215,37,-135],[-215,37,-135],[-214,37,-135],[-214,37,-136],[-214,37,-136],[-213,37,-136],[-213,37,-136],[-212,36,-136],[-211,36,-136],[-209,35,-136],[-209,36,-136],[-210,36,-136],[-210,36,-136],[-210,36,-135],[-211,36,-135]],
    14: [[716,47,125],[716,47,125],[719,48,125],[723,48,124],[728,48,124],[731,49,123],[728,48,124],[724,48,125],[720,48,126],[716,48,126],[712,47,127],[709,47,128],[705,47,129],[698,46,129],[692,45,130],[696,46,129],[700,46,128],[704,46,127],[708,47,127],[712,47,126]],
    15: [[-500,24,31],[-500,24,31],[-503,24,31],[-506,24,31],[-508,24,32],[-512,24,32],[-508,24,32],[-505,24,31],[-501,24,31],[-498,24,30],[-494,24,30],[-491,25,29],[-487,25,29],[-483,25,28],[-479,25,27],[-482,25,28],[-486,25,29],[-490,24,29],[-493,24,30],[-497,24,30]],
    16: [[-366,0,0],[-367,0,0],[-368,0,0],[-365,0,0],[-362,0,0],[-362,0,0],[-360,0,0],[-356,0,0],[-350,0,0],[-345,0,0],[-343,0,0],[-346,0,0],[-348,0,0],[-350,0,0],[-348,0,0],[-348,0,0],[-351,0,0],[-357,0,0],[-361,0,0],[-363,0,0]],
    17: [[-111,0,34],[-111,0,34],[-111,0,34],[-109,0,34],[-108,0,34],[-109,0,34],[-111,0,34],[-108,0,34],[-104,0,34],[-101,0,34],[-100,0,34],[-101,0,34],[-102,0,34],[-103,0,34],[-101,0,34],[-100,0,34],[-102,0,34],[-106,0,34],[-108,0,34],[-110,0,34]],
    18: [[-134,0,-34],[-134,0,-34],[-134,0,-34],[-132,0,-34],[-131,0,-34],[-132,0,-34],[-133,0,-34],[-130,0,-34],[-127,0,-34],[-123,0,-34],[-123,0,-34],[-123,0,-34],[-125,0,-34],[-125,0,-34],[-123,0,-34],[-123,0,-34],[-125,0,-34],[-128,0,-34],[-131,0,-34],[-132,0,-34]],
    19: [[91,254,228],[79,254,228],[67,254,227],[55,255,226],[42,255,226],[30,255,225],[18,256,225],[5,256,224],[3,256,224],[10,256,225],[17,256,225],[25,255,225],[32,255,226],[39,255,226],[47,255,226],[54,255,226],[61,254,227],[69,254,227],[76,254,227],[84,254,228]],
    20: [[92,-247,-240],[80,-246,-240],[67,-246,-241],[55,-246,-242],[42,-245,-242],[29,-245,-243],[17,-245,-243],[4,-244,-244],[1,-244,-244],[8,-244,-243],[16,-244,-243],[24,-245,-243],[31,-245,-242],[39,-245,-242],[47,-245,-242],[54,-246,-242],[61,-246,-241],[69,-246,-241],[77,-246,-241],[85,-246,-240]],
}
POOR_LEOMON_PELVIS = [[5,-176,23],[5,-176,23],[5,-176,23],[5,-175,23],[5,-175,23],[5,-175,23],[5,-175,23],[5,-175,23],[5,-176,24],[5,-176,24],[5,-176,24],[5,-177,25],[5,-177,25],[5,-177,25],[5,-178,26],[5,-178,25],[5,-177,25],[5,-177,24],[5,-177,24],[5,-176,24]]
POOR_SLOTS = (1, 14, 18)


def harm(phase, *terms):
    """A sum of cosines: terms are (amplitude, rate, delay in cycles)."""
    return sum(a * math.cos(TAU * rate * (phase - delay)) for a, rate, delay in terms)


def bump(phase, centre, width):
    """A smooth hump of 1 at `centre` falling to 0 `width` cycles away (cosine-squared, wrapping round the loop)."""
    d = (phase - centre + 0.5) % 1.0 - 0.5
    return math.cos(math.pi * d / width / 2) ** 2 if abs(d) < width else 0.0


def body(rig, cfg, phase, pose, hist):
    """Pelvis height, sway and turns, the chest, neck and head, arms, back plates, all as closed loops of `phase`."""
    c, W0, rest = cfg, rig.still, rig.rest
    R0 = lambda b: rig.R(W0, b)  # noqa: E731
    td = c['touchdown']
    left_at, right_at = td['LH'], td['RH']                   # touchdown phases (the weight lands on that side)
    mid_l = left_at + c['duty']['LH'] / 2                    # middle of the left stance
    mid_r = right_at + c['duty']['RH'] / 2
    bob = harm(phase, (c['bob'], 2, c['high']), (c['bob2'], 4, c['high'] + 0.02), (c['bob1'], 1, c['high'] + 0.18))
    pose[PELVIS][7] = rest[PELVIS][7] - c['height'] - bob
    # the pelvis slides over the loaded foot (left stance: x < 0), each side a little differently
    over = (-c['shift'] * math.cos(TAU * (phase - mid_l)) * (1 if math.cos(TAU * (phase - mid_l)) > 0 else c['shift_r'])
            + c['shift3'] * math.cos(3 * TAU * (phase - mid_l - 0.04)))
    pose[PELVIS][6] = rest[PELVIS][6] + over
    # hips: pitch twice a cycle, yaw (the leg that lands is the hip that leads) and roll once
    hp = c['tilt'] + harm(phase, (c['hip_pitch'], 2, c['pitch_at']), (c['hip_pitch1'], 1, c['pitch_at'] + 0.1))
    hy = -harm(phase, (c['hip_yaw'], 1, left_at + c['yaw_at']), (c['hip_yaw3'], 3, left_at + c['yaw_at'] + 0.03))
    hr = harm(phase, (c['hip_roll'], 1, mid_l), (c['hip_roll3'], 3, mid_l + 0.05))
    lag = c['lag']
    # chest: counter-turns against the hips and a little later; leans; rolls the other way; breathes
    cp = (c['lean'] + harm(phase - lag, (c['pitch'], 2, c['pitch_at'] + 0.03), (c['pitch1'], 1, c['pitch_at'] + 0.14))
          + c['breath'] * math.sin(TAU * (phase - 0.1)))
    cy = -c['counter'] * hy + harm(phase - lag, (c['yaw'], 1, left_at + c['yaw_at'] + 0.55))
    cr = -c['counter_roll'] * hr + harm(phase - lag, (c['roll'], 1, mid_l + 0.5), (c['roll3'], 3, mid_l + 0.55))
    Wt = {0: [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}
    Wt[PELVIS] = mul(rot([hp, hy, hr]), R0(PELVIS))
    set_rot(pose, PELVIS, Wt[PELVIS], hist)

    def put(bone, parent, delta):
        """Give `bone` a world rotation of `delta` on its rest one; its local rotation follows from the parent's."""
        Wt[bone] = mul(delta, R0(bone))
        set_rot(pose, bone, mul(tr(Wt[parent]), Wt[bone]), hist)

    def follow(bone, parent):
        """A bone that keeps its rest rotation under its parent."""
        Wt[bone] = mul(Wt[parent], mul(tr(R0(parent)), R0(bone)))

    put(CHEST, PELVIS, rot([cp, cy, cr]))
    follow(NECK, CHEST)
    # the head holds most of its gaze: it follows the chest by `steady`, nods late, looks about and tilts
    nod = harm(phase - c['nod_lag'], (c['nod'], 2, c['pitch_at'] + 0.1), (c['nod1'], 1, c['pitch_at'] + 0.3))
    look = c['look'] * harm(phase - c['nod_lag'], (1, 1, left_at + c['yaw_at'] + 0.5))
    gaze = sum(a * bump(phase, at, w) for at, w, a in c['gaze'])
    head_tilt = sum(a * bump(phase, at, w) for at, w, a in c['head_tilt'])
    put(HEAD, NECK, rot([cp - c['steady'] * (cp - c['lean']) - c['lean'] * c['head_lean'] + nod + c['head_up'],
                         cy * (1 - c['steady']) + look + gaze, cr * (1 - c['steady']) * 0.5 + head_tilt]))
    follow(HELMET, HEAD)
    # arms: each swings against the leg of its side from the shoulder; the claw lags and bends at the elbow
    for side, (sh, claw, sd) in ARMS.items():
        mine = left_at if side == 'L' else right_at            # this arm swings back as its own leg lands
        amp = c['arm'] * c['arm_side'][side]
        swing = -harm(phase, (amp, 1, mine + 0.5 + c['arm_at']), (c['arm2'], 2, mine + 0.5 + c['arm_at'] + 0.12))
        out = c['arm_out'] * sd + c['arm_roll'] * sd * harm(phase, (1, 2, mine + c['arm_at']))
        gest = sum(a * bump(phase, at, w) for at, w, a in c['gesture'].get(side, ()))
        put_arm = mul(Wt[CHEST], mul(rot([swing + c['arm_lift'] + gest, 0, out]), mul(tr(R0(CHEST)), R0(sh))))
        Wt[sh] = put_arm
        set_rot(pose, sh, mul(tr(Wt[CHEST]), Wt[sh]), hist)
        flex = c['elbow'] * c['arm_side'][side] * harm(phase, (1, 1, mine + 0.5 + c['arm_at'] + c['elbow_lag']))
        bend = sum(a * bump(phase, at, w) for at, w, a in c['bend'].get(side, ()))
        pose[claw][3] = rest[claw][3] + round((-flex + c['elbow_extra'] + bend) * DEG)
        pose[claw][5] = rest[claw][5] + round(sd * (c['claw_roll'] * harm(phase, (1, 1, mine + 0.6)) + 0.4 * bend) * DEG)
    # the back plates: hinged armour that lifts as the chest pitches, flares in the run and settles late
    for plate, sd in ((PLATE_L, -1), (PLATE_R, 1)):
        flap = harm(phase - c['plate_lag'], (c['plate'], 2, c['pitch_at']), (c['plate1'], 1, left_at + 0.2 + (0.0 if sd < 0 else 0.5)))
        pose[plate][3] = rest[plate][3] + round((c['plate_open'] + flap) * DEG)
        pose[plate][5] = rest[plate][5] + round(sd * 0.7 * (c['plate_open'] + flap) * DEG)


def extra(rig, cfg, phase, pose):
    """The loincloth and the side plates move out of the way of the thighs (after the legs are solved)."""
    rest = rig.rest
    d = {name: pose[b][3] - rest[b][3] for name, b in THIGH.items()}
    pose[CLOTH][3] = rest[CLOTH][3] + round(min(0, d['LH'], d['RH']) * 0.8 - cfg['cloth_out'] * DEG)
    pose[TASSET_L][3] = rest[TASSET_L][3] + round(d['LH'] * cfg['tass'])
    pose[TASSET_R][3] = rest[TASSET_R][3] + round(d['RH'] * cfg['tass'])


PROFILE = dict(
    species=SPECIES, name='WarGreymon', source=None,
    parents=[-1, 0, 1, 2, 3, 4, 2, 6, 2, 8, 1, 10, 11, 1, 13, 14, 1, 1, 1, 2, 2],
    pelvis=PELVIS, chest=CHEST, neck=NECK, head=HEAD, tail=(), loose=(),
    legs=LEGS, pole_world=True, rest_plane=True, pole={False: [0.2, 0.0, -1.0]},
    paw_rest={'LH': [0, 0, -1], 'RH': [0, 0, -1]},
    sole={False: [0, 29, -45]},                                    # the foot's ball: read off the mesh in `prepare`
    reach={'front': 0, 'hind': 0},
    fold={False: 85}, clear=2,
    speed_range={0: (0, 0), 2: (15, 31), 3: (10, 20), 4: (35, 52)},
    body=body, extra=extra, tol={None: 3, 16: 7, 17: 7, 18: 7, 19: 7, 20: 7, 3: 7, 5: 7, 7: 5, 9: 5, 6: 4, 8: 4}, stance_slip=0.25,
    gaits={},
)
COMMON = dict(
    kind='walk', snap=False, arc=1.0, plateau=0.7, clear_ease=0.1, world_ease=True, fold_soft=10, slip=0.0, steps=('LH', 'RH'),
    reach={'front': 0, 'hind': 0}, lift={'front': 0, 'hind': 30}, curl={'front': 0, 'hind': 0}, peel={'front': 0, 'hind': 10},
    out={'front': 0, 'hind': 0}, wide={'front': 0, 'hind': 5}, track={'front': 0, 'hind': 4}, heel=3, settle=0,
    leg_lift={'LH': 1.0, 'RH': 1.0},
    height=-10, high=0.3, bob=4, bob2=1, bob1=0.6, shift=6, shift_r=1.0, shift3=0.6,
    tilt=0, hip_pitch=1, hip_pitch1=0.4, hip_yaw=6, hip_yaw3=0.6, hip_roll=3, hip_roll3=0.5, pitch_at=0.1, yaw_at=0.05,
    lean=8, pitch=1.2, pitch1=0.6, yaw=1.5, counter=1.3, roll=1.2, roll3=0.4, counter_roll=0.8, lag=0.07, breath=0,
    steady=0.7, head_lean=0.3, head_up=0, nod=1.5, nod1=0.7, nod_lag=0.08, look=1.5, gaze=(), head_tilt=(),
    arm=14, arm2=3, arm_at=0.04, arm_side={'L': 1.0, 'R': 1.0}, arm_lift=0, arm_out=4, arm_roll=1.5,
    elbow=10, elbow_extra=0, elbow_lag=0.08, claw_roll=3, gesture={}, bend={},
    plate=3, plate1=1.5, plate_lag=0.1, plate_open=0, cloth_out=4, tass=0.5,
    follow=1.0, chest_spring=0.5,
)

# Hand-keyed feel. Each walking clip is two cycles: A is `PROFILE['gaits'][slot]`, B differs in `OTHER` (one leg lifts
# higher, a landing comes earlier, the weight sinks deeper, the swing is looser) and the clip eases from A to B and back,
# so no two steps are alike and the loop still closes.
SLOTS = {
    0: dict(name='idle', ticks=96, speed=0, steps=(), touchdown={'LH': 0.0, 'RH': 0.5}, duty={'LH': 1.0, 'RH': 1.0},
            peel={'front': 0, 'hind': 0}, curl={'front': 0, 'hind': 0}, heel=0, settle=0, lift={'front': 0, 'hind': 0}, height=-12, bob=0.8, bob2=0, bob1=0.9, shift=5, shift_r=1.0, shift3=0, hip_pitch=0.5, hip_pitch1=0, hip_yaw=1.2, hip_yaw3=0,
            hip_roll=1.2, hip_roll3=0, lean=5, pitch=0.5, pitch1=0, yaw=0.8, roll=0.8, roll3=0, counter=0.8, breath=1.4,
            nod=0.6, nod1=0.4, look=0, arm=3, arm2=0.8, arm_out=5, arm_roll=1.5, elbow=4, elbow_extra=5, claw_roll=2,
            plate=0.8, plate1=1.0, tass=1.0, track={'front': 0, 'hind': 14},
            gaze=((0.3, 0.16, 20), (0.78, 0.12, -14)), head_tilt=((0.3, 0.2, 6),),
            gesture={'R': ((0.55, 0.22, -10),)}, bend={'R': ((0.55, 0.22, 12),)}),
    2: dict(name='walk', ticks=22, speed=16, touchdown={'LH': 0.0, 'RH': 0.5}, duty={'LH': 0.6, 'RH': 0.6},
            lift={'front': 0, 'hind': 26}, peel={'front': 0, 'hind': 12}, curl={'front': 0, 'hind': 4}, settle=1.5, heel=4,
            leg_lift={'LH': 1.0, 'RH': 0.9}, height=-10, high=0.3, bob=5, bob2=1.8, bob1=1.0, shift=7, shift_r=0.8,
            hip_pitch=1.2, hip_yaw=9, hip_roll=4.5, lean=9, pitch=1.6, yaw=2, counter=1.5, roll=2.5, counter_roll=0.9, lag=0.08,
            nod=2, look=2, arm=22, arm2=4, arm_side={'L': 1.0, 'R': 0.85}, arm_at=0.06, arm_out=-2, elbow=16, elbow_extra=6,
            elbow_lag=0.1, claw_roll=4, plate=3.5, plate1=2, plate_lag=0.12, cloth_out=5),
    3: dict(name='tired walk', ticks=28, speed=10, touchdown={'LH': 0.0, 'RH': 0.515}, duty={'LH': 0.62, 'RH': 0.62},
            lift={'front': 0, 'hind': 21}, peel={'front': 0, 'hind': 6}, curl={'front': 0, 'hind': 3}, settle=1.5, heel=3,
            leg_lift={'LH': 1.0, 'RH': 0.78}, height=-26, high=0.33, bob=5.5, bob2=1.2, bob1=1.4, shift=9, shift_r=0.8,
            hip_pitch=1, hip_yaw=5, hip_roll=5, lean=21, pitch=1.2, yaw=1.2, counter=1.0, roll=3, counter_roll=0.7, lag=0.1,
            steady=0.3, head_lean=0.9, nod=2.5, nod1=1.2, nod_lag=0.12, look=2.5, arm=10, arm2=3, arm_side={'L': 1.0, 'R': 0.8},
            arm_at=0.1, arm_out=-2, elbow=6, elbow_extra=2, elbow_lag=0.14, claw_roll=3, plate=2, plate1=1.5, plate_lag=0.14,
            plate_open=-3, cloth_out=2),
    4: dict(name='run', kind='trot', ticks=12, speed=40, touchdown={'LH': 0.0, 'RH': 0.5}, duty={'LH': 0.36, 'RH': 0.36},
            lift={'front': 0, 'hind': 52}, peel={'front': 0, 'hind': 14}, curl={'front': 0, 'hind': 10}, arc=1.0, plateau=0.7, clear_ease=0.05,
            leg_lift={'LH': 1.0, 'RH': 0.93}, height=-10, high=0.42, bob=9, bob2=2.2, bob1=1.2, shift=5, shift_r=0.9,
            hip_pitch=2, hip_yaw=10, hip_roll=3, lean=17, pitch=2.2, yaw=2.5, counter=1.3, roll=1.5, counter_roll=0.7, lag=0.06,
            steady=0.6, head_lean=0.4, nod=2.5, look=1.5, arm=40, arm2=6, arm_side={'L': 1.0, 'R': 0.9}, arm_at=0.08,
            arm_out=8, elbow=24, elbow_extra=14, elbow_lag=0.1, claw_roll=5, plate=5, plate1=3, plate_lag=0.1, plate_open=10,
            cloth_out=8, reach={'front': 0, 'hind': 8}),
}
OTHER = {      # cycle B: what changes from cycle A; `scale` are factors on A's numbers
    2: dict(scale=dict(bob=1.2, lean=1.15, hip_yaw=1.12, roll=1.15, arm=0.85, nod=1.3, shift=1.1),
            leg_lift={'LH': 0.9, 'RH': 1.08}, touchdown={'LH': 0.0, 'RH': 0.53}, settle=2.5, heel=5),
    4: dict(scale=dict(lean=1.08, arm=0.88, hip_yaw=1.1, bob=1.1), leg_lift={'LH': 0.92, 'RH': 1.0}),
}
for slot, spec in SLOTS.items():
    PROFILE['gaits'][slot] = dict(COMMON, **spec)
for slot, spec in OTHER.items():
    cfg = PROFILE['gaits'][slot]
    other = {k: v for k, v in spec.items() if k != 'scale'}
    other.update({k: cfg[k] * f for k, f in spec['scale'].items()})
    cfg.update(cycles=2)
    cfg['other'] = other

# (rate in radians per tick, damping) of each loose follower; slower and less damped is heavier
FOLLOW = {6: (0.55, 0.55), 8: (0.55, 0.55), 7: (0.38, 0.32), 9: (0.38, 0.32),     # shoulders, then the heavy claws
          HEAD: (0.6, 0.55), HELMET: (0.45, 0.35), NECK: (0.8, 0.7),
          PLATE_L: (0.42, 0.3), PLATE_R: (0.42, 0.3), CLOTH: (0.5, 0.35), TASSET_L: (0.8, 0.6), TASSET_R: (0.8, 0.6)}


def spring(values, rate, damping):
    """A loose second-order follower of a cyclic sequence (run round three times so the loop settles)."""
    n = len(values)
    y, v = values[0], 0.0
    out = []
    for i in range(3 * n):
        x = values[i % n]
        v += rate * rate * (x - y) - 2 * damping * rate * v
        y += v
        out.append(y)
    return out[-n:]


def blend(a, b, w):
    out = []
    for ba, bb in zip(a, b):
        row = list(ba)
        for i in range(3, 6):
            row[i] = ba[i] + ((bb[i] - ba[i] + 2048) % 4096 - 2048) * w
        for i in range(6, 9):
            row[i] = ba[i] + (bb[i] - ba[i]) * w
        out.append(row)
    return out


def compose(rig, cfg, frames_a):
    """The loop of the gait's cycles (A and B eased into each other), then the loose parts run through their springs."""
    ticks, speed, cycles = cfg['ticks'], cfg['speed'], cfg.get('cycles', 1)
    if cycles > 1:
        frames_b, _ = quadruped.gait(rig, dict(cfg, **cfg['other']))
    out = []
    for i in range(ticks * cycles):
        if cycles > 1:
            w = 0.5 - 0.5 * math.cos(math.pi * i / ticks)
            pose = blend(frames_a[i % ticks], frames_b[i % ticks], w)
        else:
            pose = [list(b) for b in frames_a[i]]
        pose[0][8] = -round(speed * i)
        out.append(pose)
    total, follow = ticks * cycles, cfg['follow']
    for b, (rate, damping) in FOLLOW.items():
        for ch in (3, 4, 5):
            seq = [out[i][b][ch] for i in range(total)]
            mixed = spring(seq, rate, damping)
            for i in range(total):
                out[i][b][ch] = seq[i] + (mixed[i] - seq[i]) * follow
    # the chest rides on a spring of the pelvis' height: it sinks a moment after each landing and rises late
    heights = [out[i][PELVIS][7] for i in range(total)]
    lagged = spring(heights, 0.45, 0.4)
    for i in range(total):
        out[i][CHEST][7] += (lagged[i] - heights[i]) * cfg['chest_spring']
    closing = [list(b) for b in out[0]]
    closing[0][8] = -round(speed * total)
    out.append(closing)
    return out


for _cfg in PROFILE['gaits'].values():
    _cfg['compose'] = compose


def prepare(model, skeleton):
    """The pivot of the sole (the ball of the foot) read off the foot mesh: the mean of its lowest points, at the middle."""
    import numeric as np
    ankle = LEGS["RH"][2]
    verts = np.array(model.tmd.obj_verts(skeleton[ankle][0]))[:, :3]
    low = verts[verts[:, 1] > verts[:, 1].max() - 4]
    PROFILE['sole'][False] = [0, float(low[:, 1].mean()), float(low[:, 2].mean())]


def battle_idle(data, skeleton):
    """The source game's battle idle (slot 0x21) fitted to this rig: its deep crouch has the thighs raised 50-80 degrees,
    and the hip plates, still in the source, cut through them (as the back plates, at the source's rest, cut through the
    shoulders); the chest, 28 degrees over the field idle's, sits beyond the native range. The hip plates take their
    thigh's turn, the back plates keep the field idle's, the chest leans back 5 degrees; every other channel is the
    source's (tools/models/battle_qa.py lists the slot as polished)."""
    from tools.models import battle_restore
    import animsheet
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    rest = animsheet.slot_frames(model, nb, 0)[0][0]
    frames, loop, events = animsheet.slot_frames(model, nb, 0x21)
    frames = battle_restore.pitched(frames, skeleton, {CHEST: BATTLE_LEAN})
    for pose in frames:
        for plate, thigh in ((TASSET_L, THIGH['LH']), (TASSET_R, THIGH['RH'])):
            pose[plate][3:6] = pose[thigh][3:6]
        for plate in (PLATE_L, PLATE_R):
            pose[plate][3:6] = [int(v) for v in rest[plate][3:6]]
    if [s for s, i in enumerate(model.anims.table) if i == model.anims.table[0x21]] != [0x21]:
        raise ValueError('WarGreymon: the battle idle shares its program')
    model.anims.anims[model.anims.table[0x21]] = mmd.encode_anim(frames, nb, loop, events, tol=0, repeats=True)
    return model.build()


def meramon_idle(data, skeleton):
    """Slot 0 (the field idle) replaced by Meramon's retargeted idle (IDLE_MERAMON): 16 ticks, feet planted, a clean loop;
    the pose's other channels (scales, the positions of every bone but the pelvis) are the rig's own first tick."""
    import animsheet
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    rest, loop, events = animsheet.slot_frames(model, nb, 0)
    frames = []
    for t in range(16):
        pose = [list(v) for v in rest[0]]
        for bone, turns in IDLE_MERAMON.items():
            pose[bone][3:6] = list(turns[t])
        pose[PELVIS][6:9] = list(IDLE_MERAMON_PELVIS[t])
        frames.append(pose)
    frames.append([list(v) for v in frames[0]])
    if [s for s, i in enumerate(model.anims.table) if i == model.anims.table[0]] != [0]:
        raise ValueError('WarGreymon: the field idle shares its program')
    model.anims.anims[model.anims.table[0]] = mmd.encode_anim(frames, nb, loop, [], tol=0, repeats=False)
    return model.build()


def leomon_poor_idle(data, skeleton):
    """Slots 1, 14 and 18 (poor-condition, sick or injured, tired: one shared program) replaced by Leomon's retargeted poor
    idle (POOR_LEOMON): 20 ticks, feet planted, a clean loop; the pose's other channels are the slot's own first tick."""
    import animsheet
    nb = len(skeleton)
    model = mmd.MMD.parse(data, nb)
    rest, loop, events = animsheet.slot_frames(model, nb, POOR_SLOTS[0])
    ticks = len(POOR_LEOMON_PELVIS)
    frames = []
    for t in range(ticks):
        pose = [list(v) for v in rest[0]]
        for bone, turns in POOR_LEOMON.items():
            pose[bone][3:6] = list(turns[t])
        pose[PELVIS][6:9] = list(POOR_LEOMON_PELVIS[t])
        frames.append(pose)
    frames.append([list(v) for v in frames[0]])
    program = model.anims.table[POOR_SLOTS[0]]
    if [s for s, i in enumerate(model.anims.table) if i == program] != list(POOR_SLOTS):
        raise ValueError('WarGreymon: the poor-condition idle does not have exactly slots 1, 14 and 18')
    model.anims.anims[program] = mmd.encode_anim(frames, nb, loop, [], tol=0, repeats=False)
    return model.build()


def build(data, skeleton):
    """The reshaped model with the four clips written on it -> (bytes, proof): chibi's proof (its species patch reaches
    the record) with the clips' checks."""
    from tools.models.field_animations import chibi
    reshaped, proof = chibi.build(data, skeleton)
    exe = mmd.exe()
    kept = exe.skeleton[SPECIES], exe.bone_count[SPECIES]       # the clips are built on this rig, then put back
    try:
        old = mmd.MMD.parse(reshaped, len(skeleton))
        old.type = SPECIES
        exe.skeleton[SPECIES] = skeleton
        exe.bone_count[SPECIES] = len(skeleton)
        prepare(old, skeleton)
        reshaped = old.build()
        profile = dict(PROFILE, source=hashlib.sha256(reshaped).hexdigest())
        result, gait = quadruped.build(reshaped, skeleton, profile)
    finally:
        exe.skeleton[SPECIES], exe.bone_count[SPECIES] = kept
    # The source game's own battle idle (0x21) is one program more than when it shared the field idle; the room for it
    # and for the Buster Dive dash written after this overlay (tools/models/buster_dive.py, slot 0x35) comes
    # from encoding the care, condition and technique clips again exactly (the same ticks in fewer bytes). Field slots,
    # battle slots and the dash's slot are not touched.
    from tools.models import battle_restore
    result = battle_idle(result, skeleton)
    result = meramon_idle(result, skeleton)
    result = leomon_poor_idle(result, skeleton)
    result, packed = battle_restore.compact(result, len(skeleton), 0, set(range(80)) - EXACT_SLOTS)
    storage = motionstorage.audit(result, len(skeleton))
    proof = dict(proof, preceding_recipe=dict(recipe='chibi', output_sha256=proof['output_sha256']),
                 output_sha256=hashlib.sha256(result).hexdigest(), gait=gait,
                 compacted={str(s): list(v) for s, v in sorted(packed.items())},
                 resident_bytes=[storage['resident_bytes'], gait['storage']['resident_limit']])
    proof['bytes'] = [proof['bytes'][0], len(result)]
    return result, proof


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--report', type=Path)
    a = p.parse_args()
    skeleton = json.loads((ROOT / 'content/species/373-wargreymon.json').read_text())['model']['skeleton']
    data, proof = build(a.source.read_bytes(), skeleton)
    a.out.write_bytes(data)
    text = json.dumps(proof['gait'], indent=2, default=str) + '\n'
    if a.report:
        a.report.write_text(text)
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
