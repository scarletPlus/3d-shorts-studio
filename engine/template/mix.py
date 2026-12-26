"""TITLE: mix (engine/kit/mixkit.py). Runs inside: node studio.mjs build <slug>        LEVELS=1 prints how loud everything is, line by line"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'engine', 'kit'))
from mixkit import Mix, sample, add, whoosh, thump, click, SR
m = Mix(__file__)
m.voice()
m.music('wonder', energy=lambda t: 2)
m.standard()                                      # the kit's own sounds for the picture events blast, splash, clang, rubble, passby, steps, whoosh, pop, hit, ding
# a place has its own sound, only while it is on screen:      m.amb('wind', m.during('01', '02'), gain=.6)
# your own sound for a picture event:                          m.on('door', lambda e: m.place(m.rec(m.KN('doorClose')), e['t'], .8))
m.master()                                        # names every picture event that still has no sound
