"""Nyokimon (473, fresh): a furry drop with a pale rim, a white neck and stem and two leaves, on Botamon's skeleton and animations (DW1 type 1),
its leaf texture from Tanemon.

The mesh, UVs and texture page are drawn by authoring/nyokimon.py; see the package docstring.
"""
from tools.models import babies

SPECIES = 473


def build(extracted):
    """Return (MMD, TIM) generated from the player's DW1 extraction."""
    return babies.build_species(SPECIES, extracted)
