# Starmon: new model (work in progress)

Work behind the Council previews of replacing Starmon's model. Nothing here is used by the build: the game is unchanged.

- `pose.py`: the new body (legs, arms, lean), set by environment variables. Defaults used by the other two scripts.
- `stcmp2.py`: size and proportions (body +10%, 0.90 beside the tamer).
- `retarget.py OUT.mp4`: every clip, retargeted from Mamemon's animations onto the new body. Run from the checkout with a
  built `build/council`; needs ffmpeg.

Left to do before it can ship: bake the retarget into real bone animations, full build, test in game, approval.
