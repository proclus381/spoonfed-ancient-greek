"""Is a lemma known to the core, and where does it first occur in the books?
usage: .venv/bin/python -I work/endvocab/known.py ALL_RAW.txt ALL_PAGES.json LEMMA [LEMMA ...]
Prints lemma, core status, first chapter/section/page in the books (accent-insensitive stem search: a guide)."""
import os, pickle, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'phase1'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402
import booktext  # noqa: E402
raw, pages = sys.argv[1:3]
known_items = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
CORE = {x[2:] for x in known_items if x.startswith('L:')} | set(K.FREE_LEMMAS)
CHUNK = [x[2:] for x in known_items if x.startswith('C:')]
B = booktext.Book(raw, pages)
_KN = {}


def core_word(tok):
    """a book token the core already reads as one of its words (ὁπλίτας, ἄλλος), or a name"""
    if tok not in _KN:
        _KN[tok] = tok[:1].isupper() or bool({a[0] for a in (K.analyses(K.nfc(tok)) or [])} & CORE)
    return _KN[tok]
END = r'(ομαι|ουμαι|ω|μι|οσ|ον|η|α|ησ|ασ|ευσ|ισ|υσ|ων|ουσ|ε|ι|ν)$'
for lem in sys.argv[3:]:
    lem = K.nfc(lem)
    st = 'CORE' if lem in CORE else ''
    al = {a[0] for a in (K.analyses(lem) or [])} & CORE
    if not st and al:
        st = 'form of ' + ','.join(sorted(al))
    ch = [c for c in CHUNK if K.bare(lem) in K.bare(c).split()]
    if not st and ch:
        st = 'only in ' + ' / '.join(ch[:3])
    b = booktext.bare(lem)
    stem = re.sub(END, '', b) if len(b) > 4 else b
    keys = [('pre', stem)] if len(stem) >= 3 else [('eq', b)]
    first = {}
    for p in B.order:
        m = B.meta[p]
        if m['sec'] in ('L',):
            continue
        i = next((j for j, (bt, t) in enumerate(B.toks[p]) if (bt.startswith(keys[0][1]) and len(bt) <= len(keys[0][1]) + 6
                                                              if keys[0][0] == 'pre' else bt == keys[0][1])
                  and not core_word(t)), None)
        if i is not None:
            k = m['sec'] if m['sec'] in 'RX' else 'other'
            if k not in first:
                first[k] = 'ch%s %s p%s %s' % (m['ch'], m['sec'], m['book'], B.toks[p][i][1])
            if 'R' in first:
                break
    print('%-14s %-28s R: %-32s X: %-28s %s' % (lem, st or 'NEW', first.get('R', '-'), first.get('X', '-'), first.get('other', '')))
