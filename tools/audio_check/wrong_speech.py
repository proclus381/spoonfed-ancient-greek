"""wrong_speech.py MANIFEST [MANIFEST ...] [--list OUT.tsv]: clips that say the wrong thing.

ai33 sometimes returns a clip of a Modern Greek proverb («Το ταξίδι των χιλίων μιλίων αρχίζει με ένα βήμα») instead of
the sentence it was sent, or in front of it: 60 of 16,335 clips (found by the user, 2026-12-10).  The file looks normal,
so the kit's "check" cannot see it.  This compares the sound of every clip (MFCC sequences, dynamic time warping) with
two such clips, whose MFCCs are in wrong_speech_ref.npz.  The wrong clips score 0.28 or less (all but one 0.22 or less).
Ordinary clips as long as the proverb score 0.30 and more; a clip under 2 seconds once scored 0.29 (checked: ordinary).
Only this proverb is looked for: no other wrong phrase was found in more than one clip.

--list writes the wrong clips in the manifest's own form, so that one file serves as manifest and as redo list:
    python3 audio_kit/generate.py all --manifest OUT.tsv --redo-list OUT.tsv
Run this check after every batch of clips: a clip made again can come back wrong.  Measurements are kept in work/tmp/audiocheck/wrong_speech/ (changed clips only).
The clips are read from audio_kit/audio (or the folder in ATH_AUDIO), through ffmpeg.  Needs numpy.  Spends nothing."""
import os
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(TOOLS))
AUDIO = os.environ.get('ATH_AUDIO') or os.path.join(ROOT, 'audio_kit', 'audio')
CACHE = os.path.join(ROOT, 'work', 'tmp', 'audiocheck', 'wrong_speech')
WRONG, NEAR = 0.285, 0.30        # wrong below the first; worth a listen below the second
SHORT = 0.25                     # clips shorter than the proverb score lower by chance: wrong only below this
SR, N, HOP, NM = 16000, 400, 320, 26


def filters():
    mel = np.linspace(2595 * np.log10(1 + 80 / 700.), 2595 * np.log10(1 + 7600 / 700.), NM + 2)
    p = np.floor((N + 1) * 700 * (10 ** (mel / 2595.) - 1) / SR).astype(int)
    fb = np.zeros((NM, N // 2 + 1), np.float32)
    for i in range(NM):
        a, b, c = p[i:i + 3]; b = max(b, a + 1); c = max(c, b + 1)
        fb[i, a:b] = (np.arange(a, b) - a) / (b - a); fb[i, b:c] = (c - np.arange(b, c)) / (c - b)
    return fb


FB = filters()
DCT = np.cos(np.pi / NM * (np.arange(NM) + .5)[None, :] * np.arange(1, 14)[:, None]).astype(np.float32)
WIN = np.hamming(N).astype(np.float32)


def mfcc(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True).stdout
    x = np.frombuffer(raw[:len(raw) // 2 * 2], dtype='<i2').astype(np.float32) / 32768
    if len(x) < N * 4:
        return np.zeros((0, 13), np.float16)
    idx = np.arange(N)[None, :] + HOP * np.arange(1 + (len(x) - N) // HOP)[:, None]
    P = np.abs(np.fft.rfft(x[idx] * WIN, axis=1)) ** 2
    e = 10 * np.log10(P.sum(1) + 1e-9); on = np.where(e > e.max() - 35)[0]
    return (np.log(P[on[0]:on[-1] + 1] @ FB.T + 1e-7) @ DCT.T).astype(np.float32)


def even(c):
    return (c - c.mean(0)) / (c.std(0) + 1e-6)


def unit(x):
    x = x.astype(np.float32); return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-6)


def within(a, b):
    """how well a fits somewhere inside b: mean cosine distance along the best warping path"""
    C = 1 - unit(a) @ unit(b).T; n, m = C.shape
    D = np.full((n + 1, m + 1), np.inf); D[0, :] = 0
    for k in range(2, n + m + 1):
        i = np.arange(max(1, k - m), min(n, k - 1) + 1); j = k - i; c = C[i - 1, j - 1]
        D[i, j] = np.minimum(np.minimum(D[i - 1, j], D[i, j - 1]) + c, D[i - 1, j - 1] + 2 * c)
    return float(D[n, 1:].min() / (n + min(n, m)))


def score(fn):
    path = os.path.join(AUDIO, fn); keep = os.path.join(CACHE, fn[:-4] + '.npy')
    if not os.path.exists(path):
        return fn, None
    if os.path.exists(keep) and os.path.getmtime(keep) > os.path.getmtime(path):
        c = np.load(keep)
    else:
        c = mfcc(path)
        np.save(keep, c)
    if len(c) < 50:                         # the proverb takes 128 frames (2.6 s); under 50 a match means nothing
        return fn, 9.0
    s = 9.0
    for t in REF:
        n = len(t)
        s = min(s, within(t, even(c)) if len(c) >= .8 * n else within(even(c), t))
        if len(c) > 1.2 * n:                # a longer clip: its beginning and its end, each measured by itself
            w = int(1.1 * n)
            s = min(s, within(t, even(c[:w])), within(t, even(c[-w:])))
    if len(c) < .8 * len(REF[0]) and s >= SHORT:
        s = max(s, WRONG)                   # a short clip: at most "worth a listen"
    return fn, s


z = np.load(os.path.join(TOOLS, 'wrong_speech_ref.npz')); REF = [z[k] for k in z.files]

if __name__ == '__main__':
    args = sys.argv[1:]; out = None
    if '--list' in args:
        i = args.index('--list'); out = args[i + 1]; del args[i:i + 2]
    os.makedirs(CACHE, exist_ok=True)
    text, where = {}, {}
    for p in args:
        for l in open(p, encoding='utf-8'):
            if l.strip():
                fn, t = l.rstrip('\n').split('\t')[:2]; text.setdefault(fn, t); where.setdefault(fn, p)
    with ProcessPoolExecutor(6) as ex:
        R = list(ex.map(score, sorted(text), chunksize=32))
    wrong = sorted(((s, f) for f, s in R if s is not None and s < WRONG), key=lambda r: (where[r[1]], r[0]))
    near = sorted((s, f) for f, s in R if s is not None and WRONG <= s < NEAR)
    print('%d clips named, %d not made yet, %d wrong, %d doubtful' % (len(R), sum(s is None for _, s in R), len(wrong), len(near)))
    for s, f in wrong:
        print('  wrong %.2f  %s  %s  %s' % (s, os.path.relpath(where[f], ROOT) if os.path.isabs(where[f]) else where[f], f, text[f]))
    for s, f in near:
        print('  doubtful %.2f  %s  %s  %s' % (s, where[f], f, text[f]))
    if out:
        with open(out, 'w', encoding='utf-8') as fo:
            for s, f in wrong:
                fo.write('%s\t%s\n' % (f, text[f]))
        print('list:', out)
