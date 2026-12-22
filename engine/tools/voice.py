"""Voice a video:  node studio.mjs voice <slug> [line id ...]     (with ids: only those lines are voiced again)
lines.json -> voice/raw/<id>.wav -> a little faster, long pauses shortened -> voice/<id>.wav + voice/dur.json. words.py then times every word.
VOICE_ENGINE=kokoro      free, on this computer (Kokoro, Apache 2.0). VOICE_ID e.g. am_michael, af_heart, bm_george.
VOICE_ENGINE=elevenlabs  the owner's own ElevenLabs key (ELEVENLABS_API_KEY). VOICE_ID = an ElevenLabs voice id.
A line may carry its own "voice", "settings" (ElevenLabs JSON) and "tempo", e.g. for a second character."""
import sys, os, json, subprocess, urllib.request, urllib.error
import numpy as np, soundfile as sf

FILM = os.path.abspath(sys.argv[1]); IDS = sys.argv[2:]
ENGINE = os.environ.get('VOICE_ENGINE', 'kokoro'); VOICE = os.environ.get('VOICE_ID') or ('am_michael' if ENGINE == 'kokoro' else 'TX3LPaxmHKxFdv7VOQHJ')
SET = {"stability": .42, "similarity_boost": .8, "style": .25, "use_speaker_boost": True, "speed": 1.05}
TEMPO = float(os.environ.get('VOICE_TEMPO') or (1.12 if ENGINE == 'kokoro' else 1.07))

def tighten(path, keep=.12, longest=.25, edge=.03, thr_db=-28.):
    """shorten pauses inside a voice line (pace v2). 10 ms RMS frames; silence = below thr_db relative to the line's peak frame."""
    x, sr = sf.read(path); mono = x if x.ndim == 1 else x.mean(1)
    hop = int(sr * .01); n = len(mono) // hop
    rms = np.sqrt(np.array([np.mean(mono[i * hop:(i + 1) * hop] ** 2) for i in range(n)]) + 1e-12)
    db = 20 * np.log10(rms / rms.max()); loud = db > thr_db
    idx = np.where(loud)[0]
    if not len(idx): return
    a, b = max(0, idx[0] * hop - int(edge * sr)), min(len(mono), (idx[-1] + 1) * hop + int(edge * sr))
    out, i, fade = [], idx[0], int(.008 * sr)
    seg_start = a
    k = idx[0]
    while k <= idx[-1]:
        if not loud[k]:
            j = k
            while j <= idx[-1] and not loud[j]: j += 1
            if (j - k) * .01 > longest:
                cut0 = k * hop + int(keep / 2 * sr); cut1 = j * hop - int(keep / 2 * sr)
                out.append(mono[seg_start:cut0].copy()); seg_start = cut1
            k = j
        else: k += 1
    out.append(mono[seg_start:b].copy())
    for q in range(1, len(out)):          # short crossfade at every join
        f = min(fade, len(out[q - 1]), len(out[q]))
        if f > 1:
            r = np.linspace(0, 1, f); out[q - 1][-f:] *= 1 - r; out[q][:f] *= r
    y = np.concatenate(out); y[:fade] *= np.linspace(0, 1, fade); y[-fade:] *= np.linspace(1, 0, fade)
    sf.write(path, y, sr)

lines = json.load(open(os.path.join(FILM, 'lines.json'), encoding='utf-8'))
raw = os.path.join(FILM, 'voice', 'raw'); os.makedirs(raw, exist_ok=True)
todo = [l for l in lines if l['id'] in IDS or not (IDS or 0)]
print('voice: %s, %d lines, %d characters' % (ENGINE, len(todo), sum(len(l['text']) for l in todo)))

if ENGINE == 'kokoro':
    from kokoro_onnx import Kokoro
    M = os.environ['KOKORO_DIR']; k = Kokoro(os.path.join(M, 'kokoro-v1.0.onnx'), os.path.join(M, 'voices-v1.0.bin')); have = k.get_voices()
    for l in todo:
        v = l.get('voice', VOICE)
        if v not in have: sys.exit("no Kokoro voice '%s'. Available: %s" % (v, ', '.join(have)))
        a, sr = k.create(l['text'], voice=v, speed=1.0, lang='en-gb' if v[0] == 'b' else 'en-us'); sf.write(os.path.join(raw, l['id'] + '.wav'), a, sr)
else:
    key = os.environ.get('ELEVENLABS_API_KEY')
    if not key: sys.exit('no ElevenLabs key: add it in the app (Setup, step 5), or switch the voice back to the free one')
    for l in todo:
        st = l.get('settings', SET); st = json.loads(st) if isinstance(st, str) else st
        rq = urllib.request.Request('https://api.elevenlabs.io/v1/text-to-speech/%s?output_format=pcm_24000' % l.get('voice', VOICE), method='POST',
            headers={'xi-api-key': key, 'Content-Type': 'application/json'}, data=json.dumps(dict(text=l['text'], model_id=os.environ.get('ELEVENLABS_MODEL', 'eleven_multilingual_v2'), voice_settings=st)).encode())
        try: pcm = urllib.request.urlopen(rq, timeout=120).read()
        except urllib.error.HTTPError as e: sys.exit('ElevenLabs refused line %s: %s %s' % (l['id'], e.code, e.read()[:300].decode('utf-8', 'replace')))
        sf.write(os.path.join(raw, l['id'] + '.wav'), np.frombuffer(pcm, '<i2').astype(np.float32) / 32768, 24000)

dur = {}
for l in lines:
    src, dst = os.path.join(raw, l['id'] + '.wav'), os.path.join(FILM, 'voice', l['id'] + '.wav')
    if not os.path.exists(src): sys.exit('line %s has no voice yet: run the voice step without line ids first' % l['id'])
    if l in todo or not os.path.exists(dst):
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-af', 'atempo=%.3f' % l.get('tempo', TEMPO), '-ar', '24000', '-ac', '1', dst], check=True); tighten(dst)
    d = sf.info(dst); dur[l['id']] = round(d.frames / d.samplerate, 3)
json.dump(dur, open(os.path.join(FILM, 'voice', 'dur.json'), 'w'), indent=1)
print('spoken: %.1f s, about %d words a minute' % (sum(dur.values()), sum(len(l['text'].split()) for l in lines) / sum(dur.values()) * 60))
