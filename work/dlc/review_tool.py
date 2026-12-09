"""Helpers for reviewing a pack's cards in batches (docs/DLC_PLAN.md §13).

  show CARDS.tsv FROM TO [LEVEL]    list cards with what earlier reviews already know of their word
  merge CARDS.tsv BATCH.tsv OUT.tsv  turn a batch (n, english, gloss, entry, flag, note; '=' in gloss or entry takes the
                                     earlier review's) into review rows keyed by item and Greek (appended to OUT)
Earlier reviews: every work/dlc/<pack>/review*.tsv next to CARDS; other packs' review_level*.tsv give glosses only."""
import glob
import os
import sys
import unicodedata as ud

nfc = lambda s: ud.normalize('NFC', s)  # noqa: E731


def rows(p):
    r = [l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8') if l.strip()]
    return [dict(zip(r[0], x + [''] * (len(r[0]) - len(x)))) for x in r[1:]]


def earlier(cards_path):
    """item → (gloss, entry) from every review file; (item, greek) → review"""
    d = os.path.dirname(cards_path)
    pilot = {c['n']: c for c in rows(os.path.join(d, 'pilot.cards.tsv'))} if os.path.exists(os.path.join(d, 'pilot.cards.tsv')) else {}
    by_item, by_key = {}, {}
    own = sorted(glob.glob(os.path.join(d, 'review*.tsv')))
    other = [p for p in sorted(glob.glob(os.path.join(d, '..', '*', 'review_level*.tsv')))
             if os.path.dirname(os.path.abspath(p)) != os.path.abspath(d)]
    for p in other + own:                                # other packs' glosses first: the pack's own win
        for r in rows(p):
            item = r.get('item') or (pilot.get(r.get('n'), {}).get('item'))
            greek = r.get('greek') or (pilot.get(r.get('n'), {}).get('greek'))
            if item and r.get('gloss'):
                by_item[item] = (r['gloss'], r['entry'])
            if item and greek and 'item' in r and p in own:
                by_key[(item, nfc(greek))] = r
    return by_item, by_key


cmd = sys.argv[1]
cards = rows(sys.argv[2])
d = os.path.dirname(os.path.abspath(sys.argv[2]))
by_item, by_key = earlier(sys.argv[2])
if cmd == 'show':
    a, b = int(sys.argv[3]), int(sys.argv[4])
    lvl = sys.argv[5] if len(sys.argv) > 5 else None
    for c in cards:
        if a <= int(c['n']) <= b and (not lvl or c.get('level') == lvl):
            if (c['item'], nfc(c['greek'])) in by_key:
                continue
            known = by_item.get(c['item'])
            sp = ' ' + c['speaker'] + ':' if c.get('speaker') and os.path.basename(d) == 'trag' else ''   # drama: who speaks
            print('%s [%s|%s|%s] %s %s%s %s%s%s' % (c['n'], c['item'], c['form'], c['tag'], os.path.splitext(c['file'])[0][-8:],
                                                c['ref'], sp, c['greek'], ('   P: %s = %s' % known) if known else '',
                                                ('  || ' + c['forms']) if c.get('forms') else ''))   # Homer: epic needs
elif cmd == 'merge':
    batch = rows(sys.argv[3])
    byn = {c['n']: c for c in cards}
    new = not os.path.exists(sys.argv[4])
    with open(sys.argv[4], 'a', encoding='utf-8') as fo:
        if new:
            fo.write('item\tgreek\tenglish\tgloss\tentry\tflag\tnote\n')
        for r in batch:
            c = byn[r['n']]
            g, e = by_item.get(c['item'], ('', ''))
            gloss = g if r['gloss'] == '=' else r['gloss']
            entry = e if r['entry'] == '=' else r['entry']
            fo.write('\t'.join([c['item'], c['greek'], r['english'], gloss, entry, r['flag'], r['note']]) + '\n')
    print('merged', len(batch))
