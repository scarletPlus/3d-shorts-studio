"""TITLE: mix (engine/kit/mixkit.py). Runs inside: node studio.mjs build <slug>"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'engine', 'kit'))
from mixkit import Mix, sample, add, whoosh, thump, click, SR
m = Mix(__file__)
m.voice()
m.music('wonder', energy=lambda t: 2)
m.on('whoosh', lambda e: m.fx_at(whoosh(.4), e['t'], .6))
m.on('pop', lambda e: m.fx_at(click(1.4), e['t'], .5))
m.master()
