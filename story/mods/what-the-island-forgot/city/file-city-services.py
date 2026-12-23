# File City's top map (script 162): Sukamon, a resident who had nothing to do, sweeps the island's poop for 1000 bits (from
# 16:00 to 20:00: story/base/maphead/hooks.py). Palmon is a card rival too (docs/mods/card-duels.md): it offers its duel here until it is beaten.
from dw import *
from dw.names import *
from dw.text import text
from dw.base.file_city_168 import sukamon, city_168, kokatorimon, slot6
from ..state import challenger, CH_KOKATORIMON, CARD_RIVAL_PALMON

t5 = text.s156.sec5

@sukamon.on_talk(when=recruited(Species.Sukamon))
def sweep():
    say("Poop, poop, everywhere! For 1000 Bits I'll clean up the whole island.")
    if not ask(yes="Clean it up", no="No thanks"):
        return
    if bits < 1000:
        say(t5.u2)
        return
    take(bits=1000)
    raw.call_digimon_routine(DigimonRoutine.clear_poop)
    say("All gone! Not a single pile left on the island.")

# Resident challenges (content/tables/resident-challenges.json): the day Kokatorimon is out waiting at its old
# spot, it is not here.
@city_168.on_enter(when=engine.game_beaten)
def challenger_out_kokatorimon():
    if challenger == CH_KOKATORIMON:
        kokatorimon.leave()


# Card rival 0, the farm seat (docs/mods/card-duels.md): whoever keeps the meat farm, Palmon (deck 16) until Vegiemon comes,
# then Vegiemon (deck 25; slot 6 is Vegiemon's on screens 170/173/176/179). Both share bit 0: beating either counts. Until it
# is beaten it offers its duel first, in the dispenser's library (script 219 section 53, city/card-duel-offer.py: script 162
# has no room for the words, and section 53 picks Vegiemon's deck); "Not now" sets pstat 139 (card_duel_result, unsaved) = 4
# and jumps back to this talk (section 11), which then goes on into the farmer's own, and the offer stays away until the
# screen loads again.
@slot6.on_talk(when=(recruited(Species.Palmon) or recruited(Species.Vegiemon)) and pstat(162) != 0
                     and not trigger(CARD_RIVAL_PALMON) and pstat(139) != 4)
def card_duel_palmon():
    pstat(138).set(16)
    jump_to_script(219, 53)


@city_168.on_enter(when=pstat(139) == 4)
def card_duel_offer_again():
    pstat(139).set(0)
