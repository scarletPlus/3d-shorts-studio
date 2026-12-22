# A shot plan: every cut of the video in order, and which Blender set renders it. For videos with more than one place.
#   from plan import Plan
#   def PLAN(film):
#       S, E, W = film.S, film.E, film.W
#       return [(0.0, 'sky', 'hook'), (W('01', 'fake') - .1, 'field', 'reveal'), (S('02'), 'doc', 'photo'), ...]     # (start, set, shot name)
# In each set's file (blender/<set>.py):
#   PL = Plan(film, PLAN); film.run(shots={'shot_default': PL.dispatch(globals())}, apply=apply, render_setup=render_setup, spans=PL.spans('sky'), tag='sky')
#   def hook(t, st, a, b): st['cam'] = ...; return st                          # a, b = when this shot starts and ends
# List the sets in video.json: "sets": ["sky", "field", "doc"].  A 'doc' set is a real photo or document drawn by main.js over black frames.
class Plan:
    def __init__(s, film, plan):
        s.film = film; P = plan(film)
        s.P = [(t, P[k + 1][0] if k + 1 < len(P) else film.DUR + 1, st, key) for k, (t, st, key) in enumerate(P)]
        for t, _, _, _ in s.P[1:]:                     # a cut inside a line -> film.CUTS (the camera keys both sides of it)
            sid = film.shot_at(t)
            if abs(film.S(sid) - t) > 1e-6: film.CUTS.setdefault(sid, []).append(t)
        for k in film.CUTS: film.CUTS[k].sort()
    def at(s, t):
        for a, b, st, key in s.P:
            if t < b: return a, b, st, key
        return s.P[-1]
    def spans(s, name):
        out = []
        for a, b, st, _ in s.P:
            if st != name: continue
            if out and abs(out[-1][1] - a) < 1e-9: out[-1] = (out[-1][0], b)
            else: out.append((a, b))
        return out
    def dispatch(s, fns):
        def shot(t, st):
            a, b, _, key = s.at(t); st['shot'] = key
            return fns[key](t, st, a, b)
        return shot
