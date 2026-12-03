"""The core deck's word clozes, with their gloss, word class and synonym rivals: work/tmp/syn_items.json (every
L: word cloze) and work/tmp/syn_list.json (those with rivals). The core's cloze_glosses.tsv was written from these;
work/dlc/syn_rivals.py reads syn_items.json as the core's side of a pack's rivals.

usage: python3 work/hints/dump.py project/out/Athenaze_Companion_ch01-32_humanvoice.apkg work/tmp/core_clozes.tsv
       python3 work/dlc/core_syn_items.py        (after a core build, which writes project/out/cloze_choices.tsv)

Run it on a build without cloze_glosses.tsv's hints (git stash project/build.py) to get the dictionary glosses:
the hint glosses of the current build would hide the rivals they were written to tell apart."""
import collections
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, 'work', 'tmp', 'core_clozes.tsv'), encoding='utf-8')][1:]
lock = {l.split('\t')[1]: l.rstrip('\n').split('\t') for l in open(os.path.join(ROOT, 'project', 'out', 'cloze_choices.tsv'),
                                                                   encoding='utf-8')}


def gloss(h):
    return h.split(' | ')[0].strip()[1:-1].split(' — ')[0] if h.startswith('(') else ''


def senses(g):
    g = re.sub(r'\([^)]*\)', '', g.lower())
    out = set()
    for s in re.split(r'[;,]', g):
        s = re.sub(r'^(to|a|an|the|be|one|of) ', '', s.strip()).strip(' .!?’‘')
        if len(s) > 2:
            out.add(s)
    return out


def wclass(h):
    lab = h.split(' | ')[0]
    if re.search(r'…|infinitive|participle|command|optative|subjunctive', lab):
        return 'v'
    if re.search(r'(masc|fem|neut)\.', lab):
        return 'a'
    if re.search(r'(nom|gen|dat|acc|voc)\. (sg|pl|dual)', lab):
        return 'n'
    return 'x'


items = {}
for r in rows:
    ch = lock.get(r[1])
    it = ch[3] if ch else ''
    if not it.startswith('L:'):
        continue
    g = gloss(r[5])
    items.setdefault(it, {'pos': int(r[0]), 'gloss': g, 'cls': wclass(r[5]), 'senses': senses(g),
                          'en': r[5].split(' | ')[-1], 'gr': r[1]})
by = collections.defaultdict(set)
for it, d in items.items():
    for s in d['senses']:
        by[(d['cls'], s)].add(it)
out = []
for it, d in sorted(items.items(), key=lambda x: x[1]['pos']):
    riv = set()
    for s in d['senses']:
        riv |= by[(d['cls'], s)]
    riv.discard(it)
    if riv:
        d['rivals'] = sorted(riv, key=lambda x: items[x]['pos'])
        out.append(it)
print('word clozes', len(items), 'with rivals (either order)', len(out))
json.dump({it: {k: (sorted(v) if isinstance(v, set) else v) for k, v in items[it].items()} for it in items},
          open(os.path.join(ROOT, 'work', 'tmp', 'syn_items.json'), 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(out, open(os.path.join(ROOT, 'work', 'tmp', 'syn_list.json'), 'w', encoding='utf-8'), ensure_ascii=False)
