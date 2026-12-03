"""Words of a DLC pack whose gloss would fit another word just as well (DLC_PLAN §28): the candidates for a Cloze
hint gloss that names the word's own shade (work/dlc/<pack>/cloze_glosses.tsv).

A rival is a word of the same class (verb, noun, adjective, other) that shares a whole sense phrase of its gloss:
a core word (the core's dictionary gloss), or another word of the same pack, earlier or later. Words of other packs
are listed too (a learner may have done that pack first), but a hint never names them: packs come in any order.

usage: python3 work/dlc/syn_rivals.py PACK OUT.json      (needs work/tmp/syn_items.json: the core's word clozes;
       work/dlc/syn_audit.py imports load())"""
import collections
import json
import os
import re
import sys
import unicodedata as ud

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
nfc = lambda s: ud.normalize('NFC', s)  # noqa: E731


def senses(g):
    g = re.sub(r'\([^)]*\)', '', g.lower())
    out = set()
    for s in re.split(r'[;,]', g):
        s = re.sub(r'^(to|a|an|the|be|one|of) ', '', s.strip()).strip(' .!?’‘')
        if len(s) > 2 and not re.search('[Ͱ-Ͽἀ-῿]', s):
            out.add(s)
    return out


def wclass(tag):
    p = tag[:1]
    return 'v' if p == 'v' else 'n' if p == 'n' else 'a' if p in 'apml' else 'x'


def pack_items(pack):
    """item key -> {pos, gloss, cls, senses, en, gr, level} for the pack's reviewed L: words"""
    d = os.path.join(ROOT, 'work', 'dlc', pack)
    rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(d, pack + '.cards.tsv'), encoding='utf-8')]
    h, rows = rows[0], rows[1:]
    cards = {(r[h.index('item')], nfc(r[h.index('greek')])): dict(zip(h, r)) for r in rows}
    out = {}
    for lv in (1, 2):
        p = os.path.join(d, 'review_level%d.tsv' % lv)
        rr = [l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8')]
        for r in rr[1:]:
            r += [''] * (len(rr[0]) - len(r))
            v = dict(zip(rr[0], r))
            c = cards.get((v['item'], nfc(v['greek'])))
            if not c or v['item'][:2] in ('C:', 'F:', 'E:', 'X:'):
                continue
            key = 'L:' + v['item']
            out[key] = {'pos': int(c['n']), 'gloss': v['gloss'], 'cls': wclass(c['tag']), 'senses': senses(v['gloss']),
                        'en': v['english'], 'gr': nfc(c['greek']), 'level': int(c.get('level') or 1),
                        'entry': v['entry']}
    return out


def load(PACK):
    """→ core items, this pack's items, the other packs' items, and this pack's words with rivals"""
    core = json.load(open(os.path.join(ROOT, 'work', 'tmp', 'syn_items.json'), encoding='utf-8'))
    for d in core.values():
        d['senses'] = senses(d['gloss'])
    mine = pack_items(PACK)
    others = {p: pack_items(p) for p in sorted(os.listdir(os.path.join(ROOT, 'work', 'dlc')))
              if p != PACK and os.path.exists(os.path.join(ROOT, 'work', 'dlc', p, p + '.cards.tsv'))
              and os.path.exists(os.path.join(ROOT, 'work', 'dlc', p, 'review_level2.tsv'))}
    by = collections.defaultdict(set)
    for src, items in [('core', core), (PACK, mine)] + list(others.items()):
        for it, d in items.items():
            for s in d['senses']:
                by[(d['cls'], s)].add((src, it))
    res = {}
    for it, d in sorted(mine.items(), key=lambda x: x[1]['pos']):
        riv = set()
        for s in d['senses']:
            riv |= by[(d['cls'], s)]
        riv = {r for r in riv if r[1] != it and not (r[0] == 'core' and r[1] == it)}
        if not riv:
            continue
        lst = []
        for src, r in sorted(riv, key=lambda x: (x[0] != 'core', x[0] != PACK, x[0], x[1])):
            g = (core if src == 'core' else mine if src == PACK else others[src])[r]
            earlier = src == 'core' or (src == PACK and g['pos'] < d['pos'])
            lst.append({'src': src, 'item': r, 'gloss': g['gloss'], 'earlier': earlier})
        if all(r['item'] == it for r in lst):
            continue
        res[it] = dict(d, senses=sorted(d['senses']), rivals=lst)
    return core, mine, others, res


if __name__ == '__main__':
    PACK, OUT = sys.argv[1], sys.argv[2]
    core, mine, others, res = load(PACK)
    json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('%s: %d reviewed words, %d with rivals (core %d, same pack %d, only other packs %d)' % (
        PACK, len(mine), len(res),
    sum(any(r['src'] == 'core' for r in v['rivals']) for v in res.values()),
    sum(any(r['src'] == PACK for r in v['rivals']) for v in res.values()),
    sum(all(r['src'] not in ('core', PACK) for r in v['rivals']) for v in res.values())))
