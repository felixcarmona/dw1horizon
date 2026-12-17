WarGreymon animation previews (not in the game): poses (.pkl, one pose list per tick) and the scripts that made and
rendered them. They need the council scratch libraries (wolf3b/wolf4 lib, render4); paths inside are scratch paths.
walk (slot 2), tired walk (3), battle walk (35): gen_walk_states_retarget.py -> *_2/_3/_35 pkl; run (4): gen_run_retarget.py
-> run_new_dec.pkl; field idle (slot 0, Meramon) and poor idle (1/14/18, Leomon) are real overlay code in
tools/models/field_animations/wargreymon_gait.py on this branch.
tired walk (slot 3) from Leomon: gen_tired_walk_leomon.py -> tired_walk_leomon_new_3.pkl (31 ticks), render_tired_walk.py
waist armor (loincloth 16, side plates 17/18) polish: polish_waist_armor.py IN.pkl OUT.pkl N [breathe] pushes the three bones out of
the thigh/shin/pelvis hulls (min-norm offsets, Viterbi over time, loincloth pitch only, so both sides stay mirrored) and keeps the
spring motion; waist_penetration_check.py measures it; render_waist_armor_polish.py makes the before/new video. tired walk pkl is
the polished one; the poor idle's polish is written into POOR_LEOMON (bones 16-18) in wargreymon_gait.py; walk had no clipping.
shin polish: shin_polish.py IN.pkl OUT.pkl N re-solves thigh, shin and foot of each leg per tick (hinge knee, ankle position and foot
world rotation kept, so feet stay planted) so the shin plate faces along the leg instead of being turned sideways; then
polish_waist_armor.py again for the cloth. Outputs: *_shin_polish.pkl; poor idle's result is written into POOR_LEOMON bones 10-15.
render_shin_polish.py makes the before/new video.
feet polish: feet_polish2.py IN.pkl OUT.pkl rewrites only the foot bones (12, 15): planted ticks keep the clip's pitch (a hovering
planted tick is put back on the floor), the airborne foot pitch/yaw/roll follow one smooth curve from toe-off to heel strike
(feet_polish.py holds the helpers), the heel-strike tick eases within 6 units of the floor. feet_check.py measures steps, floor
clearance and planting; render_feet.py makes the before/after video. Outputs: *_feet_polish.pkl.
feet from Agumon: feet_from_agumon.py OUTDIR replaces the feet polish: foot bones 12 and 15 only take Agumon's own foot pitch curve of the same
state (slot 3 tired walk, 2 walk, 4 run; his foot bones 21 and 17), four landmarks per cycle (flat plant start/end, deepest toe-down,
heel-strike peak) time-warped onto WarGreymon's planted run, added to its flat pitch, limited only where the sole would cross the floor.
render_feet_from_agumon.py makes the Agumon | before | after video. Outputs: *_feet_agumon.pkl.
feet into the ground: feet_ground.py OUTDIR is feet_from_agumon.py without the floor limit. Agumon, Greymon and MetalGreymon swing the foot
toe-down while the ankle is lifted, so the claw tips go below the ground line (lowest vertex height, units: Agumon -53/-55/-34 tired/walk/run,
Greymon -61/-65/-49, MetalGreymon -96/-96/-93); the old script clamped that away. Only the flat-planted ticks keep the clip's pitch; foot bones 12
and 15 only. render_feet_ground.py makes the Agumon | Greymon | before | after video. Outputs: *_feet_ground.pkl.
