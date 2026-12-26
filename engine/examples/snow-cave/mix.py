"""Snow cave: the sound. Runs inside: node studio.mjs build <slug>"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'engine', 'kit'))
from mixkit import Mix, sample, add, whoosh, thump, click, lp, hp, SR
import numpy as np
m = Mix(__file__)
m.voice()
T_DIG, T_HEAT, T_END = m.word('02', 'dig'), m.word('02', 'heat.'), m.word('03', 'Congratulations!')
m.music('wonder', energy=lambda t: 1 if t < m.S['02'] else (2 if t < T_END - .05 else 3), stops=[(T_END - .35, T_END - .05)], hits=[(T_END - .05, 'chord')])
T_ROOF = m.word('03', 'snow') + .13
outside = lambda t: 1. - .85 * min(1., max(0., (t - (T_DIG + .9)) / .6)) + .5 * min(1., max(0., (t - T_ROOF) / .3))            # the wind drops when we go into the cave
m.amb('wind', outside, gain=.6)
steps = m.KN('footstep_snow_00')
m.on('step', lambda e: m.fx_at(m.rec(steps, pitch=.95 + .1 * np.random.rand()), e['t'], .55, -.2))
m.on('dig', lambda e: m.fx_at(m.rec(m.KN('footstep_snow_002'), pitch=.8), e['t'], .8))
m.on('whoosh', lambda e: m.fx_at(whoosh(.5), e['t'], .5))
m.on('cold', lambda e: m.fx_at(lp(whoosh(.3), 3000), e['t'], .35, .3))
m.on('warm', lambda e: m.fx_at(lp(whoosh(.8), 1800), e['t'], .35))
m.on('pop', lambda e: m.fx_at(click(1.4), e['t'], .5 * e.get('gain', 1)))
m.on('ding', lambda e: m.fx_at(m._bell(1568, .9, .8), e['t'], .5))
# the roof lands on his head: a crack, a soft heavy thud, crumbs; the wind comes back in through the hole
m.on('crack', lambda e: (m.place(m.rec(m.KN('footstep_snow_002'), pitch=1.5), e['t'], .9), m.clang(e['t'], .12, 1.7)))
m.on('whump', lambda e: (m.place(thump(1., 55), e['t'], 1.1), m.place(m.rec(m.KN('footstep_snow_002'), pitch=.5), e['t'], 1.), m.rubble(e['t'] + .08, .45, 1.1)))
m.master()
