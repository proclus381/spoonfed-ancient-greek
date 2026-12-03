"""Audit a pack's cloze_glosses.tsv (DLC_PLAN §28): every Greek word a hint names must be a word the core deck or
this pack teaches before the card, never a word of another pack only, never the answer, and never share the answer's
stem (a common run of 4+ letters that is not just an ending is printed for review).

usage: python3 work/dlc/syn_audit.py PACK"""
import json
import os
import re
import sys
import unicodedata as ud

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PACK = sys.argv[1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import syn_rivals  # noqa: E402


def bare(w):
    w = ud.normalize('NFD', w.lower())
    return ''.join(c for c in w if not ud.combining(c)).replace('ς', 'σ')


ENDINGS = ('ομαι', 'ιστοσ', 'αομαι', 'εομαι', 'ιζομαι', 'ευω', 'ιζω', 'αζω', 'οω', 'εω', 'αω', 'μαι', 'ημι', 'υμι',
           'τησ', 'σισ', 'μα', 'ια', 'ειa', 'οσ', 'ησ', 'ον', 'ικοσ', 'ιοσ', 'ειοσ', 'ωσ', 'θεν', 'ευσ')


def stem_overlap(a, b):
    """longest common run of a and b that is not only a shared ending"""
    best = ''
    for i in range(len(a)):
        for j in range(i + 1, len(a) + 1):
            s = a[i:j]
            if len(s) > len(best) and s in b and not (a.endswith(s) and b.endswith(s) and any(e.endswith(s) or s.endswith(e) and len(s) - len(e) < 3 for e in ENDINGS)):
                best = s
    return best


CORE, MINE, OTHERS, _ = syn_rivals.load(PACK)
core, mine = {}, {}
for d, items in ((core, CORE), (mine, MINE)):      # two lemmas with the same letters (αἰνός, αἶνος): the earlier counts
    for k, v in items.items():
        d[bare(k[2:])] = min(v['pos'], d.get(bare(k[2:]), v['pos']))
others = {bare(k[2:]) for o in OTHERS.values() for k in o}
rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, 'work', 'dlc', PACK, 'cloze_glosses.tsv'), encoding='utf-8')
        if l.strip() and not l.startswith('#')]
seen, bad = set(), 0
for it, hint in rows:
    if it in seen:
        print('DUPLICATE', it); bad += 1
    seen.add(it)
    if it not in MINE:
        print('NOT A REVIEWED WORD OF THE PACK', it); bad += 1
        continue
    a, pos = bare(it[2:]), MINE[it]['pos']
    for g in re.findall(r'[Ͱ-Ͽἀ-῿]+', hint):
        b, why = bare(g), []
        if b == a or b in a or a in b:
            why.append('contains or is inside the answer')
        else:
            ov = stem_overlap(a, b)
            if len(ov) >= 4:
                why.append('shares "%s"' % ov)
        if b in core:
            pass
        elif b in mine:
            if mine[b] >= pos:
                why.append('taught later in the pack (%d >= %d)' % (mine[b], pos))
        elif b in others:
            why.append('another pack only')
        else:
            why.append('not a word the deck teaches?')
        if why:
            bad += 1
            print('%-20s %-14s %s  | %s' % (it, g, '; '.join(why), hint))
print('%s: %d hints, %d flags' % (PACK, len(rows), bad))
