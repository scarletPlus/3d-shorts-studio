"""The mix, shared by every video. A video's mix.py becomes a few lines:

    import sys; sys.path.insert(0, KIT)      # the template sets KIT = <repo>/engine/kit
    from mixkit import Mix
    m = Mix(__file__)
    m.voice()                                                   # voice/<id>.wav, polished, at each line's time
    m.music('wonder', energy=lambda t: 0 if t < m.word('02', 'So') else 2, stops=[(a, b)])   # original music, see STYLES
    m.amb('wind', 'snow', gain=.5)                              # code-made ambience (wind rain sea engine fire room) that follows a 0..1 curve from bl_events.json, or a function of time
    m.bed('freesound-storm/*', 1., gain=.4)                     # the same with a recording from assets/sfx/
    m.standard()                                                # the kit's own sounds for events called blast, splash, clang, rubble, passby, steps, whoosh, pop, hit, ding
    m.on('dig', lambda e: m.place(m.rec(m.KN('footstep_snow_002'), d=.6), e['t'], .7))    # your own sound for a picture event (KN = a Kenney sound, FS = Freesound)
    m.amb('sea', m.during('02', '04'), gain=.6)                 # a place has its sound: only while these lines are on screen, cut with the picture
    m.master()                                                  # ducking, levels, limiter -> mix.wav (the build brings it to -14 LUFS)

place() is the way to put a sound down: it ends with the shot (until='shot'; None = let it ring) and steps back while somebody speaks (under=.45: 45 % quieter
under solid talk), so a bang never covers a word. fx_at() is the bare version without both. At the end master() names every picture event that has no sound, and the
moments where the sounds are louder than the voice. LEVELS=1 before the command prints a table of voice, music, effects and beds per line.

Music STYLES are written in code (no samples, no licences): playful (marimba, pizzicato, brushes; the escalation videos),
wonder (celesta, soft pad, felt piano pulse; "you are the animal"), tense (low pulse, ticking, sub hits; true stories)."""
import os, sys, json, numpy as np, soundfile as sf
from scipy.signal import resample_poly, lfilter
from scipy.ndimage import uniform_filter1d
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'core', 'audio'))
from sfx import SR, t_, env_exp, bp, lp, hp, norm, add, limit, compress, whoosh, thump, click
_here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _here)
from audio import sample, find

db = lambda x: 10 ** (x / 20)
NOTE = lambda m: 440 * 2 ** ((m - 69) / 12)
_n = lambda s: ''.join(c for c in s.lower() if c.isalnum() or c == "'")

def biquad(x, f0, gdb, q=.8, kind='peak'):   # RBJ cookbook EQ
    A = 10 ** (gdb / 40); w = 2 * np.pi * f0 / SR; al = np.sin(w) / (2 * q); c = np.cos(w)
    if kind == 'peak': b = [1 + al * A, -2 * c, 1 - al * A]; a = [1 + al / A, -2 * c, 1 - al / A]
    else:
        sA = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) - (A - 1) * c + sA), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sA)]
        a = [(A + 1) + (A - 1) * c + sA, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sA]
    return lfilter(np.array(b) / a[0], np.array(a) / a[0], x)

class Mix:
    def __init__(s, mix_py, seed=41):
        s.DIR = os.path.dirname(os.path.abspath(mix_py)); s.rng = np.random.default_rng(seed)
        s.TL = json.load(open(os.path.join(s.DIR, 'timeline.json'))); s.DUR = s.TL['dur']; s.N = int(s.DUR * SR) + SR // 4
        s.vo, s.mu, s.fx, s.bd = (np.zeros((s.N, 2)) for _ in range(4))
        p = os.path.join(s.DIR, 'events.json'); s.EV = json.load(open(p))['ev'] if os.path.exists(p) else []
        p = os.path.join(s.DIR, 'bl_events.json'); bl = json.load(open(p)) if os.path.exists(p) else {}
        s.BL = bl.get('ev', []); s.CV = bl.get('curves', {})
        s.S = {L['id']: L['t0'] for L in s.TL['lines']}; s.E = {L['id']: L['t1'] for L in s.TL['lines']}
        s.WD = {L['id']: L['words'] for L in s.TL['lines']}; s.TS = np.arange(s.N) / SR; s.handlers = {}; s._talk = None
        p = os.path.join(s.DIR, 'anchors.json'); sh = json.load(open(p)).get('shots') if os.path.exists(p) else None
        if not sh: L = s.TL['lines']; sh = [[q['id'], 0. if i == 0 else q['t0'], L[i + 1]['t0'] if i + 1 < len(L) else s.DUR] for i, q in enumerate(L)]
        s.SHOTS = [(q[0], float(q[1]), float(q[2])) for q in sh]; s.CUTS = sorted({round(float(c), 3) for c in s.CV.get('cuts', [])} | {round(a, 3) for _, a, _ in s.SHOTS if a > 0})
    # ---- time ----
    def word(s, lid, w, n=0):
        """the second at which a word of a line is said (n = 1: the second time it comes)"""
        hits = [x[1] for x in s.WD[lid] if _n(x[0]) == _n(w)]
        return hits[n] if len(hits) > n else s.S[lid]
    def curve(s, name, smooth=.15):
        """loudness over time from a function of t, a curve the scene wrote (Film.run(curves=...)), or during()"""
        if hasattr(name, '__len__') and not isinstance(name, str): return np.asarray(name, float)       # from during(): cut to the picture, not smoothed
        if callable(name): c = np.array([name(t) for t in s.TS[::480]], float); c = np.interp(s.TS, s.TS[::480], c)
        elif isinstance(s.CV[name], dict): k = sorted((int(a), float(b)) for a, b in s.CV[name].items()); c = np.interp(s.TS, [a / s.CV['fps'] for a, _ in k], [b for _, b in k])      # a video in several sets: frame -> value
        else: c = np.interp(s.TS, np.arange(len(s.CV[name])) / s.CV['fps'], np.array(s.CV[name], float))
        return uniform_filter1d(c, max(1, int(smooth * SR))) if smooth else c
    def shot_end(s, t):
        """the moment the picture cuts away from what is on screen at t (a new line, or a cut inside a line)"""
        return next((c for c in s.CUTS if c > t + .02), s.DUR)
    def during(s, *lines, fade=.06):
        """1 while these voice lines are on screen, 0 otherwise: the mask of a bed or an ambience, cut with the picture. ('02', 1.5, 4.) = only that part of the time"""
        k = np.zeros(s.N)
        for q in lines:
            for a, b in [(q[-2], q[-1])] if isinstance(q, (tuple, list)) else [(a, b) for i, a, b in s.SHOTS if i == q]: k = np.maximum(k, np.clip(np.minimum((s.TS - a) / fade + .5, (b - s.TS) / fade + .5), 0, 1))
        return k
    def talk(s, t, d=.5):
        """0..1: how much of the next d seconds somebody speaks"""
        if s._talk is None: s._talk = uniform_filter1d((uniform_filter1d(np.abs(s.vo).mean(1), int(.05 * SR)) > .015).astype(float), int(.12 * SR))
        a = int(max(0., t) * SR); return float(s._talk[a:a + int(d * SR)].mean()) if a < s.N else 0.
    # ---- sounds ----
    def nz(s, d): return s.rng.standard_normal(len(t_(d)))
    @staticmethod
    def fade(x, a=.01, b=.05):
        n = len(x); ia, ib = min(n, int(a * SR)), min(n, int(b * SR))
        if ia: x[:ia] *= np.linspace(0, 1, ia)
        if ib: x[-ib:] *= np.linspace(1, 0, ib)
        return x
    def FS(s, pat):
        """a downloaded Freesound recording by a part of its name"""
        return find('freesound-*/*' + pat + '*')[0]
    def KN(s, pat):
        """a Kenney sound by a part of its name"""
        return find('kenney-*/**/*' + pat + '*')[0]
    def rec(s, path, d=None, start=0., pitch=1.):
        """a recording, cut (start, d in seconds) and higher or lower (pitch)"""
        x = sample(path, pitch=pitch); a = int(start * SR); x = x[a:] if d is None else x[a:a + int(d * SR)]
        return s.fade(x.copy(), .01, .08 if d is None else min(.25, d / 3))
    @staticmethod
    def loop_to(x, d, xf=.5):
        n, f, L = int(d * SR), int(xf * SR), len(x)
        if L >= n: return x[:n].copy()
        out = np.zeros(n); r = np.linspace(0, 1, f); pos = 0
        while pos < n:
            y = x.copy(); y[-f:] *= r[::-1]
            if pos: y[:f] *= r
            m = min(L, n - pos); out[pos:pos + m] += y[:m]; pos += L - f
        return out
    def fx_at(s, x, t, g=1., pan=0.):
        """a sound at second t, as it is; place() also ends it with the shot and keeps it under the voice"""
        add(s.fx, x, t, g, pan)
    def place(s, x, t, g=1., pan=0., until='shot', under=.45, tail=.12):
        """A sound at t that ends with the shot it belongs to and steps back under words. until: 'shot', None (rings out) or a time. under: how much quieter under solid talk (0 = never).
        tail: seconds it may run over the cut. pan: -1 left .. 1 right."""
        if t < 0: x = x[int(-t * SR):]; t = 0.
        e = s.shot_end(t) if until == 'shot' else until
        if e is not None:
            n = int((e + tail - t) * SR)
            if n <= 0: return
            if n < len(x): x = x[:n].copy(); f = min(n, int(max(.03, tail) * SR)); x[-f:] *= np.linspace(1, 0, f)
        s.fx_at(x, t, g * (1 - under * s.talk(t, min(1., max(.15, len(x) / SR)))), pan)
    def on(s, typ, fn):
        """fn(e) is called by master() for every picture event of this type; e['t'] = when"""
        s.handlers[typ] = fn
    # ---- the kit's own sounds, written in code (a CC0 recording from assets/sfx/freesound-... goes on top when you downloaded one) ----
    def _have(s, *pats):
        for p in pats:
            q = find('freesound*/**/*' + p + '*')
            if q: return q[0]
    def _grains(s, d, rate, lo, hi, tau=.03, fall=1.):
        """many short ticks, dense at first: drops, gravel, splinters"""
        out = np.zeros(int(d * SR)); n = int(rate * d); at = s.rng.random(n) ** (1 + fall) * (d - .08)
        for a in at:
            L = int(SR * tau * s.rng.uniform(.4, 1.6)); i = int(a * SR); y = s.rng.standard_normal(L) * np.exp(-np.arange(L) / (L / 4)); out[i:i + L] += (y * s.rng.uniform(.2, 1.) ** 2)[:max(0, len(out) - i)]
        return bp(out, lo, hi)
    def blast(s, t, v=1., far=0., pan=0., until='shot'):
        """an explosion. far: 0 beside us (crack, body, rubble), 1 on the horizon (a dull roll, and later: use t + distance / 340)"""
        d = 3.4; q = t_(d); w = s.nz(d); near = 1 - far; soft = np.minimum(1, q / (.002 + .05 * far)); cut_ = lambda x, a, b, k: lp(x, a) * np.exp(-q / k) + lp(x, b) * (1 - np.exp(-q / k))      # the bright part dies first
        v = v * (1 - .62 * far); y = cut_(w, 5200 * near + 500, 420 + 500 * near, .09 + .13 * near) * (np.exp(-q / .16) + .42 * np.exp(-q / .62)) * 1.9 + lp(s.nz(d), 95) * 6 * np.exp(-q / .85) * (1 + .5 * np.interp(q, np.linspace(0, d, 24), s.rng.uniform(-1, 1, 24)))
        y = np.tanh(y * soft * 1.5); y[:int(.012 * SR)] += hp(s.nz(.012), 1500) * np.linspace(1, 0, int(.012 * SR)) * .9 * near; s.place(norm(y) * .95, t, v, pan, until, .5, .3); s.place(s._sub(1.3, 36) * np.minimum(1, t_(1.3) / .004), t, v * .9, 0., until, .3, .3)
        r = s._have('explosion', 'blast')
        if r: s.place(lp(s.rec(r, 3.5), 9000 * near + 500), t, v * .8, -pan * .5, until, .5, .3)
        if far < .5: s.place(norm(s._grains(2.2, 70, 500, 5200)) * np.minimum(1, t_(2.2) / .15), t + .35, v * .30 * near, -pan, until, .5, .2)
    def splash(s, t, v=.8, size=1., pan=0., until='shot'):
        """something hits the water. size: .4 a stone, 1 a man, 3 a bomb's column (lower and longer)"""
        d = .9 + .5 * size; q = t_(d); k = size ** -.35; y = bp(s.nz(d), 260 * k, 5200 * k) * (np.minimum(1, q / .012) * np.exp(-q / (.16 + .10 * size)) + .28 * np.minimum(1, q / .15) * np.exp(-q / (.30 + .25 * size))); s.place(norm(y), t, v * .8, pan, until, .45)
        s.place(norm(s._grains(d, 160, 900, 6500, .012, .4)), t + .10, v * .28, -pan, until, .45); s.place(thump(1., 58 * k), t, v * .8 * min(1.3, size ** .5), 0., until, .3); r = s._have('splash')
        if r: s.place(s.rec(r, 2.), t, v * .6, -pan * .5, until, .45)
    def clang(s, t, v=.6, pitch=1., pan=0., until=None):
        """metal is hit. pitch: .4 a hull or a big door, 1 a tool, 1.6 a coin"""
        d = 1.1; q = t_(d); y = sum(a * np.sin(2 * np.pi * 410 * pitch * f * q + f) * np.exp(-q / (k / pitch ** .5)) for f, a, k in ((1, 1, .30), (1.52, .7, .22), (2.31, .6, .16), (3.17, .45, .10), (4.6, .35, .06), (6.3, .25, .04))); n = int(.006 * SR); y[:n] += s.rng.standard_normal(n) * np.linspace(1.5, 0, n); s.place(norm(y), t, v * 1.3, pan, until); s.place(thump(1., 95 * pitch ** .5), t, v * .7, 0., until)
    def rubble(s, t, v=.6, d=1.6, pan=0., until='shot'):
        """stones, planks and plaster that come down"""
        s.place(np.tanh(norm(s._grains(d, 85, 180, 3200, .05, .8)) * 3.), t, v * .85, pan, until); s.place(norm(lp(s.nz(d), 240) * np.exp(-t_(d) / (d / 3))), t, v * .6, 0., until)
    def passby(s, t, v=.8, pan=.4, pitch=1., before=1.0, after=1.6, until='shot'):
        """something fast goes past the camera at t (jet, train, truck, car): it grows, tears past from one side to the other, and its note drops. pitch: 1 a jet, .5 a truck"""
        d = before + after; q = t_(d) - before; env = np.where(q < 0, np.exp(q / .30), np.exp(-q / .5)); r = 1.18 - .32 / (1 + np.exp(-q / .06)); ph = 2 * np.pi * np.cumsum(r * 620 * pitch) / SR; w = s.nz(d); tone = sum(np.sin(ph * k + k) / k for k in (1, 1.51, 2.02, 3.1)) * .16
        y = (bp(w, 200 * pitch, 2600 * pitch) + lp(s.nz(d), 170) * 2.6 * np.where(q < 0, np.exp(q / .15), np.exp(-q / .8)) + tone + hp(w, 3000) * .25 * np.exp(-np.abs(q) / .12)) * env; y = np.tanh(norm(y) * 2.2); m = np.clip(.5 + q / .5, 0, 1); a = max(0., t - before); y = y[int((a - (t - before)) * SR):]; m = m[-len(y):]
        s.place(y * (1 - m), a, v, -pan, None if until is None else (s.shot_end(t) if until == 'shot' else until), .45, .15); s.place(y * m, a, v, pan, None if until is None else (s.shot_end(t) if until == 'shot' else until), .45, .15)
    def steps(s, t, n=1, rate=2., v=.5, pan=0., on='concrete'):
        """footsteps from t: n of them, rate per second. on: a Kenney ground, concrete carpet grass snow wood"""
        F = find('kenney-*/**/*footstep_' + on + '*')
        for i in range(n): s.place(s.fade(sample(F[int(s.rng.integers(len(F)))], pitch=s.rng.uniform(.92, 1.08)).copy(), .001, .05), t + i / rate + (s.rng.uniform(-.02, .02) if i else 0), v * s.rng.uniform(.8, 1.), pan)
    def standard(s):
        """Gives these picture events the kit's own sounds: blast(v, far), splash(v, size), clang(v, pitch), rubble(v, dur), passby(v, pitch), steps(n, rate, on), whoosh, pop, hit, ding. K.ev(st, 'splash', t, size=3) in the scene is enough.
        Call it first; your own m.on('blast', ...) after it wins."""
        g = lambda e, k, d: e.get(k, d); pan = lambda e: float(e.get('pan', 0.))
        s.on('blast', lambda e: s.blast(e['t'], g(e, 'v', 1.), g(e, 'far', 0.), pan(e))); s.on('splash', lambda e: s.splash(e['t'], g(e, 'v', .8), g(e, 'size', 1.), pan(e))); s.on('clang', lambda e: s.clang(e['t'], g(e, 'v', .6), g(e, 'pitch', 1.), pan(e)))
        s.on('rubble', lambda e: s.rubble(e['t'], g(e, 'v', .6), g(e, 'dur', 1.6), pan(e))); s.on('passby', lambda e: s.passby(e['t'], g(e, 'v', .8), g(e, 'pan', .4), g(e, 'pitch', 1.))); s.on('steps', lambda e: s.steps(e['t'], int(g(e, 'n', 1)), g(e, 'rate', 2.), g(e, 'v', .5), pan(e), g(e, 'on', 'concrete')))
        s.on('whoosh', lambda e: s.place(whoosh(g(e, 'dur', .4)), e['t'], g(e, 'v', .5), pan(e), None)); s.on('pop', lambda e: s.place(click(1.4), e['t'], g(e, 'v', .5), pan(e), None)); s.on('hit', lambda e: s.place(thump(1., 60), e['t'], g(e, 'v', .9), pan(e), None, .3)); s.on('ding', lambda e: s.place(s._bell(1568, .9, .8), e['t'], g(e, 'v', .5), pan(e), None))
    def silent(s, *types):
        """these picture events are meant to have no sound: no warning for them"""
        for q in types: s.handlers.setdefault(q, lambda e: None)
    # ---- voice ----
    def voice(s):
        """the narrator's lines, polished, each at its time"""
        lines = []
        for L in s.TL['lines']:
            x, sr = sf.read(os.path.join(s.DIR, 'voice', L['id'] + '.wav'), dtype='float64')
            if x.ndim > 1: x = x.mean(1)
            x = resample_poly(x, SR, sr); x = hp(x, 85); x = biquad(x, 180, 1.5, .7, 'shelf'); x = biquad(x, 3200, 2., .9); x = biquad(x, 7200, -1.5, 2.)
            lines.append((L['t0'], compress(x / np.abs(x).max() * .9, thr=.32, ratio=2.2, att=.006, rel=.12)))
        pk = max(np.abs(x).max() for _, x in lines)
        for t0, x in lines: add(s.vo, x / pk * .9, t0)
    # ---- beds ----
    def bed(s, pat, mask=1., gain=.5, start=0., lowpass=None, pan=0.):
        """A recorded loop under the picture, faded by mask: a curve name from bl_events.json, a function of t, or a number."""
        x = s.loop_to(sample(pat)[int(start * SR):int((start + 40) * SR)], s.DUR + 1, 1.)[:s.N]
        if lowpass: x = lp(x, lowpass)
        k = s.curve(mask) if (isinstance(mask, str) or callable(mask)) else mask
        y = norm(x) * k * gain; s.bd[:len(y), 0] += y * (1 - max(0, pan)); s.bd[:len(y), 1] += y * (1 + min(0, pan))
    def amb(s, kind, mask=1., gain=.5, pan=0.):
        """Ambience written in code: wind, rain, sea, engine, fire, room. mask as in bed()."""
        n = s.N; w = s.rng.standard_normal(n); slow = lambda f: uniform_filter1d(np.interp(s.TS, np.arange(0, s.DUR + 2 / f, 1 / f), s.rng.random(len(np.arange(0, s.DUR + 2 / f, 1 / f)))), int(SR / f / 2))
        br = lp(w, 120) * 6
        if kind == 'wind': a = slow(.6); y = bp(w, 180, 700) * (.35 + a) + bp(w, 700, 1900) * .5 * a ** 2 + br * .3
        elif kind == 'rain': y = hp(lp(w, 9000), 1200) * .5 + bp(w, 300, 900) * .3 + bp((s.rng.random(n) > .9994) * w * 14, 1500, 6000)
        elif kind == 'sea': a = .5 + .5 * np.sin(2 * np.pi * s.TS / 7.3); y = lp(w, 900) * (.35 + a ** 2) + bp(w, 1500, 6000) * .3 * a ** 4 + br * .4
        elif kind == 'engine': f = 82 * (1 + .012 * (slow(1.5) - .5)); ph = 2 * np.pi * np.cumsum(f) / SR; y = sum(np.sin(ph * k + k) / k for k in (1, 2, 3, 5)) * .5 + bp(w, 90, 1400) * .8
        elif kind == 'fire': y = br * .9 + bp(w, 200, 1200) * .3 * (.5 + slow(3.)) + bp((s.rng.random(n) > .99985) * w * 40, 900, 7000)
        elif kind == 'room': y = br + lp(w, 300) * .3
        else: raise ValueError('ambience: wind rain sea engine fire room')
        k = s.curve(mask) if (isinstance(mask, str) or callable(mask)) else mask
        y = norm(y) * k * gain; s.bd[:, 0] += y * (1 - max(0, pan)); s.bd[:, 1] += y * (1 + min(0, pan))
    # ---- music ----
    def music(s, style='playful', energy=lambda t: 2, stops=(), bpm=None, key=0, hits=()):
        """energy(t): 0 silent, 1 light, 2 full, 3 big. stops: [(a, b)] hard silences (a beat before a reveal). hits: [(t, 'chord'|'boom')]."""
        STY[style](s, energy, bpm, key)
        for t, kind in hits:
            if kind == 'boom': add(s.mu, s._sub(1.4), t, 1.)
            else:
                for m in s._chord_tones(style, key): add(s.mu, s._bell(NOTE(m), 1.4, .5), t, 1.)
        for a, b in stops:
            i0, i1 = int(a * SR), int(b * SR); f = int(.04 * SR); s.mu[i0:i1] *= 0.; s.mu[max(0, i0 - f):i0] *= np.linspace(1, 0, min(f, i0))[:, None]
    def _chord_tones(s, style, key): return [k + key for k in ({'playful': [70, 74, 77, 82], 'wonder': [72, 76, 79, 84], 'tense': [62, 65, 69, 74]}[style])]
    def _bell(s, f, d=.8, v=1.):
        tt = t_(d); return (np.sin(2 * np.pi * f * tt) * env_exp(d, .5) + .4 * np.sin(2 * np.pi * 2.76 * f * tt) * env_exp(d, .12) + .2 * np.sin(2 * np.pi * 5.4 * f * tt) * env_exp(d, .04)) * np.minimum(1, tt / .002) * v
    def _sub(s, d=1.4, f0=46):
        tt = t_(d); f = f0 + 40 * np.exp(-tt * 9); return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(d, .45)
    # ---- the end ----
    def master(s, out='mix.wav', music_db=-11, fx_db=-8, bed_db=-19, music_peak=.23):
        """the last line of every mix.py: places the event sounds, sets the levels under the voice, writes mix.wav, names events without a sound"""
        last = {}; dumb = {}
        for e in sorted(s.EV + s.BL, key=lambda e: e['t']):
            typ = e.get('type'); h = s.handlers.get(typ); same = json.dumps({k: v for k, v in e.items() if k != 't'}, sort_keys=True)
            if same in last and e['t'] - last[same] < .02: continue                      # two shots that overlap both sent it
            last[same] = e['t']
            if h: h(e)
            elif typ: dumb.setdefault(typ, []).append(round(e['t'], 2))
        for typ, ts in dumb.items(): print('NO SOUND FOR "%s" at %s: add m.on(%r, ...), or m.silent(%r) if that is right' % (typ, ', '.join('%.2f' % q for q in ts[:6]) + (' ...' if len(ts) > 6 else ''), typ, typ))
        venv = uniform_filter1d(np.abs(s.vo).mean(1), int(.12 * SR)); gate = uniform_filter1d((venv > .02).astype(float), int(.25 * SR))
        duck = db(music_db) * gate + (1 - gate)
        if np.abs(s.mu).max() > 0: s.mu *= music_peak / np.abs(s.mu).max()
        FX = db(fx_db); fxd = db(-4) * gate + (1 - gate); BED = db(bed_db); bdd = db(-6) * gate + (1 - gate)
        mix = s.vo + s.mu * duck[:, None] + s.fx * FX * fxd[:, None] + s.bd * BED * bdd[:, None]
        for c in range(2): mix[:, c] = limit(mix[:, c], .95)
        under = (s.fx * FX * fxd[:, None] + s.bd * BED * bdd[:, None] + s.mu * duck[:, None]); w = int(.4 * SR); pw = lambda x: 20 * np.log10(np.sqrt(np.maximum(0, uniform_filter1d((x ** 2).mean(1), w))) + 1e-6); a, b = pw(s.vo), pw(under); bad = (gate > .6) & (b > a - 3); t = 0.; hot = []
        while t < s.DUR:
            i = int(t * SR); q = bad[i:i + SR // 4]
            if len(q) and q.mean() > .5 and (not hot or t - hot[-1] > 1.): hot.append(round(t, 1))
            t += .25
        if hot: print('AS LOUD AS THE VOICE at', ', '.join('%.1f' % q for q in hot), 's: turn those sounds down or move them between the words')
        if os.environ.get('LEVELS'):
            print('line   from    to   voice  music     fx    bed   (dB)')
            for i, a_, b_ in s.SHOTS: r_ = [20 * np.log10(np.sqrt((x[int(a_ * SR):int(b_ * SR)] ** 2).mean() + 1e-12)) for x in (s.vo, s.mu * duck[:, None], s.fx * FX * fxd[:, None], s.bd * BED * bdd[:, None])]; print('%-4s %6.2f %6.2f ' % (i, a_, b_) + ' '.join('%6s' % ('-' if q < -90 else '%.1f' % q) for q in r_))
        rms = lambda x: round(float(20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)), 1)
        print('bus rms dB  voice', rms(s.vo), ' music', rms(s.mu * duck[:, None]), ' fx', rms(s.fx * FX * fxd[:, None]), ' bed', rms(s.bd * BED * bdd[:, None]))
        sf.write(os.path.join(s.DIR, out), mix[:int(s.DUR * SR)].astype(np.float32), SR, subtype='PCM_24')
        print(out, round(s.DUR, 2), 's  peak', round(float(np.abs(mix).max()), 3))

# ---------------- music styles (original, written here) ----------------
def _marimba(f, d=.35, v=1.):
    tt = t_(d); x = np.sin(2 * np.pi * f * tt) * env_exp(d, .12) + .35 * np.sin(2 * np.pi * 4 * f * tt) * env_exp(d, .02) + .15 * np.sin(2 * np.pi * 10 * f * tt) * env_exp(d, .006)
    return x * np.minimum(1, tt / .002) * v
def _pizz(f, d=.3, v=1.):
    tt = t_(d); return (np.sin(2 * np.pi * f * tt) + .4 * np.sin(4 * np.pi * f * tt) * env_exp(d, .04)) * env_exp(d, .14) * np.minimum(1, tt / .004) * v
def _kick(v=1.):
    d = .3; tt = t_(d); f = 50 + 100 * np.exp(-tt * 35); return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(d, .1) * v
def _pad(fs, d, v=1., bright=1200):
    tt = t_(d); x = sum(np.sin(2 * np.pi * f * tt + i) + .5 * np.sin(2 * np.pi * f * 1.003 * tt) + .3 * np.sin(2 * np.pi * f * 2.001 * tt) for i, f in enumerate(fs))
    a = np.minimum(1, tt / .6) * np.minimum(1, (d - tt) / .8); return lp(x, bright) * a * v / len(fs)
def _felt(f, d=.9, v=1.):
    tt = t_(d); x = (np.sin(2 * np.pi * f * tt) + .25 * np.sin(4 * np.pi * f * tt) * env_exp(d, .3) + .08 * np.sin(6 * np.pi * f * tt) * env_exp(d, .1)) * env_exp(d, .45)
    return lp(x * np.minimum(1, tt / .006), 2400) * v

def _playful(s, energy, bpm, key):
    B = 60 / (bpm or 124); Q = B / 4
    CH = [(46, [70, 74, 77, 82]), (41, [69, 72, 77, 81]), (43, [70, 74, 79, 82]), (39, [70, 75, 79, 82])]
    MEL = [0, 2, 1, 3, 2, 0, 3, 1]; k = mi = 0
    brush = lambda v: lp(hp(s.nz(.12), 2500), 9000) * env_exp(.12, .04) * v
    snare = lambda v: (bp(s.nz(.18), 1500, 6000) * env_exp(.18, .05) + .3 * np.sin(2 * np.pi * 190 * t_(.18)) * env_exp(.18, .03)) * v
    while k * Q < s.DUR - .05:
        t = k * Q; bar = k // 16; root, tones = CH[bar % 4]; root += key; e = energy(t); s16 = k % 16
        if e >= 1 and s16 in (0, 3, 6, 8, 10, 12, 14): add(s.mu, _marimba(NOTE(tones[MEL[mi % 8]] + key + (0 if e < 3 else 12)), .3, .55 if s16 in (0, 8) else .38), t, 1, .3 * (1 if mi % 2 else -1)); mi += 1
        if e >= 1 and s16 in (0, 8): add(s.mu, _pizz(NOTE(root), .35, .8), t, 1)
        if e >= 2:
            if s16 in (4, 12): add(s.mu, _pizz(NOTE(root + 7), .25, .6), t, 1)
            if k % 2 == 0: add(s.mu, brush(.3 if s16 % 4 else .45), t, 1, .25)
        if e >= 3:
            if s16 in (0, 7, 10): add(s.mu, _kick(.9), t, 1)
            if s16 in (4, 12): add(s.mu, snare(.45), t, 1)
        k += 1

def _wonder(s, energy, bpm, key):
    """C major / A minor, 92 BPM: soft pad chords, a felt-piano pulse, celesta-like bell melody on top at energy 2+."""
    B = 60 / (bpm or 92); bar = 4 * B
    CH = [[48, 55, 64, 67], [45, 52, 60, 64], [41, 48, 57, 65], [43, 50, 59, 62]]       # C, Am, F, G
    MEL = [76, 79, 81, 79, 76, 74, 72, 74]; i = 0
    nb = int(s.DUR / bar) + 1
    for b_ in range(nb):
        t0 = b_ * bar; ch = [m + key for m in CH[b_ % 4]]; e = energy(t0 + .01)
        if e >= 1: add(s.mu, _pad([NOTE(m) for m in ch[1:]], bar + .9, .5), t0, 1)
        for q in range(8):
            t = t0 + q * B / 2; e = energy(t)
            if e >= 1 and q % 2 == 0: add(s.mu, _felt(NOTE(ch[0] + 12), .8, .5), t, 1, -.2)
            if e >= 2 and q in (1, 3, 5, 6): add(s.mu, _felt(NOTE(ch[1 + q % 3] + 12), .6, .32), t, 1, .2)
            if e >= 2 and q in (0, 3, 6): add(s.mu, s._bell(NOTE(MEL[i % 8] + key + 12), .9, .28), t, 1, .35 * (1 if i % 2 else -1)); i += 1
            if e >= 3 and q in (0, 4): add(s.mu, _kick(.5), t, 1)

def _tense(s, energy, bpm, key):
    """D minor, 100 BPM: a low pulsing bass, a clock tick, a dark pad; big sub hits at energy 3."""
    B = 60 / (bpm or 100); Q = B / 4; k = 0
    CH = [[38, 50, 53, 57], [34, 46, 50, 53], [36, 48, 52, 55], [33, 45, 49, 52]]          # Dm, Bb, C, A
    tick = lambda v: bp(s.nz(.03), 3000, 9000) * env_exp(.03, .006) * v
    nb = int(s.DUR / (16 * Q)) + 1
    for b_ in range(nb):
        t0 = b_ * 16 * Q; ch = [m + key for m in CH[b_ % 4]]
        if energy(t0 + .01) >= 1: add(s.mu, _pad([NOTE(m) for m in ch[1:]], 16 * Q + .8, .45, 900), t0, 1)
    while k * Q < s.DUR - .05:
        t = k * Q; e = energy(t); s16 = k % 16; ch = [m + key for m in CH[(k // 16) % 4]]
        if e >= 1 and s16 % 4 == 0: add(s.mu, tick(.35 if s16 else .5), t, 1, .3)
        if e >= 2 and s16 % 2 == 0: add(s.mu, lp(_pizz(NOTE(ch[0]), .22, .9), 900), t, 1)
        if e >= 3 and s16 == 0: add(s.mu, s._sub(1.2) * .8, t, 1)
        k += 1

STY = dict(playful=_playful, wonder=_wonder, tense=_tense)
