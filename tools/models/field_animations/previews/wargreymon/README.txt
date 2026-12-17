WarGreymon animation previews (not in the game): poses (.pkl, one pose list per tick) and the scripts that made and
rendered them. They need the council scratch libraries (wolf3b/wolf4 lib, render4); paths inside are scratch paths.
walk (slot 2), tired walk (3), battle walk (35): gen_walk_states_retarget.py -> *_2/_3/_35 pkl; run (4): gen_run_retarget.py
-> run_new_dec.pkl; field idle (slot 0, Meramon) and poor idle (1/14/18, Leomon) are real overlay code in
tools/models/field_animations/wargreymon_gait.py on this branch.
tired walk (slot 3) from Leomon: gen_tired_walk_leomon.py -> tired_walk_leomon_new_3.pkl (31 ticks), render_tired_walk.py
