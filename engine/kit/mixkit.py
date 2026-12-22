"""The mix, shared by every video. A video's mix.py becomes a few lines:

    import sys; sys.path.insert(0, KIT)      # the template sets KIT = <repo>/engine/kit
    from mixkit import Mix
    m = Mix(__file__)
    m.voice()                                                   # voice/<id>.wav, polished, at each line's time
    m.music('wonder', energy=lambda t: 0 if t < m.word('02', 'So') else 2, stops=[(a, b)])   # original music, see STYLES
    m.amb('wind', 'snow', gain=.5)                              # code-made ambience (wind rain sea engine fire room) that follows a 0..1 curve from bl_events.json, or a function of time
    m.bed('freesound-storm/*', 1., gain=.4)                     # the same with a recording from assets/sfx/
    m.on('dig', lambda e: m.fx_at(m.rec(m.KN('footstep_snow_002'), d=.6), e['t'], .7))    # sounds for the picture's events (KN = a Kenney sound, FS = Freesound)
    m.master()                                                  # ducking, levels, limiter -> mix.wav (the build brings it to -14 LUFS)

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
        s.WD = {L['id']: L['words'] for L in s.TL['lines']}; s.TS = np.arange(s.N) / SR; s.handlers = {}
    # ---- time ----
    def word(s, lid, w, n=0):
        hits = [x[1] for x in s.WD[lid] if _n(x[0]) == _n(w)]
        return hits[n] if len(hits) > n else s.S[lid]
    def curve(s, name, smooth=.15):
        if callable(name): c = np.array([name(t) for t in s.TS[::480]], float); c = np.interp(s.TS, s.TS[::480], c)
        else: c = np.interp(s.TS, np.arange(len(s.CV[name])) / s.CV['fps'], np.array(s.CV[name], float))
        return uniform_filter1d(c, max(1, int(smooth * SR))) if smooth else c
    # ---- sounds ----
    def nz(s, d): return s.rng.standard_normal(len(t_(d)))
    @staticmethod
    def fade(x, a=.01, b=.05):
        n = len(x); ia, ib = min(n, int(a * SR)), min(n, int(b * SR))
        if ia: x[:ia] *= np.linspace(0, 1, ia)
        if ib: x[-ib:] *= np.linspace(1, 0, ib)
        return x
    def FS(s, pat): return find('freesound-*/*' + pat + '*')[0]
    def KN(s, pat): return find('kenney-*/**/*' + pat + '*')[0]
    def rec(s, path, d=None, start=0., pitch=1.):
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
    def fx_at(s, x, t, g=1., pan=0.): add(s.fx, x, t, g, pan)
    def on(s, typ, fn): s.handlers[typ] = fn
    # ---- voice ----
    def voice(s):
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
        for e in sorted(s.EV + s.BL, key=lambda e: e['t']):
            h = s.handlers.get(e.get('type'))
            if h: h(e)
        venv = uniform_filter1d(np.abs(s.vo).mean(1), int(.12 * SR)); gate = uniform_filter1d((venv > .02).astype(float), int(.25 * SR))
        duck = db(music_db) * gate + (1 - gate)
        if np.abs(s.mu).max() > 0: s.mu *= music_peak / np.abs(s.mu).max()
        FX = db(fx_db); fxd = db(-4) * gate + (1 - gate); BED = db(bed_db); bdd = db(-6) * gate + (1 - gate)
        mix = s.vo + s.mu * duck[:, None] + s.fx * FX * fxd[:, None] + s.bd * BED * bdd[:, None]
        for c in range(2): mix[:, c] = limit(mix[:, c], .95)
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
