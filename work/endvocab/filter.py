"""Narrow endvocab.tsv to probable missing headwords: OCR variants of core lemmas (close spelling) are dropped.
usage: .venv/bin/python -I work/endvocab/filter.py ENDVOCAB.tsv OUT.tsv"""
import csv, difflib, os, pickle, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402
known_items = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
CORE = sorted({x[2:] for x in known_items if x.startswith('L:')})
by2 = collections.defaultdict(list)
for l in CORE:
    by2[K.bare(l)[:2]].append(K.bare(l))
ALLB = [K.bare(l) for l in CORE]
rows = [r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE) if not r['known']]
out = []
for r in rows:
    w = r['headword']
    if r['starts_entry'] != '1':
        continue
    b = K.bare(w)
    pool = by2.get(b[:2], []) + by2.get(b[:1], []) if r['lsj'] == '1' else ALLB   # OCR drops first letters
    near = difflib.get_close_matches(b, pool, n=1, cutoff=0.75)
    if r['lsj'] == '0' and near:
        continue                                        # an OCR variant of a core lemma (ἀγανακτέξωῳ)
    out.append((w, r['books'], r['lsj'], near[0] if near else '', r['entry']))
with open(sys.argv[2], 'w', encoding='utf-8') as fo:
    fo.write('headword\tbooks\tlsj\tnear_core\tentry\n')
    for x in out:
        fo.write('\t'.join(x) + '\n')
print(len(out), 'candidates;', sum(1 for x in out if x[2] == '1'), 'LSJ headwords')
