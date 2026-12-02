"""Mine an author's own sentences for a DLC pack, strictly n+1 on top of the core deck (docs/DLC_PLAN.md).

usage: .venv/bin/python -I work/dlc/mine.py PACK OUT_PREFIX --units TREE.xml [TREE.xml ...] --freq TREE.xml [...]
                                              [--known EXTRA_KNOWN.txt] [--max N]
  --units  treebanks whose sentences may become cards (e.g. Anabasis 1)
  --freq   treebanks that give the author's word frequencies (all of the author's treebanks)
  --known  lemmas known besides the core (another pack's items, one per line)

The treebanks (Vanessa Gorman's, AGDT format: lemma, morphology and dependency by hand) are downloads: run this
with python3 -I and pass their paths as arguments.

Items: the core taught every cell of every scheme and shows each word's dictionary entry, so a word known means
all its forms known. A token is known if its lemma is a core lemma (or the core's analyser reads the form as one),
a name, punctuation, or a lemma the pack taught before. A unit is n+1 if exactly one lemma in it is new.
Units: sentences (the treebank's, cut at . ; ·) and the clauses inside them: the subtree of a finite verb when it is
contiguous. Greedy: the most frequent new lemma (in the author) that some good unit brings alone, with the best such
unit; repeat.
Writes OUT_PREFIX.cards.tsv (the pack in order) and OUT_PREFIX.stats.txt."""
import collections
import os
import pickle
import re
import sys
import unicodedata as ud
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402

args = sys.argv[1:]
PACK, OUT = args[0], args[1]


def opt(name):
    if name not in args:
        return []
    i = args.index(name) + 1
    out = []
    while i < len(args) and not args[i].startswith('--'):
        out.append(args[i])
        i += 1
    return out


UNIT_FILES, FREQ_FILES = opt('--units'), opt('--freq')
EXTRA = set()
for p in opt('--known'):
    EXTRA |= {K.nfc(l.strip()) for l in open(p, encoding='utf-8') if l.strip() and not l.startswith('#')}
MAX = int((opt('--max') or ['100000'])[0])
EXCLUDE = set()                                        # --exclude FILE: Greek of units the review rejected
for p in opt('--exclude'):
    EXCLUDE |= {ud.normalize('NFC', l.rstrip('\n').split('\t')[0]) for l in open(p, encoding='utf-8') if l.strip() and not l.startswith('#')}
PREFER = {}                                            # --prefer REVIEW.tsv: item → Greek of units already reviewed
for p in opt('--prefer'):                              # (kept when they still bring their item alone: no churn)
    rows = [l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8') if l.strip()]
    h = rows[0]
    if 'item' in h and 'greek' in h:
        fl = h.index('flag') if 'flag' in h else None
        for r in rows[1:]:
            if fl is None or len(r) <= fl or r[fl] not in ('drop', 'bad'):
                PREFER.setdefault(r[h.index('item')], set()).add(ud.normalize('NFC', r[h.index('greek')]))
IDIOMS = []                                           # (key, [lemma sequences]): --idioms FILE
for p in opt('--idioms'):
    for line in open(p, encoding='utf-8'):
        if line.strip() and not line.startswith('#'):
            k, seqs, gloss = line.rstrip('\n').split('\t')[:3]
            IDIOMS.append(('C:' + k, [tuple(x.split()) for x in seqs.split(' / ')]))

nfc = K.nfc
bare = K.bare
known_items = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
CORE = {x[2:] for x in known_items if x.startswith('L:')} | set(K.FREE_LEMMAS)
CORE_BARE = collections.defaultdict(set)
for l in CORE:
    CORE_BARE[bare(l)].add(l)
VARIANT = [('σσ', 'ττ'), ('ρσ', 'ρρ'), ('γιν', 'γιγν'), ('ξυν', 'συν'), ('ξυμ', 'συμ'), ('ξυγ', 'συγ'), ('εισ', 'εσ')]


def norm_lemma(lemma):
    """the treebank's lemma as the core spells it, or the treebank's own"""
    l = nfc(re.sub(r'\d+$', '', lemma or '')).strip().lstrip(';;·,.')   # «;τίς»: a tokenisation slip
    if l in CORE or l in EXTRA:
        return l
    b = bare(l)
    for a, z in VARIANT:
        for x in (b.replace(a, z), b.replace(z, a)):
            if x != b and CORE_BARE.get(x):
                return sorted(CORE_BARE[x])[0]
    if CORE_BARE.get(b) and len(CORE_BARE[b]) == 1:
        return next(iter(CORE_BARE[b]))
    al = {a[0] for a in (K.analyses(l) or []) if a[0] in CORE}   # ἑαυτοῦ → ἑαυτόν, οἴομαι → οἶμαι
    if len(al) == 1:
        return next(iter(al))
    if l in ALIAS:
        return ALIAS[l]
    # the same verb cited in the active or the middle (ὀργίζω / ὀργίζομαι, μεταπέμπω / μεταπέμπομαι)
    for a, z in (('ω', 'ομαι'), ('ομαι', 'ω'), ('έω', 'έομαι'), ('έομαι', 'έω'), ('άω', 'άομαι'), ('άομαι', 'άω')):
        if l.endswith(a) and l[:-len(a)] + z in CORE:
            return l[:-len(a)] + z
    if b.endswith(('οοσ', 'οος')):                    # πλόος, νόος, εὔνοος: the core cites them contracted
        cb = b[:-3] + 'ουσ'
        if CORE_BARE.get(cb) and len(CORE_BARE[cb]) == 1:
            return next(iter(CORE_BARE[cb]))
    if b.endswith(('τεοσ', 'τεος', 'τεον')) and len(b) >= 8:   # verbal adjective in -τέος (core ch. 30, X:verbal-teos)
        st = b[:-5]                                     # of a core verb: λυτέος, διαβατέος, κολαστέος
        verbs = [c for c in CORE if bare(c).startswith(st) and bare(c).endswith(('ω', 'μαι', 'μι'))]
        if verbs:
            return sorted(verbs)[0]
    nb = b.replace('ηι', 'η')                          # δηϊόω / δῃόω
    if nb != b and CORE_BARE.get(nb) and len(CORE_BARE[nb]) == 1:
        return next(iter(CORE_BARE[nb]))
    return l


ALIAS = {'ἀείρω': 'αἴρω',
         # Plato (2026-12-01)
         'ἀπέχθομαι': 'ἀπεχθάνομαι', 'διανάω': 'διανοέομαι', 'παντοδαπής': 'παντοδαπός', 'ἐπιμιμνήσκομαι': 'ἐπιμιμνῄσκομαι', 'συνδέομαι': 'συνδέω', 'παιδοποιΐα': 'παιδοποιία', 'προσρέπω': 'προτρέπω', 'ἀγάζω': 'ἄγαμαι', 'ἱερεία': 'ἱέρεια', 'ἄσχημος': 'ἀσχήμων', 'πάλα': 'πάλη', 'διπλός': 'διπλόος', 'ἐρέω': 'ἔρομαι', 'πάρεργον': 'πάρεργος', 'σκυτότομος': 'σκυτοτόμος', 'καταχράω': 'καταχράομαι', 'διϊσχυρίζομαι': 'διισχυρίζομαι', 'ὅστε': 'ἅτε', 'τρίγων': 'τρίγωνος', 'τρίγωνον': 'τρίγωνος', 'ἄντομαι': 'ἐάν', 'καθά': 'καθάπερ', 'φάος': 'φῶς', 'πός': 'πότερος', 'νυνδί': 'νυνδή', 'διανοέω': 'διανοέομαι', 'διανοόω': 'διανοέομαι', 'ἐπαίω': 'ἐπαΐω', 'ἰσχίον': 'ἴσχιον', 'κατοράω': 'καθοράω', 'ἀμφιαμφισβητέω': 'ἀμφισβητέω', 'περιανέω': 'περαίνω', 'περιάνω': 'περαίνω', 'διαπεριάνω': 'διαπεραίνω', 'διείλω': 'διαιρέω', 'περιειστήκω': 'περιίστημι', 'ἀφετέος': 'ἀφίημι', 'ῥητέος': 'λέγω', 'διομολογητέος': 'διομολογέω', 'παραδεκτέος': 'παραδέχομαι', 'ἀπολογέω': 'ἀπολογέομαι', 'ἀναθετέω': 'ἀνατίθημι', 'μοῦσαι': 'μοῦσα', '’κεῖνος': 'ἐκεῖνος', '’κ́ες': 'ἐκεῖνος', 'ἀπάχθομαι': 'ἀπεχθάνομαι', 'ἀμῶς': 'ἁμῶς',
         'ἀνιόομαι': 'ἀνιάω', 'ἐπιλήθω': 'ἐπιλανθάνομαι', 'ἀπεράω': 'ἀπεῖπον', 'ἄατος': 'οὖς', 'ἐκπλήγνυμι': 'ἐκπλήσσω', 'ὁσόισπηρ': 'ὅσοσπερ', 'οἵαπερ': 'οἷόσπερ', 'σκοπάρχης': 'σκόπαρχος', 'περιλέγω': 'περιέπω', 'ἀείδω': 'ᾄδω', 'γνάθων': 'γνάθος', 'κατασκηνόω': 'κατασκηνάω', 'περιστρατοπεδεύω': 'περιστρατοπεδεύομαι', 'κνημός': 'κνήμη', 'ἀνιάομαι': 'ἀνιάω', 'πέλτης': 'πέλτη', 'σκηνάω': 'σκηνέω', 'ὑφάω': 'ὑφίημι', 'ἐλαία': 'ἐλάα', 'καλοκαγαθία': 'καλοκἀγαθία', 'ὕβριστος': 'ὑβριστής', 'διήκω': 'διίημι', 'μουντονευμ': 'Ὄνειον', 'δαπανόω': 'δαπανάω', 'ἁπλῶς': 'ἁπλόος', 'ἐπιμέλω': 'ἐπιμελέομαι', 'σκευόφορος': 'σκευοφόρος', 'πη': 'πῃ', 'μείς': 'μήν', 'κρατύς': 'κρείττων', 'ἐλαχύς': 'ἐλάχιστος', 'ἦκα': 'ἥκιστα', 'πρέσβυς': 'πρεσβύτερος',
         'πύλη': 'πύλαι', 'ἵλαος': 'ἵλεως', 'κἄν': 'καί', 'σταθμόν': 'σταθμός', 'οἴομαι': 'οἶμαι', 'ἑαυτοῦ': 'ἑαυτόν', 'ἐμαυτοῦ': 'ἐμαυτόν', 'σεαυτοῦ': 'σεαυτόν', 'ἡμεῖς': 'ἐγώ',
         'ὑμεῖς': 'σύ'}
KEEP = set()                                           # --keep FILE: items of a released version (one per line):
for p in opt('--keep'):                                # they stay in the pack past the target, so an update never
    for l in open(p, encoding='utf-8'):                # takes away a card that is still correct
        if l.strip() and not l.startswith('#'):
            k = nfc(l.strip())
            KEEP.add(k if k.startswith('C:') else ALIAS.get(k, k))


def is_name(lemma, tag):
    return lemma[:1].isupper() or lemma[:1].istitle()      # ᾍδης: ᾍ is a titlecase letter


APOS = str.maketrans({'ʼ': '᾽', '’': '᾽', "'": '᾽', '᾿': '᾽'})


def load(path):
    """→ sentences: [(ref, [word dicts])]"""
    out = []
    for s in ET.parse(path).getroot().iter('sentence'):
        words = []
        for w in s.iter('word'):
            if w.get('insertion_id') or w.get('artificial'):
                continue                                  # elliptic nodes added by the annotator
            d = dict(w.attrib)
            d['form'] = nfc((d.get('form') or '').translate(APOS))
            d['lemma_raw'] = d.get('lemma', '')
            d['lemma'] = norm_lemma(d.get('lemma', ''))
            d['postag'] = (d.get('postag') or '---------').ljust(9, '-')
            words.append(d)
        for i, d in enumerate(words[:-2]):              # «ἦν δ᾽ ἐγώ», «ἦ δ᾽ ὅς»: ἠμί (GLAUx reads ἦν as εἰμί)
            if d['form'] in ('ἦν', 'ἦ') and words[i + 1]['form'] == 'δ᾽' and \
                    words[i + 2]['form'] in ('ἐγώ', 'ἐγὼ', 'ὅς', 'ὃς', 'ἥ', 'ἣ'):
                d['lemma'] = d['lemma_raw'] = 'ἠμί'
        ref = ((words[0].get('div_section') or words[0].get('div_stephanus_section')) if words else '') \
              or s.get('subdoc') or s.get('id')            # Plato: the Stephanus section (327a)
        out.append((ref, words, os.path.basename(path)))
    return out


def punct(w):
    return w['postag'][0] == 'u' or not re.search(r'\w', w['form'])


_AL = {}


def core_reads(form):
    """the lemmas the core's analyser gives a form (cached)"""
    if form not in _AL:
        _AL[form] = {a[0] for a in (K.analyses(form) or [])}
    return _AL[form]


CONTEXT_LEMMAS = {'ἠμί'}                           # ἦ / ἦν read as ἠμί only before δ᾽ ὅς / δ᾽ ἐγώ


def known_tok(w, taught):
    if punct(w):
        return True
    l = w['lemma']
    if l in CORE or l in EXTRA or l in taught or is_name(l, w['postag']):
        return True
    if l in CONTEXT_LEMMAS:                             # set by a context rule: the form alone would mislead
        return False
    return any(a in CORE or a in taught for a in core_reads(w['form']))


def finite_main(w):
    t = w['postag']
    return t[0] == 'v' and t[4] in 'isom' and w.get('relation', '') in ('PRED', 'PRED_CO')


IND_ENDINGS = ('ει', 'ουσι', 'ουσιν', 'εται', 'ονται')   # 3rd-person endings a subjunctive never has


def subjunctive(w):
    """tagged subjunctive, and not an indicative form the tagger misread (προσελαύνει tagged v3sasa---)"""
    b = ''.join(c for c in ud.normalize('NFD', w['form'].lower()) if not ud.combining(c))
    return w['postag'][4] == 's' and not b.endswith(IND_ENDINGS)


def raw_lemma(w):
    return nfc(re.sub(r'\d+$', '', w.get('lemma_raw') or w['lemma']))


def idioms_in(words):
    """→ [(key, start, end)] of the idioms a word sequence contains (by the treebank's own lemmas)"""
    ws = [w for w in words if not w['form'].endswith('-')]     # punctuation kept: a match may not cross it
    L = [raw_lemma(w) for w in ws]
    out = []

    def fits(el, w, l):
        lem, _, cn = el.partition('@')                  # lemma@c, @cn, @cng: that case, number, gender ('-': any)
        return not punct(w) and l == lem and all(ch == '-' or w['postag'][i] == ch for ch, i in zip(cn, (7, 2, 6)))
    for key, seqs in IDIOMS:
        for seq in seqs:
            for i in range(len(L) - len(seq) + 1):
                if all(fits(seq[j], ws[i + j], L[i + j]) for j in range(len(seq))):
                    out.append((key, ws[i], ws[i + len(seq) - 1]))
    return out


# ------------------------------------------------------------------ frequencies in the author
FREQ = collections.Counter()
for p in FREQ_FILES:
    for ref, words, fn in load(p):
        for w in words:
            if not punct(w) and not is_name(w['lemma'], w['postag']):
                FREQ[w['lemma']] += 1
        for k, a, b in idioms_in(words):
            FREQ[k] += 1

# ------------------------------------------------------------------ units
CONNECT = {'δέ', 'γάρ', 'οὖν', 'ἀλλά', 'καί', 'τοίνυν', 'μέντοι', 'ἀτάρ', 'οὐκοῦν', 'τε'}


def text_of(words):
    out = ''
    for i, w in enumerate(words):
        f = w['form']
        if f.endswith('-') and len(f) > 1 and not f.startswith('-'):
            continue                                    # κα- κἀγαθῶν: the treebank's split of a crasis
        if f.startswith('-') and len(f) > 1:            # οὔ -τ᾽ → οὔτ᾽ (the treebank splits οὔτε, οὐδέ)
            out += f[1:]
            continue
        if f == '"':                                    # straight quotes: an opening one leans on the next word,
            q = out.count('"') % 2                      # a closing one on the word before
            out += (' "' if out and not q and not out.endswith(('«', '“', '(')) else '"')
            continue
        if i and not re.match(r'^[.,;·:;·»”)]', f) and not out.endswith(('«', '“', '(')) and \
                not (out.endswith('"') and out.count('"') % 2):
            out += ' '
        out += f
    out = re.sub(r'\s+([,.;·:;])', r'\1', re.sub(r'\s{2,}', ' ', out))
    out = out.strip()                                   # a crasis split at the start leaves a space
    out = re.sub(r'^[—–]\s*', '', out)                  # the dash some editions put at a change of speaker
    out = re.sub(r',\s*([;;·.!])$', r'\1', out)          # «εἶναι,;»
    m = re.search(r'(\S+?)([.;·;!»”]*)$', out)         # a unit cut before the sentence's end: σκιὰς → σκιάς
    if m and '\u0300' in ud.normalize('NFD', m.group(1)):
        out = out[:m.start()] + ud.normalize('NFC', ud.normalize('NFD', m.group(1)).replace('\u0300', '\u0301')) + m.group(2)
    k = next((j for j, ch in enumerate(out) if ch.isalpha()), None)   # the first letter, after any opening quote
    if k is not None:
        first = out[k].upper()
        out = out[:k] + (out[k].title() if len(first) > 1 else first) + out[k + 1:]   # ᾐ → ᾘ, not ἨΙ
    if not re.search(r'[.;;·!»”]$', out):
        out = out.rstrip(',') + '.'
    return out.replace(' ;', ';')


SAID_CUT = re.compile(r'^(Ἔφη|Ἔφην|Φησί|Φησίν|Ἔφασαν|Ἦ δ᾽ ὅς|Ἦν δ᾽ ἐγώ),')   # the treebank's sentence starts after a cut
REPORTED = re.compile(r'(^|, )(φάναι|εἰπεῖν)( [^ ,;·.]+){0,2},')     # «Ὁμολογῶ, φάναι τὸν Σωκράτην, …»: reported
SUBORD = {'ὅτι', 'διότι', 'ἐπεί', 'ἐπειδή', 'ὅτε', 'ὁπότε', 'ὅταν', 'ὁπόταν', 'ἵνα', 'ὅπως', 'εἰ', 'ἐάν', 'ἤν',
          'πρίν', 'ἕως', 'ἐπάν', 'ἐπειδάν', 'ἐπήν', 'ὅπου', 'μέχρι', 'ἡνίκα', 'ὁπηνίκα'}   # not ὅθεν: a relative connective
SAY = {'φημί', 'ἠμί'}                                  # verbs of saying used parenthetically (ἔφη, ἦν δ᾽ ἐγώ)
DROPPED = collections.Counter()


def bad_unit(ws, all_ids):
    """why a unit is not a grammatical sentence on its own, or None (universal: works on any AGDT treebank)"""
    t = nfc(text_of(ws))
    if t in EXCLUDE:
        return 'excluded'
    if t.count('"') % 2:
        return 'quotation cut'
    if re.search(r'[A-Za-z?†]', t):
        return 'gap or Latin in the text'               # the treebank marks a gap («G?»)
    if SAID_CUT.match(t) or REPORTED.search(t.lower()):
        return 'cut or reported speech'
    byid = {int(w['id']): w for w in ws}
    fin = [w for w in ws if w['postag'][0] == 'v' and w['postag'][4] in 'isom']
    elided = collections.defaultdict(list)              # the treebank's elided nodes (dropped by load) → dependents
    for w in ws:
        h = int(w.get('head') or 0)
        if h and h not in all_ids:
            elided[h].append(w.get('relation') or '')
    content = [rs for rs in elided.values() if not (any(r.startswith('PNOM') for r in rs)
                                                    and not any(r.startswith('OBJ') for r in rs))]
    if fin and all(w['lemma'] in SAY for w in fin) and (content or all(w['lemma'] == 'ἠμί' for w in fin)):
        return 'elliptic answer'      # only a parenthetical ἔφη; the rest hangs on an elided verb that is not ἐστί
    np = [w for w in ws if not punct(w)]
    if np and np[-1]['form'] in ('ἤ', 'ἢ', 'καί', 'καὶ', 'ἀλλά', 'ἀλλὰ', 'ἀλλ᾽', 'ὥσπερ', 'οἷον'):
        return 'cut or reported speech'               # cut before its end: «… διαφερόντως ἤ.»
    mains = [w for w in ws if finite_main(w) and w['lemma'] not in SAY]
    if mains and all(subjunctive(w) and w['postag'][1] == '3' for w in mains):
        return 'subordinate clause alone'             # a 3rd-person subjunctive is never a main verb in Attic
    if np and np[0]['lemma'] in SUBORD:                 # opens with a subordinate clause: is a main clause above it?
        h = int(np[0].get('head') or 0)
        top = h if np[0].get('relation') == 'AuxC' else int((byid.get(h) or {}).get('head') or 0)
        seen = set()
        while top in byid and top not in seen:
            seen.add(top)
            w = byid[top]
            if w['postag'][0] == 'v' and w['lemma'] not in SAY:
                return None
            top = int(w.get('head') or 0)
        return 'subordinate clause alone'
    return None


def units_of(ref, words, fn):
    ids = [int(w['id']) for w in words]
    pos = {int(w['id']): i for i, w in enumerate(words)}
    kids = collections.defaultdict(list)
    for w in words:
        kids[int(w.get('head') or 0)].append(int(w['id']))

    def subtree(i):
        out, todo = set(), [i]
        while todo:
            x = todo.pop()
            if x in out:
                continue
            out.add(x)
            todo += kids.get(x, [])
        return out
    # a unit must be a grammatical sentence: a sentence with a finite main verb, or one main clause of it (the
    # subtree of a finite PRED / PRED_CO verb). Subordinate clauses alone, infinitives of indirect speech and
    # verbless elliptic sentences are left out (the user, 2026-11-30).
    res = [('S', words)] if any(finite_main(w) for w in words) else []
    for w in words:
        if finite_main(w):
            st = sorted(pos[x] for x in subtree(int(w['id'])) if x in pos)
            if st and st[-1] - st[0] + 1 == len(st):
                span = words[st[0]:st[-1] + 1]
                while span and punct(span[-1]):
                    span = span[:-1]
                while span and punct(span[0]):
                    span = span[1:]
                if span and len(span) < len([x for x in words if not punct(x)]):
                    res.append(('C', span))
    return [(kind, ref, ws, fn) for kind, ws in res]


UNITS = []
seen = set()
for p in UNIT_FILES:
    for ref, words, fn in load(p):
        sent_ids = {int(w['id']) for w in words}
        for kind, r, ws, f in units_of(ref, words, fn):
            n = len([w for w in ws if not punct(w)])
            if not 3 <= n <= 20:
                continue
            key = tuple(w['id'] for w in ws) + (r, f)
            if key in seen:
                continue
            seen.add(key)
            why = bad_unit(ws, sent_ids)
            if why:
                DROPPED[why] += 1
                continue
            UNITS.append(dict(kind=kind, ref=r, file=f, words=ws, n=n, text=text_of(ws)))


def score(u):
    """lower is better: a whole sentence, 5–14 words, no connective to an unseen sentence before it"""
    s = 0 if u['kind'] == 'S' else 2
    s += 0 if 5 <= u["n"] <= 12 else (1 if u["n"] < 5 else (u["n"] - 12) / 2)
    lead = [w['lemma'] for w in u['words'][:3] if not punct(w)]
    if lead and lead[0] in ('καί', 'ἀλλά', 'τε', 'οὖν', 'γάρ'):
        s += 3
    if any(l in ('γάρ', 'οὖν', 'τοίνυν') for l in lead[1:3]):
        s += 2
    if any(l == 'δέ' for l in lead[1:3]):
        s += 0.5
    if re.search(r'[\[\]†<>]', u['text']):
        s += 10
    return s


CHUNK_TUPLES = [t for t, name, ch in K.CHUNKS]


def in_core_chunk(words):
    """ids of the words that belong to a set phrase the core teaches (τῇ ὑστεραίᾳ, ὡς τάχιστα …)"""
    ws = [w for w in words if not punct(w)]
    b = [K.bare(w['form']).replace('᾽', '').replace("'", '') for w in ws]
    out = set()
    for t in CHUNK_TUPLES:
        n = len(t)
        for i in range(len(b) - n + 1):
            if tuple(b[i:i + n]) == t:
                out |= {ws[j]['id'] for j in range(i, i + n)}
    return out


def new_lemmas(u, taught):
    ck = in_core_chunk(u['words'])
    out = {w['lemma'] for w in u['words'] if w['id'] not in ck and not known_tok(w, taught)}
    out |= {k for k, a, b in idioms_in(u['words']) if k not in taught}
    return out


# ------------------------------------------------------------------ greedy (indexed)
FLOOR = int((opt('--floor') or ['3'])[0])
TARGET = float((opt('--target') or ['95'])[0])
# --levels 95 98: the level a card belongs to is the first threshold the coverage has not yet reached when the card
# is taught (level 1 up to 95%: guided reading; level 2 up to 98%: independent reading; docs/DLC_PLAN.md §14)
LEVELS = [float(x) for x in (opt('--levels') or [str(TARGET)])]
TARGET = max(LEVELS + [TARGET])
tok_total = sum(v for k, v in FREQ.items() if not k.startswith('C:'))
core_cov = sum(v for k, v in FREQ.items() if k in CORE or k in EXTRA)
need = [new_lemmas(u, set()) for u in UNITS]
start_known = sum(1 for u, nw in zip(UNITS, need) if not nw and u['kind'] == 'S')
by_lemma = collections.defaultdict(set)
for i, nw in enumerate(need):
    for l in nw:
        by_lemma[l].add(i)
single = collections.defaultdict(set)                  # lemma → units that bring it alone
for i, nw in enumerate(need):
    if len(nw) == 1:
        single[next(iter(nw))].add(i)
taught, cards, used, curve = set(), [], set(), []
cov = core_cov
while len(cards) < MAX:
    cands = [l for l, us in single.items() if us and l not in taught and FREQ[l] >= FLOOR]
    if 100 * cov / tok_total >= TARGET:
        cands = [l for l in cands if l in KEEP]        # past the target: only what a released version had
    if not cands:
        break
    best_units = {l: min((UNITS[i] for i in single[l] if UNITS[i]['text'] not in used),
                         key=lambda u: (nfc(u['text']) not in PREFER.get(l, ()), score(u), abs(u['n'] - 8), u['text']),
                         default=None)
                  for l in cands}
    cands = [l for l in cands if best_units[l] is not None]
    if not cands:
        break
    item = max(cands, key=lambda k: (FREQ[k], -score(best_units[k])))
    u = best_units[item]
    level = next((i + 1 for i, t in enumerate(sorted(LEVELS)) if 100 * cov / tok_total < t), len(LEVELS))
    taught.add(item)
    used.add(u['text'])
    cov += 0 if item.startswith('C:') else FREQ[item]
    if item.startswith('C:'):
        k, a, b = next(x for x in idioms_in(u['words']) if x[0] == item)
        ws = u['words'][u['words'].index(a):u['words'].index(b) + 1]
        form, tag = ' '.join(x['form'] for x in ws if not x['form'].endswith('-')), ''
    else:
        w = next(w for w in u['words'] if w['lemma'] == item or item in core_reads(w['form']))
        form, tag = w['form'], w['postag']
    sp = collections.Counter(w.get('speaker') or '' for w in u['words'] if not punct(w)).most_common(1)
    cards.append(dict(item=item, freq=FREQ[item], ref=u['ref'], kind=u['kind'], text=u['text'], form=form,
                      tag=tag, file=u['file'], score=round(score(u), 1), level=level,
                      speaker=sp[0][0] if sp else ''))   # GLAUx's speaker: in a narrated dialogue, the narrator
    if len(cards) % 250 == 0:
        curve.append((len(cards), 100 * cov / tok_total))
    for i in by_lemma.get(item, ()):
        need[i].discard(item)
        if len(need[i]) == 1:
            single[next(iter(need[i]))].add(i)
    single.pop(item, None)

with open(OUT + '.cards.tsv', 'w', encoding='utf-8') as fo:
    fo.write('n\titem\tfreq\tref\tkind\tscore\tform\ttag\tgreek\tfile\tlevel\tspeaker\n')
    for i, c in enumerate(cards, 1):
        fo.write('%d\t%s\t%d\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%d\t%s\n' % (i, c['item'], c['freq'], c['ref'], c['kind'],
                                                                     c['score'], c['form'], c['tag'], c['text'],
                                                                     c['file'], c['level'], c['speaker']))
TOKS = []
for p in FREQ_FILES:
    for ref, words, fn in load(p):
        TOKS += [w for w in words if not punct(w) and not is_name(w['lemma'], w['postag'])]
tok_core = sum(1 for w in TOKS if known_tok(w, set())) / len(TOKS)
tok_pack = sum(1 for w in TOKS if known_tok(w, taught)) / len(TOKS)
left = sorted(((FREQ[l], l) for l in FREQ if not l.startswith('C:') and l not in CORE and l not in EXTRA and l not in taught), reverse=True)
with open(OUT + '.stats.txt', 'w', encoding='utf-8') as fo:
    msg = ('pack %s: %d units (%d sentences); sentences fully known after the core: %d; cards mined: %d\n'
           'author tokens (non-name words): %d; covered by the core: %.1f%%; by core + pack: %.1f%% (target %.0f%%, '
           'floor %d)\ntokens read as known (lemma or form): core %.1f%%, core + pack %.1f%%\ncoverage by cards: %s\nwords not reached (freq ≥ %d): %d; most frequent: %s\n'
           % (PACK, len(UNITS), sum(1 for u in UNITS if u['kind'] == 'S'), start_known, len(cards), tok_total,
              100 * core_cov / tok_total, 100 * cov / tok_total, TARGET, FLOOR, 100 * tok_core, 100 * tok_pack,
              ', '.join('%d: %.1f%%' % x for x in curve), FLOOR, sum(1 for f, l in left if f >= FLOOR),
              ', '.join('%s %d' % (l, f) for f, l in left[:30])))
    msg += 'units left out: %s\n' % ', '.join('%s %d' % kv for kv in DROPPED.most_common())
    fo.write(msg)
print(msg)
