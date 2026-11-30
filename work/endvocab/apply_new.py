"""Turn work/endvocab/new_cards.tsv into syllabus lines, a slot-test file and deck_edit INSERT operations.

usage: python3 work/endvocab/apply_new.py syllabus     append the syllabus lines (once; skips lines already there)
       python3 work/endvocab/apply_new.py slot OUT     candidates for tools/slot_test.py (slot = the anchor card)
       python3 work/endvocab/apply_new.py ops OUT      INSERT operations for tools/deck_edit.py
END puts a card after the chapter's last card (or after the previous new card of that chapter); PREV after the
previous new card; anything else is the Greek of the anchor card."""
import csv
import os
import sys
import unicodedata as ud

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
nfc = lambda s: ud.normalize('NFC', s.strip())  # noqa: E731
rows = []
for line in open(os.path.join(ROOT, 'work/endvocab/new_cards.tsv'), encoding='utf-8'):
    if line.strip() and not line.startswith('#'):
        p = line.rstrip('\n').split('\t')
        rows.append(dict(ch=int(p[0]), after=p[1], syl=p[2], greek=p[3], english=p[4], extras=p[5] if len(p) > 5 else ''))
cards = list(csv.DictReader(open(os.path.join(ROOT, 'project/cards_current.tsv'), encoding='utf-8'), delimiter='\t'))
last = {}
num = {}
for c in cards:
    last[int(c['chapter'])] = c
    num[nfc(c['greek'])] = int(c['n'])

cmd = sys.argv[1]
if cmd == 'syllabus':
    HEAD = '# end-of-book vocabulary (Vocabolario greco-italiano) the core lacked; first use in the books (added 2026-11-30)'
    by = {}
    for r in rows:
        by.setdefault(r['ch'], []).append(r['syl'])
    for ch, lines in by.items():
        p = os.path.join(ROOT, 'project/syllabus/ch%02d.txt' % ch)
        have = [nfc(l) for l in open(p, encoding='utf-8')]
        add = [l for l in lines if nfc(l) not in have]
        if add:
            with open(p, 'a', encoding='utf-8') as fo:
                if HEAD not in have:
                    fo.write('\n' + HEAD + '\n')
                fo.write('\n'.join(add) + '\n')
            print('ch%02d: +%d' % (ch, len(add)))
    sys.exit()

out = open(sys.argv[2], 'w', encoding='utf-8')
prev_end, prev = {}, None
for r in rows:
    if r['after'] == 'END':
        anchor = prev_end.get(r['ch']) or last[r['ch']]['greek']
        slot = int(last[r['ch']]['n'])
    elif r['after'] == 'PREV':
        anchor, slot = prev['greek'], prev['slot']
    else:
        anchor, slot = r['after'], num[nfc(r['after'])]
    r['slot'] = slot
    if cmd == 'slot':
        out.write('%d\t%s\t%s\t%s\n' % (slot, r['greek'], r['english'], r['extras']))
    else:
        line = ' | '.join([r['greek'], r['english'], 'composed'] + ([r['extras']] if r['extras'] else []))
        out.write('INSERT %s >> AFTER %s\n' % (line, anchor))
    if r['after'] == 'END':
        prev_end[r['ch']] = r['greek']
    prev = r
print(len(rows), 'cards')
