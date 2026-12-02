"""The finishers of the three Chaos Generals (ChaosGreymon, ChaosSeadramon, ChaosPiedmon), written and painted here:
black and blood-red darkness, each with its own choreography."""
import numpy as np

from tools.technique_effects.finishers_beam_a import across, muzzle_at, ray
from tools.technique_effects.finishers_rain import forward
from tools.technique_effects.kit import FRAME, POS, Fx, clip, fbm, glow, grid, polar, ring, segment, star

CHAOS = ['#000000', '#240008', '#7c0818', '#e02818', '#ff9040', '#fff0c0']
ABYSS = ['#000000', '#08041c', '#20106c', '#5a30b8', '#a070f0', '#e8d8ff']
JOKER = ['#000000', '#240038', '#7010a0', '#e02060', '#ffd040', '#ffffff']


# ----------------------------------------------------------------- paintings
def twist(seed):
    """A band of dark fire whose strands wind about each other."""
    x, y = grid()
    wind = 0.5 + 0.5 * np.sin(x * 0.55 + (y - 16) * 0.5 + seed)
    return clip(1 - np.abs(y - 16) / 14.5) ** 0.7 * (0.35 + 0.65 * wind) * (0.7 + 0.3 * fbm(seed))


def cross(turn=np.pi / 4):
    """Two blades crossing: an X of light."""
    return clip(star(2, 1.4, 15, 15, turn) + 0.6 * glow(15, 2.5))


def swirl(arms=3, tight=0.35):
    """A whirlpool seen from above: arms winding into a dark eye."""
    r, ang = polar()
    arm = 0.5 + 0.5 * np.cos(arms * ang + r * tight * 3)
    return clip(clip((15 - r) / 2.0) * clip((r - 2.5) / 2.0) * (0.25 + 0.75 * arm))


def card():
    """A playing card: a bright edge, a dark face and a diamond at its heart."""
    x, y = grid()
    edge = clip(1 - np.maximum(np.abs(x - 16) / 9.5, np.abs(y - 16) / 14.5)) < 0.12
    face = (np.abs(x - 16) < 9.5) & (np.abs(y - 16) < 14.5)
    heart = clip(1 - (np.abs(x - 16) / 5 + np.abs(y - 16) / 8))
    return np.where(face, np.where(edge, 1.0, 0.18 + 0.8 * heart), 0.0)


def streak():
    x, y = grid()
    return clip(1 - np.abs(y - 16) / 3.0) * clip(1 - np.abs(x - 16) / 15.0)


# ----------------------------------------------------------------- ChaosGreymon
def cross_calamity():
    """Chaos gathers in two black-red flames at ChaosGreymon's shoulders; two twisting beams sweep in from either side
    and cross on the target, where an X of light flares and bursts into sparks and rising embers."""
    fx = Fx(delay=8, cast_sound=0)
    fx.palette(CHAOS)
    fx.paint(0, twist(1)); fx.paint(1, twist(7)); fx.paint(2, glow(15, 1.2)); fx.paint(3, cross())
    fx.paint(4, ring(13, 2.0)); fx.paint(5, glow(15, 2.0))
    tint, edge = fx.colour(128, 128, 128), fx.colour(110, 20, 20)
    nose, side, left, right = fx.vec(), fx.vec(), fx.vec(), fx.vec()
    charge, life = 9, 14
    fx.particle('swell', 2, charge, 2, (110, 40, 30), 60, grow=40)
    fx.particle('ember', 12, 14, 5, (128, 90, 40), (60, 120), grow=-4, speed=40, lift=45, gravity=4, spread=120)
    fx.particle('flare', 2, 9, 3, (128, 128, 128), 420, grow=120, fade=True)
    fx.particle('ringout', 2, 10, 4, (110, 40, 30), 150, grow=110, fade=True)
    fx.label('main'); fx.when(0, 'begin'); fx.when(charge, 'fire'); fx.when(charge + 3, 'smite')
    fx.end(charge + life + 1)
    fx.label('begin')
    muzzle_at(fx, nose, 8, 20); across(fx, side, 260)
    fx.vcopy(left, nose); fx.vadd(left, side); fx.vcopy(right, nose); fx.vsub(right, side)
    fx.emit('swell', left); fx.emit('swell', right); fx.sound(-55); fx.ret()
    fx.label('fire'); fx.sound(13); fx.call('rayL'); fx.call('rayR'); fx.ret()
    fx.label('smite')
    fx.sound(7); fx.aim(); fx.hit(); fx.vcopy(fx.AT, fx.TCHEST)
    fx.emit('flare', fx.TCHEST); fx.emit('ringout', fx.TCHEST); fx.emit('ember', fx.TCHEST, times=4); fx.ret()
    ray(fx, 'rayL', left, life, 200, 0, edge, tint, jitter=24, alt=1, tip=2)
    ray(fx, 'rayR', right, life, 200, 1, edge, tint, jitter=24, alt=0, tip=2)
    return fx


# ----------------------------------------------------------------- ChaosSeadramon
def abyss_vortex():
    """The water round the target goes black: a whirlpool opens under it, ring inside ring, and drags down; then a
    pillar of dark water stands up out of the eye and dark spray rains back."""
    fx = Fx(delay=8, cast_sound=0)
    fx.palette(ABYSS)
    fx.paint(0, swirl(3)); fx.paint(1, swirl(5, 0.25)); fx.paint(2, ring(13, 2.0)); fx.paint(3, glow(15, 1.3))
    fx.paint(4, twist(3)); fx.paint(5, glow(15, 2.0))
    tint, soft = fx.colour(128, 128, 128), fx.colour(80, 60, 128)
    pool = fx.pool('eye', 1)
    open_at, smite = 4, 11
    fx.particle('foam', 10, 12, 3, (80, 70, 128), (120, 220), grow=14, speed=30, lift=12, spread=200, fade=True)
    fx.particle('rain', 14, 13, 5, (90, 80, 128), (80, 140), speed=40, lift=90, gravity=12, spread=160)
    fx.particle('ripple', 2, 10, 2, (80, 70, 128), 200, grow=100, fade=True)
    fx.label('main'); fx.when(0, 'begin'); fx.when(smite, 'smite'); fx.end(smite + 10)
    fx.label('begin'); fx.sound(-55); fx.aim(); fx.vcopy(fx.AT, fx.TGT); fx.call('eye'); fx.ret()
    fx.label('smite')
    fx.sound(7); fx.aim(); fx.hit(); fx.emit('ripple', fx.TCHEST)
    fx.emit('foam', times=6); fx.emit('rain', times=10); fx.ret()
    fx.begin('eye', pool, 'eye_render', inherit=False); fx.vcopy(POS, fx.AT); fx.ret()
    fx.label('eye_tick'); fx.life(smite + 8); fx.ret()
    fx.label('eye_render')
    fx.lin(fx.T3, FRAME, 40, 120); fx.br(FRAME, '<', 6, 'eye_draw'); fx.set(fx.T3, 360)
    fx.label('eye_draw')
    fx.lin(fx.T2, FRAME, 300, 0)
    fx.flat(POS, fx.T3, tint, cell=0, angle=fx.T2, blend='add')
    fx.lin(fx.T2, FRAME, -200, 0); fx.lin(fx.T3, fx.T3, 3, 0, 4)
    fx.flat(POS, fx.T3, soft, cell=1, angle=fx.T2)
    fx.br(FRAME, '<', smite, 'eye_end')
    fx.lin(fx.T2, FRAME, -40, 700); fx.lin(fx.T3, FRAME, -70, 1500)
    fx.pillar(POS, fx.T2, fx.T3, soft, cell=4); fx.pillar(POS, 200, fx.T3, tint, cell=4)
    fx.label('eye_end'); fx.ret()
    return fx


# ----------------------------------------------------------------- ChaosPiedmon
def black_joker():
    """A great joker card spins out of ChaosPiedmon's hand, turning over and over as it flies, and cuts into the
    target; the card bursts into a storm of cards and sparks."""
    fx = Fx(delay=8, cast_sound=1)
    fx.palette(JOKER)
    fx.paint(0, card()); fx.paint(1, glow(15, 1.2)); fx.paint(2, star(4, 1.5, 13, 14, np.pi / 4))
    fx.paint(3, ring(13, 2.0)); fx.paint(4, streak())
    tint, pink = fx.colour(128, 128, 128), fx.colour(128, 40, 100)
    flight = 7
    fx.particle('trail', 14, 6, 1, (128, 40, 100), 200, grow=-26, fade=True)
    fx.particle('burst', 4, 7, 2, (128, 128, 128), 320, grow=80, fade=True)
    fx.particle('ringout', 2, 9, 3, (128, 40, 100), 150, grow=90, fade=True)
    fx.particle('cards', 14, 14, 0, (128, 128, 128), (170, 250), grow=-6, speed=60, lift=40, gravity=6, spin=18)
    fx.label('main'); fx.when(0, 'begin'); fx.when(8, 'loose'); fx.end(8 + flight + 2)
    fx.label('begin'); fx.sound(-55); fx.ret()
    fx.label('loose')
    fx.sound(13); fx.aim(); fx.vcopy(fx.DEST, fx.TCHEST); fx.call('flown'); fx.ret()
    fx.travel('flown', 1, flight, 'flown_render', 'flown_arrive', every='flown_trail')
    fx.label('flown_trail'); fx.emit('trail', POS); fx.ret()
    fx.label('flown_render')
    fx.lin(fx.T, FRAME, 500, 0)
    fx.sprite(POS, pink, 700, cell=1); fx.sprite(POS, tint, 640, 640, cell=0, blend=None, rot=fx.T); fx.ret()
    fx.label('flown_arrive')
    fx.sound(20); fx.aim(); fx.hit(); fx.vcopy(POS, fx.TCHEST)
    fx.emit('burst', POS); fx.emit('ringout', POS); fx.emit('cards', POS, times=6); fx.ret()
    return fx


EFFECTS = {478: cross_calamity, 479: abyss_vortex, 480: black_joker}
