"""Old barge: the sound. Runs inside: node studio.mjs build <slug>"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'engine', 'kit'))
from mixkit import Mix
m = Mix(__file__)
m.voice()
T_BANG = next((e['t'] for e in m.BL if e['type'] == 'blast'), m.DUR)
m.music('tense', energy=lambda t: 1 if t < m.S['02'] else 2, stops=[(T_BANG - .30, m.DUR)])      # silence just before the bang makes it bigger
m.standard()                                                      # blast and splash come from the scene
m.amb('sea', 1., gain=.8)
m.amb('engine', m.during('01', '03'), gain=.5, pan=.2)            # we hear the boat only in its own shots
m.amb('fire', lambda t: 0. if t < T_BANG + .3 else 1., gain=.8)
m.master()
