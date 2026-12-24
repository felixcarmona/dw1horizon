"""The help of the title menu's OPTIONS box in every language: OPTHELP.BIN (tools/options_help.py)."""
from tools import options_help

NAME = 'options_help'
DESCRIPTION = 'OPTIONS help texts'
AFTER = ()


def outputs(ctx):
    return [('OPTHELP.BIN', 'OPTHELP.BIN')]


def build(ctx):
    options_help.build(ctx.path('OPTHELP.BIN'))
