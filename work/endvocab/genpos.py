"""Position of an articular genitive that limits an articular noun (Smyth §1161 a–d), counted in AGDT treebanks.
usage: python3 -I work/endvocab/genpos.py TREE.xml [...]"""
import collections, sys, xml.etree.ElementTree as ET
c = collections.Counter()
ex = {}
for f in sys.argv[1:]:
    for s in ET.parse(f).getroot().iter('sentence'):
        ws = [w for w in s.iter('word') if not w.get('artificial')]
        idx = {w.get('id'): i for i, w in enumerate(ws)}
        kids = collections.defaultdict(list)
        for w in ws:
            kids[w.get('head')].append(w)
        for g in ws:
            t = (g.get('postag') or '').ljust(9, '-')
            if t[0] != 'n' or t[7] != 'g' or g.get('relation') != 'ATR':
                continue
            n = ws[idx[g.get('head')]] if g.get('head') in idx else None
            if n is None or (n.get('postag') or '-')[0] != 'n':
                continue
            ga = [k for k in kids[g.get('id')] if (k.get('postag') or '-')[0] == 'l']
            na = [k for k in kids[n.get('id')] if (k.get('postag') or '-')[0] == 'l']
            if not ga or not na:
                continue
            G, N = idx[g.get('id')], idx[n.get('id')]
            A = [idx[a.get('id')] for a in na]
            if any(a > N for a in A) and G > N:
                k = 'b  ὁ οἶκος ὁ τοῦ πατρός'
            elif min(A) < G < N:
                k = 'a  ὁ τοῦ πατρὸς οἶκος'
            elif G < min(A) < N:
                k = 'c  τοῦ πατρὸς ὁ οἶκος'
            elif min(A) < N < G:
                k = 'd  ὁ οἶκος τοῦ πατρός'
            else:
                k = 'other'
            c[k] += 1
            ex.setdefault(k, ' '.join(w.get('form') for w in ws[min(A + [G, N]):max(A + [G, N]) + 1]))
tot = sum(c.values())
for k, v in sorted(c.items()):
    print('%-28s %5d  %4.1f%%   e.g. %s' % (k, v, 100 * v / tot, ex[k][:60]))
