# art/foreground

Pieces cut out of the screen pictures by mask, at the same pixels, for the things the tamer walks behind: on the Plaza (301)
the market stand, the scale and the bell; on the Cave Mouth (305) the rusty tin and the coral; on the Breakwater (307) the
platform's four bollards and the pipe lamp; in the Gallery (308) the crate. Each file is named after its screen file.
`../../maps/foreground/<FILE>.json` places each one (`at`, top-left pixel in the
picture) and the picture pixel where it meets the ground (`depth`), which sets how deep it sorts; the build draws them so that
they cover the tamer walking behind them (`tools/maps/foreground_depth_a.py`). They are not drawn or changed by hand.
