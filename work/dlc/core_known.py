"""Rebuild work/tmp/core_known.pkl: every item the core deck (ch01-32) teaches, as the checker counts them.
Run it after any change to the core deck, then re-mine the packs.   usage: .venv/bin/python work/dlc/core_known.py"""
import os
import pickle
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402

known = set()
for path in P.sentence_paths():
    for c in K.read_cards(path):
        items, toks, chosen, probs = K.card_items(c['gr'], known, c['chapter'], c['manual'], c['hints'], c['en'])
        known |= {('L:' + l) for x in items if x.startswith('C:') for t in K.WORD.findall(x[2:])
                  for l, tg, s in (K.analyses(t) or []) if l in K.SYL and K.SYL[l] <= c['chapter'] and l not in K.FREE_LEMMAS}
        known |= set(items)
os.makedirs(P.SCRATCH, exist_ok=True)
pickle.dump(known, open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'wb'))
print('core items known:', len(known), ' lemmas:', sum(1 for x in known if x.startswith('L:')))
