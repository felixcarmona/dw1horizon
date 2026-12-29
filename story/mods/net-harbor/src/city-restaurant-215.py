# The Restaurant (215, Digitamamon's kitchen): Octomon's kitchen, once he has joined File City. He cooks the fish the tamer brings,
# free, one at a time, and the partner eats it on the spot. The same kitchen stands in 214 (the Restaurant's other
# look): the two files are copies, one script each.
# Twelve fish, three sizes: small (Digianchovy, Digisnapper, Digisardine, Digisquid) discipline +15; medium
# (DigiTrout, Digiseabass, BlackTrout, Digimackerel, Digieel) happiness +20; large (Digicatfish, Digituna, Digimarlin) tiredness -50
# and happiness +15. Each meal also feeds like a plate of the Restaurant (energy 35); a full partner refuses and the fish
# stays in the bag.
from dw import *
from dw.names import *
from dw.base.restaurant_215 import restaurant
from .state import *

octomon = restaurant.npc(Species.Octomon, at=(-850, -850), still=True, hp=3000, mp=1000, offense=300, defense=300, speed=300, brain=100,
                         bits=0, range=0, when=trigger(OCTO_JOINED))


def eats():
    partner.add(energy=35)
    partner.add(weight=2)
    partner.play(11, wait=True)


@octomon.on_talk(scene=True)
def kitchen():
    say("Eight pots, eight fires! Brought fish?")
    pick = pick_item(food=True)
    if pick is Picked.EMPTY or pick is Picked.CANCELLED:
        say("No fish, no dish.")
    elif not (pick == Item.Digianchovy or pick == Item.Digisnapper or pick == Item.Digisardine or pick == Item.Digisquid
              or pick == Item.Digieel or pick == Item.DigiTrout or pick == Item.Digiseabass or pick == Item.BlackTrout
              or pick == Item.Digimackerel or pick == Item.Digicatfish or pick == Item.Digituna or pick == Item.Digimarlin):
        say("That's not a fish. I only cook fish.")
    elif partner_energy_full and not partner.hungry:
        partner.play(anim.refuse)
        say("Full? Then come back hungry. Keep the fish.")
    else:
        take_picked()
        say("Give it here. You sit down.")
        if pick == Item.Digicatfish or pick == Item.Digituna or pick == Item.Digimarlin:
            eats()
            partner.sub(tiredness=50)
            partner.add(happiness=15)
            narrator.say("A big plate. {partner} eats it all and looks rested.")
        elif pick == Item.DigiTrout or pick == Item.Digiseabass or pick == Item.BlackTrout or pick == Item.Digimackerel or pick == Item.Digieel:
            eats()
            partner.add(happiness=20)
            narrator.say("A good plate. {partner} looks very happy.")
        else:
            eats()
            partner.add(discipline=15)
            narrator.say("A small plate. {partner} eats it neatly, every bite.")
