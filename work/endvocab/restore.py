"""Athenaze II OCR often drops or garbles an entry's first letter (κπλέω, ιισθός): restore it against LSJ.
usage: .venv/bin/python -I work/endvocab/restore.py ENDVOCAB.tsv LSJ_JSON
Prints restored headwords the core does not know."""
import csv, json, os, pickle, sys, unicodedata as ud
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402
def clean(t):
    t = ud.normalize('NFD', t).replace('̄', '').replace('̆', '')
    return ud.normalize('NFC', t)
lsj = {clean(k) for k in json.load(open(sys.argv[2], encoding='utf-8'))}
known_items = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
CORE = {x[2:] for x in known_items if x.startswith('L:')} | set(K.FREE_LEMMAS)
CB = {K.bare(l) for l in CORE}
def known(w):
    return w in CORE or K.bare(w) in CB or bool({a[0] for a in (K.analyses(w) or [])} & CORE)
ADD = ['ἐ', 'ἀ', 'ἡ', 'ἠ', 'ὀ', 'ὁ', 'ἰ', 'ὑ', 'ἱ', 'ἔ', 'ἄ', 'ἤ', 'ὄ', 'ἴ', 'ὕ', 'ἕ', 'ἅ', 'ἥ', 'ὅ', 'μ', 'ν', 'π', 'τ', 'σ', 'κ', 'λ', 'δ', 'γ', 'β', 'φ', 'θ', 'χ']
rows = csv.DictReader(open(sys.argv[1], encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)
seen = set()
for r in rows:
    w = r['headword']
    if r['lsj'] == '1' or r['starts_entry'] != '1' or 'II' not in r['books']:
        continue
    cands = [a + w for a in ADD] + [a + w[1:] for a in ADD] + [w[1:]]
    hits = [c for c in cands if c in lsj and len(c) > 3]
    for c in hits[:1]:
        if c not in seen and not known(c):
            seen.add(c)
            print('%s\t%s\t%s' % (c, w, r['entry'][:60]))
