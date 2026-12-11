# SuperStarmon's new body

An offline authoring tool; the build only replays the stored model delta.

`bake.py 244.MMD OUT.MMD`, then `edit.py put 244 OUT.MMD TIM --force`. The input is the model replaced, at its
in-game size (`imported-species-models/244-size.MMD` of a build before this change); the size row's factor is 1.0.

The shape: Starmon's guard arms, no hip pieces, the shins at their own size leaning into the body, the right leg
mirrored onto the left, the upper body facing straight ahead, body and fists bigger, 0.98 of the tamer. Every clip
the model had is carried over as model-axis rotations from its old idle; the record's numbers are the script's output.

Since SuperStarmon wears Starmon's body (`tools/models/superstarmon_wear.py`, the `dress` entry of
content/models/imports/models.json), this model is no longer drawn as it is: the build takes its texture and its
sunglasses bone from it, and the mesh, rig and animations from Starmon.
