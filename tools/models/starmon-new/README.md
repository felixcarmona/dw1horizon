# Starmon: new body and animations

Starmon's model as the Council agreed it. The build replays the stored model delta; these scripts made it.

- `pose.py`: the new body (legs, arms, lean), set by environment variables. Defaults used by the other scripts.
- `stcmp2.py`: size and proportions (body +10%, 0.90 beside the tamer).
- `retarget.py OUT.mp4`: every clip, retargeted from Mamemon's animations onto the new body.
- `bake.py OUT.MMD`: that retarget as new meshes and real bone animations, in final game units (the size row is 1.0).
  Store it with `tools/models/edit.py put 243 OUT.MMD TIM --force`.

All of them run from the checkout with a `build/council` made from the model this one replaces.
Differences from the preview video: each ribbon segment moves as one piece, and looping clips fit a whole number of
the donor's cycles.
