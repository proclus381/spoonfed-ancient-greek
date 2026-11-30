"""First use of each word in the books, by hand-given stems (work/endvocab/stems.tsv: lemma TAB stems; '=x' exact).
usage: .venv/bin/python -I work/endvocab/place.py ALL_RAW.txt ALL_PAGES.json STEMS.tsv
Tokens the core already reads as one of its own words, and names, are skipped. Output stays on screen."""
import os, pickle, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'phase1'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402
import booktext  # noqa: E402
B = booktext.Book(sys.argv[1], sys.argv[2])
known_items = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
CORE = {x[2:] for x in known_items if x.startswith('L:')} | set(K.FREE_LEMMAS)
_KN = {}
def core_word(tok):
    if tok not in _KN:
        _KN[tok] = tok[:1].isupper() or bool({a[0] for a in (K.analyses(K.nfc(tok)) or [])} & CORE)
    return _KN[tok]
for line in open(sys.argv[3], encoding='utf-8'):
    lem, st = line.rstrip('\n').split('\t')
    keys = [s for s in st.split(',') if s]
    def hit(b):
        return any((b == k[1:]) if k.startswith('=') else (b.startswith(k) and len(b) <= len(k) + 7) for k in keys)
    first, n_r = {}, 0
    for p in B.order:
        m = B.meta[p]
        if m['sec'] == 'L':
            continue
        toks = B.toks[p]
        for j, (b, t) in enumerate(toks):
            if hit(b) and not core_word(t):
                k = 'R' if m['sec'] == 'R' else ('X' if m['sec'] == 'X' else 'o')
                if k == 'R':
                    n_r += 1
                if k not in first:
                    first[k] = 'ch%s p%s %s' % (m['ch'], m['book'], t)
                break
    print('%-13s R: %-30s X: %-26s other: %-24s reading pages: %d' % (lem, first.get('R', '-'), first.get('X', '-'), first.get('o', '-'), n_r))
