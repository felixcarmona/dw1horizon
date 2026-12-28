# art/foreground

Pieces cut out of `../plaza.png` by mask, at the same pixels, for the things the tamer walks behind on the Plaza (301): the
market stand, the scale and the bell. `../../maps/foreground/PLAZ01.json` places each one (`at`, top-left pixel in the
picture) and the picture pixel where it meets the ground (`depth`), which sets how deep it sorts; the build draws them so that
they cover the tamer walking behind them (`tools/maps/foreground_depth_a.py`). They are not drawn or changed by hand.
