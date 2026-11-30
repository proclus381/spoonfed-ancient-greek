"""Headwords of the books' end vocabularies (Vocabolario greco-italiano) that the core deck does not teach.

usage: .venv/bin/python -I work/endvocab/extract.py ATH1_TXT ATH2_OCR_DIR LSJ_JSON OUT.tsv

ATH1_TXT      private/book_inventory/text/ath1.txt (Athenaze I, the vocabulary is lines 23849-24662)
ATH2_OCR_DIR  private/book_inventory/ocr2 (Athenaze II, the vocabulary is p-287-R … p-300-L)
LSJ_JSON      corpus/derived/lsj.json: a token counts as a headword only if LSJ has it as one, which drops the
              principal parts, genitives and OCR noise that the vocabulary lines also contain

A headword is known if the core teaches its lemma or the core's analyser reads it as a form of a core lemma.
Writes OUT.tsv (headword, books, entry text): it is derived from the books, so OUT must be inside private/."""
import collections
import json
import os
import pickle
import re
import sys
import unicodedata as ud

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402

ath1, ocr2, lsj_json, out = sys.argv[1:5]
GREEK = re.compile(r"[Ͱ-Ͽἀ-῿]+")
GRAVE = str.maketrans({'ὰ': 'ά', 'ὲ': 'έ', 'ὴ': 'ή', 'ὶ': 'ί', 'ὸ': 'ό', 'ὺ': 'ύ', 'ὼ': 'ώ'})


def clean(t):
    t = ud.normalize('NFD', t)
    t = t.replace('̄', '').replace('̆', '')          # the books' macrons and breves
    t = ud.normalize('NFC', t)
    t = ''.join(ud.normalize('NFC', ud.normalize('NFD', c).replace('̀', '́')) for c in t)
    return t.translate(GRAVE)


def entries_ath1():
    lines = open(ath1, encoding='utf-8').read().splitlines()[23848:24662]
    out = []
    for l in lines:
        for seg in re.split(r'\s{3,}', l):            # three columns per line
            if seg.strip():
                out.append(seg.strip())
    return out


def entries_ath2():
    out = []
    names = sorted(f for f in os.listdir(ocr2) if re.match(r'p-(\d{3})-[LR]\.txt$', f))
    on = False
    for f in names:
        n, side = int(f[2:5]), f[6]
        if (n, side) == (287, 'R'):
            on = True
        if not on:
            continue
        txt = open(os.path.join(ocr2, f), encoding='utf-8').read()
        if (n, side) == (300, 'L'):
            txt = txt.split('Vocabolario italiano')[0]
        out += [l.strip() for l in txt.splitlines() if l.strip()]
        if (n, side) == (300, 'L'):
            break
    return out


lsj = {clean(k) for k in json.load(open(lsj_json, encoding='utf-8'))}
known_items = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
CORE = {x[2:] for x in known_items if x.startswith('L:')} | set(K.FREE_LEMMAS)
CORE_C = ' '.join(x[2:] for x in known_items if x.startswith('C:'))
CORE_BARE = {K.bare(l) for l in CORE}


def known(w):
    if w in CORE or K.bare(w) in CORE_BARE:
        return 'L'
    al = {a[0] for a in (K.analyses(w) or [])}
    if al & CORE:
        return 'form'
    for a, z in (('ω', 'ομαι'), ('ομαι', 'ω'), ('έω', 'έομαι'), ('έομαι', 'έω'), ('άω', 'άομαι'), ('ττω', 'σσω'),
                 ('σσω', 'ττω'), ('ττα', 'σσα')):
        if w.endswith(a) and w[:-len(a)] + z in CORE:
            return 'L'
    if K.bare(w) in K.bare(CORE_C).split():
        return 'phrase'
    return None


found = collections.OrderedDict()
for book, segs in (('I', entries_ath1()), ('II', entries_ath2())):
    for s in segs:
        toks = [clean(t) for t in GREEK.findall(s)]
        for i, t in enumerate(toks):
            if len(t) < 2 or t[0].isupper() or (t not in lsj and (i or len(t) < 4 or book == 'I')):
                continue                                # an entry's first word may be a form LSJ cites otherwise (ὅπλα)
            if i and toks[i - 1] in ('ὁ', 'ἡ', 'τό', 'οἱ', 'αἱ', 'τά'):
                continue                                # «ὁ / ἡ» gender marks, not a headword start
            k = known(t)
            d = found.setdefault(t, {'books': set(), 'entry': s[:90], 'known': k, 'first': i == 0,
                                     'lsj': t in lsj})
            d['books'].add(book)
            d['first'] = d['first'] or i == 0
with open(out, 'w', encoding='utf-8') as fo:
    fo.write('headword\tbooks\tknown\tstarts_entry\tlsj\tentry\n')
    for w, d in found.items():
        fo.write('%s\t%s\t%s\t%s\t%d\t%s\n' % (w, '+'.join(sorted(d['books'])), d['known'] or '', int(d['first']),
                                               d['lsj'], d['entry'].replace('\t', ' ')))
c = collections.Counter((d['known'] or 'NEW', d['first']) for d in found.values())
print('LSJ headwords in the end vocabularies:', len(found), dict(c))
