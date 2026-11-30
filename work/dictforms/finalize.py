"""Merge the generated dictionary entries with the hand-checked overrides into project/dictforms.tsv.

usage: python3 work/dictforms/finalize.py
Generated entries: forms taken from the lexicon may carry a grave accent (μητρὸς); a citation form never does,
so the grave becomes an acute. Overrides (overrides.tsv, the last line for a lemma wins) replace the generated
entry; '-' means no entry (an indeclinable word)."""
import os
import unicodedata as ud

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
nfc = lambda s: ud.normalize('NFC', s)  # noqa: E731

auto = {}
for i, line in enumerate(open(os.path.join(HERE, 'dict_auto.tsv'), encoding='utf-8')):
    if i == 0:
        continue
    lemma, pos, entry, flags, lsj = line.rstrip('\n').split('\t')
    if entry:
        auto[nfc(lemma)] = nfc(ud.normalize('NFD', entry).replace('̀', '́'))
over = {}
for line in open(os.path.join(HERE, 'overrides.tsv'), encoding='utf-8'):
    if line.startswith('#') or '\t' not in line:
        continue
    lemma, entry = line.rstrip('\n').split('\t', 1)
    over[nfc(lemma)] = nfc(entry.strip())
out = dict(auto)
for k, v in over.items():
    if v == '-':
        out.pop(k, None)
    else:
        out[k] = v
with open(os.path.join(ROOT, 'project', 'dictforms.tsv'), 'w', encoding='utf-8') as fo:
    fo.write('# lemma\tdictionary entry (work/dictforms: generated from the paradigm generator, checked against LSJ;'
             ' corrected by hand in overrides.tsv)\n')
    for k in sorted(out):
        fo.write('%s\t%s\n' % (k, out[k]))
print('entries:', len(out), ' from overrides:', sum(1 for k in out if k in over), ' generated:', sum(1 for k in out if k not in over))
