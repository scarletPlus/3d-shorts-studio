"""Sound helpers for mix.py files: load recorded CC0 samples (wav/ogg/mp3/flac) next to the code-made ones.
    import sys; sys.path.insert(0, KIT); from audio import sample, find
    add(fx, sample('impacts/impactMetal_heavy_000.ogg'), t, .3)
Samples live in <repo>/assets/sfx/."""
import os, glob, hashlib, numpy as np, soundfile as sf
from scipy.signal import resample_poly

SR = 48000
_here = os.path.dirname(os.path.abspath(__file__))
# this kit's sounds, then the channel's master kit (a video's copy lives in <video>/kit; the master is <channel>/kit). Python reads files directly, so sounds need no copying.
ROOTS = [r for r in dict.fromkeys([os.path.join(_here, 'assets', 'sfx'), os.path.join(_here, '..', '..', 'assets', 'sfx')]) if os.path.isdir(r)]
_cache = {}
CACHE = os.path.join(_here, '..', '..', 'data', 'audio-cache')   # decoded long recordings (safe to delete)

def find(pattern):
    """All sample paths under assets/sfx matching a glob pattern (e.g. 'kenney-impact/*Metal*heavy*')."""
    out = []
    for r in ROOTS: out += sorted(p for p in glob.glob(os.path.join(r, pattern), recursive=True) if os.path.isfile(p))
    return out

def sample(name, gain=1.0, trim_db=-50, pitch=1.0):
    """Mono float64 at 48 kHz, peak-normalised, leading silence trimmed. name: path under assets/sfx, or a glob (first match)."""
    key = (name, pitch)
    if key not in _cache:
        p = name if os.path.isabs(name) else (find(name) or [None])[0]
        if not p or not os.path.exists(p): raise FileNotFoundError(name)
        # long recordings are decoded once and kept as .npy
        st = os.stat(p); h = hashlib.sha1(f'{os.path.abspath(p)}|{st.st_size}|{st.st_mtime}|{pitch}|{trim_db}'.encode()).hexdigest()[:16]
        cp = os.path.join(CACHE, h + '.npy')
        if os.path.exists(cp): _cache[key] = np.load(cp).astype(np.float64)
        else:
            x, sr = sf.read(p, dtype='float64', always_2d=True); x = x.mean(1)
            sr_eff = int(round(sr * pitch))                  # pitch shift by resampling (also changes length)
            if sr_eff != SR: x = resample_poly(x, SR, sr_eff)
            th = np.abs(x).max() * 10 ** (trim_db / 20); i = int(np.argmax(np.abs(x) > th)); x = x[i:]
            _cache[key] = x / max(1e-9, np.abs(x).max())
            if len(x) > SR * 4:
                os.makedirs(CACHE, exist_ok=True); tmp = cp + f'.{os.getpid()}.tmp.npy'; np.save(tmp, _cache[key].astype(np.float32)); os.replace(tmp, cp)   # atomic: several mixes may run at once
    return _cache[key] * gain
