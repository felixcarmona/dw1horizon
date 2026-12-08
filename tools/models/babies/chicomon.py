"""Chicomon (481, fresh): a blue drop with one swept ear, on Botamon's skeleton and animations (DW1 type 1).

The mesh, UVs and texture page are drawn by authoring/chicomon.py; see the package docstring.
"""
from tools.models import babies

SPECIES = 481


def build(extracted):
    """Return (MMD, TIM) generated from the player's DW1 extraction."""
    return babies.build_species(SPECIES, extracted)
