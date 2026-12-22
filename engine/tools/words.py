"""Word times for captions that always show the SCRIPT's words (never Whisper's guesses).
    node studio.mjs voice <slug> runs this       (writes <video_dir>/voice/words.json)
Whisper (CPU) times each voice line; the script's words are aligned to Whisper's by spoken form (numbers expanded),
words Whisper got wrong take their time from the span between their matched neighbours.
A line may carry "cap": the caption text, where [spoken words|Shown] shows a group as one token, e.g.
  "at [thirty-seven thousand|37,000] feet"  ->  caption token "37,000" timed from "thirty" to "thousand".
Without "cap" the caption is the line's "text"."""
import sys, os, re, json, difflib
from faster_whisper import WhisperModel

V = os.path.abspath(sys.argv[1]); IDS = sys.argv[2:]
lines = json.load(open(os.path.join(V, 'lines.json'), encoding='utf-8'))
WP = os.path.join(V, 'voice', 'words.json')
out = json.load(open(WP, encoding='utf-8')) if os.path.exists(WP) and IDS else {}

ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'x x twenty thirty forty fifty sixty seventy eighty ninety'.split()
def say(n):
    if n < 20: return [ONES[n]]
    if n < 100: return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000: return [ONES[n // 100], 'hundred'] + (['and'] + say(n % 100) if n % 100 else [])
    if n < 10 ** 6: return say(n // 1000) + ['thousand'] + (say(n % 1000) if n % 1000 else [])
    return say(n // 10 ** 6) + ['million'] + (say(n % 10 ** 6) if n % 10 ** 6 else [])
ORD = {'first': 'one', 'second': 'two', 'third': 'three', 'fourth': 'four', 'fifth': 'five', 'eighth': 'eight', 'ninth': 'nine', 'twelfth': 'twelve'}
def norm(word):
    """spoken-form sub-tokens of one written word ("37,000" -> thirty seven thousand, "1982" -> nineteen eighty two, "24th" -> twenty four)"""
    w = word.lower().replace('’', "'")
    m = re.fullmatch(r"[^\w]*(\d[\d,]*)(st|nd|rd|th)?[^\w]*", w)
    if m:
        d = m.group(1).replace(',', ''); n = int(d)
        if len(d) == 4 and 1100 <= n <= 2099 and ',' not in m.group(1): return say(n // 100) + (say(n % 100) if n % 100 else ['hundred'])
        return say(n)
    toks = [t for t in re.split(r"[^a-z0-9']+", w) if t]
    res = []
    for t in toks:
        t = t.strip("'")
        if t.endswith('th') and t[:-2] in ONES + TENS: t = t[:-2]
        if t.endswith('ieth') and t[:-4] + 'y' in TENS: t = t[:-4] + 'y'
        t = ORD.get(t, t)
        if t: res.append(t)
    return res

def caption_tokens(L):
    """[(shown, [spoken sub-tokens])] from "cap" (with [spoken|Shown] groups) or "text"."""
    cap = L.get('cap', L['text']); res = []
    for m in re.finditer(r"\[([^|\]]+)\|([^\]]+)\]|(\S+)", cap):
        if m.group(3): res.append((m.group(3), norm(m.group(3))))
        else:
            sub = [t for w in m.group(1).split() for t in norm(w)]
            # punctuation written after a group belongs to it: "[two hundred and sixty|260]" stays one token
            res.append((m.group(2), sub))
    return res

HP = os.path.join(V, 'voice', 'heard.json'); SCORE = json.load(open(HP)) if IDS and os.path.exists(HP) else {}
model = WhisperModel(os.environ.get('WHISPER_MODEL', 'small.en'), device='cpu', compute_type='int8')
dur = json.load(open(os.path.join(V, 'voice', 'dur.json')))
for L in lines:
    if IDS and L['id'] not in IDS: continue
    toks = caption_tokens(L); A = [t for _, sub in toks for t in sub]
    best = None
    # the script as a prompt helps names ("Galunggung") but can make Whisper skip or invent words: retry without it when the match is weak
    for prompt in (re.sub(r"\[([^|\]]+)\|[^\]]+\]", r"\1", L['text']), None):
        segs, _ = model.transcribe(os.path.join(V, 'voice', L['id'] + '.wav'), word_timestamps=True, beam_size=5, initial_prompt=prompt)
        B, BT = [], []                           # whisper sub-tokens + their times (a word's span split evenly)
        for w in (w for s in segs for w in s.words):
            st = norm(w.word); n = max(1, len(st))
            for k, t in enumerate(st): B.append(t); BT.append((w.start + (w.end - w.start) * k / n, w.start + (w.end - w.start) * (k + 1) / n))
        sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
        score = sum(sz for _, _, sz in sm.get_matching_blocks()) / max(1, len(A))
        if best is None or score > best[0]: best = (score, B, BT, sm)
        if score >= .8: break
    _, B, BT, sm = best
    AT = [None] * len(A)
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == 'equal':
            for k in range(a1 - a0): AT[a0 + k] = BT[b0 + k]
        elif op == 'replace':                # spread the heard span over the script words by length
            t0, t1 = BT[b0][0], BT[b1 - 1][1]; lens = [len(A[k]) + 1 for k in range(a0, a1)]; tot = sum(lens); acc = 0
            for k in range(a0, a1):
                AT[k] = (t0 + (t1 - t0) * acc / tot, t0 + (t1 - t0) * (acc + lens[k - a0]) / tot); acc += lens[k - a0]
    # words Whisper skipped: share the gap between the neighbours
    k = 0; D = dur[L['id']]
    while k < len(A):
        if AT[k] is None:
            j = k
            while j < len(A) and AT[j] is None: j += 1
            t0 = AT[k - 1][1] if k else 0.; t1 = AT[j][0] if j < len(A) else D; n = j - k
            for q in range(n): AT[k + q] = (t0 + (t1 - t0) * q / n, t0 + (t1 - t0) * (q + 1) / n)
            k = j
        else: k += 1
    res, i = [], 0
    for shown, sub in toks:
        n = len(sub)
        if n == 0: res.append([shown, res[-1][2] if res else 0., res[-1][2] if res else 0.]); continue
        res.append([shown, round(AT[i][0], 3), round(AT[i + n - 1][1], 3)]); i += n
    out[L['id']] = res
    ok = sum(sz for _, _, sz in sm.get_matching_blocks()) / max(1, len(A))
    SCORE[L['id']] = round(ok, 2)
    if ok < .8: print('     heard:', ' '.join(B))
    print('%-4s %3d%% %s' % (L['id'], round(ok * 100), ' '.join('%s@%.2f' % (s, a) for s, a, b in res)), flush=True)
json.dump(out, open(WP, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
json.dump(SCORE, open(os.path.join(V, 'voice', 'heard.json'), 'w'), indent=0)
print('words ->', WP)
bad = [i for i, k in SCORE.items() if k < .8]
print('CHECK these lines by ear or re-voice them: ' + ', '.join(bad) if bad else 'every line was heard as written')
