"""Dictionary entries for every word the core deck teaches: the form a dictionary gives, from which all the word's
forms follow (the user, 2026-11-30: "add to every existing gloss the true dictionary remark that makes each word's
forms derivable").

  nouns       λόγος, -ου, ὁ · χώρα, -ας, ἡ · νύξ, νυκτός, ἡ (3rd declension: the full genitive)
  adjectives  σοφός, -ή, -όν · ἀθάνατος, -ον · ἀληθής, -ές, gen. -οῦς · ταχύς, -εῖα, -ύ
  verbs       λύω, fut. λύσω, aor. ἔλυσα, pf. λέλυκα, pf. mid. λέλυμαι, aor. pass. ἐλύθην

Sources: the paradigm generator (the deck's own forms) and the lexicon; every entry is checked against LSJ
(corpus/derived/lsj.json): the article and genitive of nouns, the endings of adjectives, the principal parts of
verbs (in the word's entry or in its simplex's). Disagreements and gaps are flagged for review.

usage: python3 -I work/dictforms/mkdict.py OUT.tsv"""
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
import schemes as SCH  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lsjparts import lsj_parts  # noqa: E402
import parts as PT  # noqa: E402
from greek_accentuation.accentuation import recessive  # noqa: E402

LSJ = json.load(open(os.path.join(P.CORPUS, 'derived', 'lsj.json'), encoding='utf-8'))
known = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
LEMMAS = sorted(x[2:] for x in known if x.startswith('L:'))
CLS = dict(K.CLASS)
nfc = K.nfc
ACUTE, GRAVE, CIRC = '́', '̀', '͂'


def bare(w):
    return K.bare(w)


def lsj_text(lemma):
    e = LSJ.get(lemma) or LSJ.get(lemma.lower()) or []
    return ' '.join(e)


def lsj_head(lemma, n=400):
    return lsj_text(lemma)[:n]


# ------------------------------------------------------------------ forms of a lemma, by tag
LEXF = collections.defaultdict(collections.Counter)
for f, al in K.LEX.items():
    for l, t, c in al:
        if '|hdt' in t:
            continue
        LEXF[l][(t.split('|')[0][:9], nfc(f))] += c


def forms(lemma):
    """tag -> form: the generator and forms_extra first, then the most frequent lexicon form"""
    out = dict(K.lemma_forms(lemma))
    best = {}
    for (t, f), c in LEXF.get(lemma, {}).items():
        if t not in best or c > best[t][1]:
            best[t] = (f, c)
    for t, (f, c) in best.items():
        out.setdefault(t, f)
    return out


def pick(F, pat):
    """first form whose tag matches the regex"""
    for t in sorted(F):
        if re.match(pat, t):
            return F[t]
    return None


ART = {'m': 'ὁ', 'f': 'ἡ', 'n': 'τό'}


def ending(nom, other, cut):
    """other written as an ending after the first `cut` letters of nom, if it shares them"""
    if len(other) > cut and bare(other[:cut]) == bare(nom[:cut]):
        return '-' + other[cut:]
    return other


def noun(lemma, F):
    gens = {t[6] for t in F if t[0] == 'n' and t[7] in 'ng' and t[6] in 'mfn'}
    gen_s = pick(F, r'n-s---.g-')
    plural = False
    if not gen_s:
        gen_s = pick(F, r'n-p---.g-')
        plural = gen_s is not None
    g = ''.join(sorted(gens, key='mfn'.index))
    art = ', '.join(ART[x] for x in g) if g else '?'
    if plural:
        art = {'ὁ': 'οἱ', 'ἡ': 'αἱ', 'τό': 'τά'}.get(art, art)
    if not gen_s:
        return None, ['no genitive']
    b, bg = bare(lemma), bare(gen_s)
    first_second = bg.endswith(('ου', 'ησ', 'ασ', 'ω', 'ων')) and not bg.endswith('ουσ') and \
        b.endswith(('οσ', 'ον', 'ουσ', 'ουν', 'ωσ', 'ων', 'η', 'α', 'ησ', 'ασ', 'αι', 'οι', 'α'))
    if plural and not first_second:
        entry = '%s, %s, %s' % (lemma, gen_s, art)
    elif not first_second:
        entry = '%s, %s, %s' % (lemma, gen_s, art)
    if first_second:
        cut = len(lemma) - (1 if b[-1:] in 'ηα' else 3 if b.endswith(('ουσ', 'ουν')) else 2)
        entry = '%s, %s, %s' % (lemma, ending(lemma, gen_s, cut), art)
    flags = []
    head = lsj_head(lemma, 260)
    hb = re.split(r'\[A\]|:—|\bI\.', head)[0]
    arts = set(re.findall(r'(?<![\w\u0370-\u1FFF])(ὁ|ἡ|τό|οἱ|αἱ|τά)(?![\w\u0370-\u1FFF])', hb))
    lg = {{'ὁ': 'm', 'οἱ': 'm', 'ἡ': 'f', 'αἱ': 'f', 'τό': 'n', 'τά': 'n'}[a] for a in arts}
    if lg and lg != set(g):
        flags.append('LSJ article: ' + ', '.join(sorted(arts)))
    if not first_second:
        m = re.search(r'gen\.\s*(?:sg\.\s*)?(-?[\u0370-\u03FF\u1F00-\u1FFF\u0300-\u036f]+)', hb)
        if m:
            lg_gen = m.group(1).lstrip('-')
            if not bare(gen_s).endswith(bare(lg_gen)[-4:]):
                flags.append('LSJ gen.: ' + m.group(1))
    if not head:
        flags.append('not in LSJ')
    return entry, flags


MASC_END = ('ουσ', 'εισ', 'ωσ', 'οσ', 'υσ', 'ησ', 'ων', 'ασ', 'ην', 'ξ', 'ψ', 'ρ', 'σ')


def adjective(lemma, F):
    f = pick(F, r'a-s---fn-')
    n = pick(F, r'a-s---nn-')
    gm = pick(F, r'a-s---mg-')
    if not n:
        return None, ['no neuter']
    b = bare(lemma)
    end = next((e for e in MASC_END if b.endswith(e)), '')
    cut = len(lemma) - len(end)
    parts = [lemma]
    if f and bare(f) != b:
        parts.append(ending(lemma, f, cut))
    parts.append(ending(lemma, n, cut))
    entry = ', '.join(parts)
    if gm and not bare(gm).endswith('ου'):
        entry += ', gen. ' + ending(lemma, gm, cut)
    flags = []
    head = lsj_head(lemma, 200)
    m = re.match(r'[^,]*,\s*((?:[^,:\[(]{1,8},\s*){0,2})', head)
    lsj_end = [bare(x.strip()) for x in (m.group(1).split(',') if m else []) if x.strip()]
    lsj_end = [x for x in lsj_end if x and re.fullmatch(r'[α-ω]+', x)]
    ours = [bare(x).lstrip('-') for x in parts[1:]]
    if lsj_end and [x[-len(y):] if y else x for x, y in zip(ours, lsj_end)] != lsj_end[:len(ours)]:
        flags.append('LSJ endings: ' + ', '.join(lsj_end))
    if len(lsj_end) == 1 and len(ours) == 2 or len(lsj_end) == 2 and len(ours) == 1:
        flags.append('LSJ endings count: ' + ', '.join(lsj_end))
    if not head:
        flags.append('not in LSJ')
    return entry, flags


GEN_TAGS = [('fut.', r'v1sfi[am]'), ('aor.', r'v1s[aAR]i[am]'), ('pf.', r'v1sria'),
            ('pf. mid.', r'v1sri[emp]'), ('aor. pass.', r'v1saip')]
SLOTS = ['fut.', 'aor.', 'pf.', 'pf. mid.', 'aor. pass.']
SPEC = {'fut.': 'fut', 'pf.': 'pf', 'pf. mid.': 'pfm', 'aor. pass.': 'aorp'}
# prefixes: (form before a consonant, before a smooth vowel, before a rough vowel)
PFX = {'ἀνα': ('ἀνα', 'ἀν', 'ἀν'), 'ἀπο': ('ἀπο', 'ἀπ', 'ἀφ'), 'δια': ('δια', 'δι', 'δι'), 'εἰσ': ('εἰσ', 'εἰσ', 'εἰσ'),
       'ἐκ': ('ἐκ', 'ἐξ', 'ἐξ'), 'ἐν': ('ἐν', 'ἐν', 'ἐν'), 'ἐπι': ('ἐπι', 'ἐπ', 'ἐφ'), 'κατα': ('κατα', 'κατ', 'καθ'),
       'μετα': ('μετα', 'μετ', 'μεθ'), 'παρα': ('παρα', 'παρ', 'παρ'), 'περι': ('περι', 'περι', 'περι'),
       'προ': ('προ', 'προ', 'προ'), 'προσ': ('προσ', 'προσ', 'προσ'), 'συν': ('συν', 'συν', 'συν'),
       'ὑπερ': ('ὑπερ', 'ὑπερ', 'ὑπερ'), 'ὑπο': ('ὑπο', 'ὑπ', 'ὑφ'), 'ἀντι': ('ἀντι', 'ἀντ', 'ἀνθ'),
       'ἀμφι': ('ἀμφι', 'ἀμφ', 'ἀμφ')}
ASSIM = {'ἐμ': 'ἐν', 'ἐγ': 'ἐν', 'ἐλ': 'ἐν', 'συμ': 'συν', 'συγ': 'συν', 'συλ': 'συν', 'συσ': 'συν', 'συ': 'συν',
         'ἐξ': 'ἐκ'}
SMOOTH, ROUGH = '̓', '̔'


def breath(w):
    d = ud.normalize('NFD', w)
    return 'r' if ROUGH in d[:4] else 's' if SMOOTH in d[:4] else ''


def nobreath(w):
    return nfc(''.join(c for c in ud.normalize('NFD', w) if c not in (SMOOTH, ROUGH)))


def assim(pre, nxt):
    """ἐν / συν before the next consonant (ἐμβάλλω, συλλέγω, συγγράφω)"""
    if pre not in ('ἐν', 'συν'):
        return pre
    c = bare(nxt)[:1]
    if c in 'πβφμψ':
        return pre[:-1] + 'μ'
    if c in 'κγχξ':
        return pre[:-1] + 'γ'
    if c == 'λ':
        return pre[:-1] + 'λ'
    if pre == 'συν' and c == 'σ':
        return 'συ'
    return pre


def split_compound(lemma):
    """(list of canonical prefixes, simplex lemma) or None: ἐπανέρχομαι → (['ἐπι', 'ἀνα'], 'ἔρχομαι')"""
    b = bare(lemma)
    variants = []
    for p, (c, v, r) in PFX.items():
        for x in {c, v, r} | {k for k, val in ASSIM.items() if val == p}:
            variants.append((bare(x), p))
    variants.sort(key=lambda t: -len(t[0]))

    def rec(rest, acc):
        for bx, p in variants:
            if rest.startswith(bx) and len(rest) > len(bx) + 2:
                r2 = rest[len(bx):]
                for cand in SIMPLEX_INDEX.get(r2, []):
                    return acc + [p], cand
                got = rec(r2, acc + [p])
                if got:
                    return got
        return None
    return rec(b, [])


SIMPLEX_INDEX = collections.defaultdict(list)
for _l in set(LSJ) | set(LEMMAS):
    if _l.endswith(('ω', 'ομαι', 'μι', 'μαι')) and ' ' not in _l:
        SIMPLEX_INDEX[bare(_l)].append(_l)


def compose(prefixes, form):
    """prefixes + a simplex form: κατα + ἔλυσα → κατέλυσα, ἀπο + ἧκα → ἀφῆκα"""
    if form.startswith('-'):
        return None
    out = nobreath(form)
    br = breath(form)
    for p in reversed(prefixes):
        c, v, r = PFX[p]
        if bare(out)[:1] in 'αεηιουω':
            x = r if br == 'r' else v
            if p == 'προ':
                x = 'προ'
        else:
            x = assim(c, out)
        out = x + out
        br = breath(x)
    return nfc(out)


def same(a, ref):
    """our form against LSJ's: whole forms, LSJ's abbreviations (-ήσομαι) by their ending"""
    if not ref:
        return True
    ba = bare(a)
    if ref.startswith('-'):
        return ba.endswith(bare(ref[1:]))
    return ba == bare(ref)


PARTS_CACHE = {}


def simplex_parts(lemma):
    """final parts of a simplex verb: generator (curated) and LSJ; → ({slot: form}, flags)"""
    if lemma in PARTS_CACHE:
        return PARTS_CACHE[lemma]
    mid = lemma.endswith('μαι')
    F = forms(lemma)
    gen = {}
    for label, pat in GEN_TAGS:
        x = pick(F, pat)
        if x:
            gen[label] = x
    spec = K.PARTS.get(lemma, {})
    lp = lsj_parts(lsj_text(lemma), mid)
    out, flags = {}, []
    for slot in SLOTS:
        g, l = gen.get(slot), lp.get(slot)
        curated = slot in ('fut.', 'aor.') or SPEC.get(slot) in spec
        if g and (curated or l):
            out[slot] = g
            if l and not same(g, l):
                flags.append('%s ours %s, LSJ %s' % (slot, g, l))
        elif l and not l.startswith('-'):
            out[slot] = l
            if slot in ('fut.', 'aor.'):
                flags.append('%s from LSJ' % slot)
        elif l:
            flags.append('%s LSJ only %s' % (slot, l))
    rp = None
    for slot in ('fut.', 'aor.'):
        if slot not in out:
            if rp is None:
                try:
                    rp = PT.regular_parts(lemma)
                except Exception:
                    rp = {}
            spec_ = rp.get({'fut.': 'fut', 'aor.': 'aor'}[slot])
            if spec_:
                f = nfc(spec_.split('/')[0].replace('|', ''))
                if not re.search('[\u0301\u0300\u0342]', ud.normalize('NFD', f)):
                    f = nfc(recessive(f))
                out[slot] = f
                flags.append('%s by rule' % slot)
            elif not any(x.startswith(slot) for x in flags):
                flags.append('no ' + slot)
    PARTS_CACHE[lemma] = (out, flags)
    return out, flags


def verb(lemma, F):
    sp = split_compound(lemma)
    if sp and sp[1] != lemma:
        prefixes, sx = sp
        base, bflags = simplex_parts(sx)
        out, flags = {}, []
        own = simplex_parts(lemma)[0]           # the compound's own generator forms, as a check
        for slot in SLOTS:
            if slot in base:
                f = compose(prefixes, base[slot])
                if f:
                    out[slot] = f
                    if slot in own and bare(own[slot]) != bare(f):
                        flags.append('%s ours %s, composed %s' % (slot, own[slot], f))
            elif slot in own and (slot in ('fut.', 'aor.') or SPEC.get(slot) in K.PARTS.get(lemma, {})):
                out[slot] = own[slot]
        flags += ['simplex %s: %s' % (sx, x) for x in bflags]
        for slot in ('fut.', 'aor.'):
            if slot not in out:
                flags.append('no ' + slot)
    else:
        out, flags = simplex_parts(lemma)
    return ', '.join([lemma] + ['%s %s' % (s, out[s]) for s in SLOTS if s in out]), flags


def pos_of(lemma, F):
    c = collections.Counter(t[0] for t in F)
    cl = (CLS.get(lemma, '').split() or [''])[0]
    if cl in ('v', 'vx', 'cmpd') or lemma.endswith(('ω', 'ομαι', 'μι', 'μαι')) and c['v']:
        return 'v'
    if cl.startswith('adj') or cl == 'numi':
        return 'a'
    if cl.startswith('n'):
        return 'n'
    if not c:
        return '-'
    return c.most_common(1)[0][0]


rows = []
for lemma in LEMMAS:
    if lemma in K.NAMES or K.EN.get('L:' + lemma) == '(name)':
        continue
    F = forms(lemma)
    pos = pos_of(lemma, F)
    entry, flags = None, []
    if lemma in K.SPECIFIC or lemma in ('ἐκεῖνος',) or pos in ('p', 'm'):
        flags.append('irregular/pronoun: by hand')
        try:
            entry, fl = (adjective if pos in 'apm' else noun)(lemma, F)
            flags += fl
        except Exception as e:
            flags.append('error %s' % e)
    elif pos == 'n':
        entry, flags = noun(lemma, F)
    elif pos == 'a':
        entry, flags = adjective(lemma, F)
    elif pos == 'v':
        entry, flags = verb(lemma, F)
    else:
        continue                                   # particles, adverbs, prepositions: indeclinable
    rows.append((lemma, pos, entry or '', '; '.join(flags), lsj_head(lemma, 160).replace('\t', ' ').replace('\n', ' ')))

with open(sys.argv[1], 'w', encoding='utf-8') as fo:
    fo.write('lemma\tpos\tentry\tflags\tlsj\n')
    for r in rows:
        fo.write('\t'.join(r) + '\n')
c = collections.Counter(r[1] for r in rows)
print('entries:', len(rows), dict(c), ' flagged:', sum(1 for r in rows if r[3]), file=sys.stderr)
