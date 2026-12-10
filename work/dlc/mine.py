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
DIALECT = (opt('--dialect') or [''])[0]                # epic: Homer's forms are items too (docs/DLC_PLAN.md §22)
TRAGIC = DIALECT == 'tragic'                           # tragic: the epic layer, Doric ᾱ, aphaeresis, split crasis (§29)
IONIC = DIALECT == 'ionic'                             # ionic: the epic layer and Herodotus' own rules (§30)
BALANCE = '--balance' in args                          # count each author (the file name's TLG number) equally
ONE_SPEAKER = '--one-speaker' in args                  # drama: a unit two speakers share is no sentence
DUMP_NEED = (opt('--dump-need') or [''])[0]            # write the form layer's findings (item, tokens, forms) and stop
ATTIC_FILES = opt('--attic')                           # GLAUx treebanks of an Attic author: their forms are Attic
ATTIC_FORMS = set()                                    # --attic-forms FILE: form TAB lemma the review found Attic
for p in opt('--attic-forms'):
    for l in open(p, encoding='utf-8'):
        if l.strip() and not l.startswith('#'):
            f, lm = (l.rstrip('\n').split('\t') + [''])[:2]
            ATTIC_FORMS.add((K.nfc(f.strip()), K.nfc(lm.strip())))
LEMMA_FIX = {}                                         # --lemma-fix FILE: form TAB GLAUx lemma TAB right lemma [TAB postag [TAB only this postag [TAB only this work]]]
#   (form * = every form of that lemma: one word that GLAUx files under two lemmas, ἀίω and ἀΐω)
for p in opt('--lemma-fix'):                           # the review's corrections of GLAUx lemmas (πυρόν is πυρός, not πῦρ)
    for l in open(p, encoding='utf-8'):
        if l.strip() and not l.startswith('#'):
            f, wrong, right, tag, cond, only = (l.rstrip('\n').split('\t') + [''] * 5)[:6]   # cond: only tokens GLAUx
            LEMMA_FIX.setdefault((K.nfc(f.strip()).lower(), K.nfc(wrong.strip())), []).append(   # tags so (ναός fem. gen.);
                (K.nfc(right.strip()), tag.strip(), cond.strip(), only.strip()))                # only: in this work (0006-002)
SPEAKER_FIX, SPEAKER_NAME = {}, {}                     # --speaker-fix FILE: work TAB first line TAB last line TAB speaker
for p in opt('--speaker-fix'):                         # (GLAUx gives OC 887-890 to Oedipus: it is Theseus who enters), or
    for l in open(p, encoding='utf-8'):                # = TAB GLAUx's label TAB the right one («Αγγελος Α»)
        if l.strip() and not l.startswith('#'):
            f = [K.nfc(x.strip()) for x in l.rstrip('\n').split('\t')]
            if f[0] == '=':
                SPEAKER_NAME[f[1]] = f[2]
            else:
                SPEAKER_FIX.setdefault(f[0], []).append((int(f[1]), int(f[2]), f[3]))
COMMON_CAP = {'Βάκχευμα', 'Βακχεία', 'Βάκχευσις', 'Μοῦσα', 'Ἐρινύς'}   # nouns of that kind (tragedy)
OWN = None                                             # --own-forms FILE: lemma TAB regex on the bare form. With it, a
OWN_ANY = []                                           # core word's unexplained form needs E:lemma only if it matches:
for p in opt('--own-forms'):                           # every other one is an Attic form the analyser lacks (tragedy).
    OWN = OWN or {}                                    # «~lemma regex TAB form regex TAB key»: a stem any compound
    for l in open(p, encoding='utf-8'):                # shares (προσπίτνω needs E:πίπτω)
        if l.strip() and not l.startswith('#'):
            c = l.rstrip('\n').split('\t')
            if c[0].startswith('~'):
                OWN_ANY.append((re.compile(c[0][1:].strip()), re.compile(c[1].strip()), K.nfc(c[2].strip())))
            else:
                OWN[K.nfc(c[0].strip())] = re.compile(c[1].strip())
LEMMA_KEEP = set()                                     # --lemma-keep FILE: GLAUx lemmas norm_lemma must leave alone
for p in opt('--lemma-keep'):                          # (πρέσβυς is not πρεσβύτερος, ὠμός not ὦμος, ὅστε not ἅτε)
    LEMMA_KEEP |= {K.nfc(l.split('\t')[0].strip()) for l in open(p, encoding='utf-8') if l.strip() and not l.startswith('#')}
DUMP_NORM = (opt('--dump-norm') or [''])[0]            # write GLAUx lemma → the lemma the miner makes of it, and stop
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
    if l in CORE or l in EXTRA or l in LEMMA_KEEP:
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
         'ὑμεῖς': 'σύ',
         # Homer (2026-12-02)
         'ὀίω': 'οἶμαι'}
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
    work = os.path.splitext(os.path.basename(path))[0]
    for s in ET.parse(path).getroot().iter('sentence'):
        words = []
        for w in s.iter('word'):
            if w.get('insertion_id') or w.get('artificial'):
                continue                                  # elliptic nodes added by the annotator
            d = dict(w.attrib)
            if not d.get('form') and d.get('form_original'):
                d['gap'] = '1'                            # an athetised word: «{ἔρδον}», no form of its own
            d['form'] = nfc((d.get('form') or '').translate(APOS))
            if d.get('speaker'):
                d['speaker'] = SPEAKER_NAME.get(nfc(d['speaker']), d['speaker'])
                for lo, hi, who in SPEAKER_FIX.get(work, ()):
                    if (d.get('line') or '').isdigit() and lo <= int(d['line']) <= hi:
                        d['speaker'] = who
            if words and words[-1]['form'].endswith('-') and len(words[-1]['form']) > 1 and not d['form'].startswith('-'):
                d['crasis'] = '1'                         # «κα- κοὐδέν»: the treebank's split of a crasis
            d['lemma_raw'] = d.get('lemma', '')
            d['lemma'] = norm_lemma(d.get('lemma', ''))
            d['postag'] = (d.get('postag') or '---------').ljust(9, '-')
            raw = nfc(re.sub(r'\d+$', '', d['lemma_raw']))
            if TRAGIC and raw.endswith('ειμι') and d['lemma'].endswith('έρχομαι') and d['lemma'] not in core_reads(d['form']):
                d['lemma'] = raw                          # πρόσεστι, ἐπῆν: πρόσειμι, ἔπειμι "be", not "go"
            if TRAGIC and raw[:1].isupper() and (d['postag'][:1] in 'va' or raw in COMMON_CAP):
                f0 = d['form'].lstrip('᾽')               # βακχεύω, διόδοτος, μοῦσα "song": a common word that GLAUx
                if f0[:1].islower() and bare(f0)[:1] == bare(raw)[:1]:   # files under a capital (not τἄργος)
                    d['lemma_raw'] = raw[0].lower() + raw[1:]
                    d['lemma'] = norm_lemma(d['lemma_raw'])
            for right, tag, cond, only in LEMMA_FIX.get((d['form'].lower(), d['lemma']), ()) or LEMMA_FIX.get(('*', d['lemma']), ()):
                if (not cond or d['postag'] == cond.ljust(9, '-')) and (not only or only == work):
                    d['lemma'] = d['lemma_raw'] = right
                    d['postag'] = tag.ljust(9, '-') if tag else d['postag']
                    break
            words.append(d)
        first = next((i for i, d in enumerate(words) if re.search(r'\w', d['form'])), 0)
        for i, d in enumerate(words):                   # a capitalised word inside the sentence is a name, whatever
            if i > first and d['form'][:1].isupper() and not d['lemma'][:1].isupper() and \
                    words[i - 1]['form'] not in ('"', '“', '«', '·', ':', '.', ';', ';', '—'):   # its lemma (Ξάνθον:
                d['lemma'] = d['form']                  # ξανθός; Plato's lower-case λύσις, κέβης)
        for i, d in enumerate(words[:-2]):              # «ἦν δ᾽ ἐγώ», «ἦ δ᾽ ὅς»: ἠμί (GLAUx reads ἦν as εἰμί)
            if d['form'] in ('ἦν', 'ἦ') and words[i + 1]['form'] == 'δ᾽' and \
                    words[i + 2]['form'] in ('ἐγώ', 'ἐγὼ', 'ὅς', 'ὃς', 'ἥ', 'ἣ'):
                d['lemma'] = d['lemma_raw'] = 'ἠμί'
        ref = ((words[0].get('div_section') or words[0].get('div_stephanus_section') or words[0].get('line'))
           if words else '') \
              or s.get('subdoc') or s.get('id')            # Plato: the Stephanus section (327a)
        out.append((ref, words, os.path.basename(path)))
    return out


def punct(w):
    return w['postag'][0] == 'u' or not re.search(r'\w', w['form'])


_AL = {}


def core_reads(form):
    """the lemmas the core's analyser gives a form (cached)"""
    if form not in _AL:
        _AL[form] = {a[0] for a in (K.analyses(form) or []) if not (DIALECT and a[2] == 'hdt')}
    return _AL[form]


CONTEXT_LEMMAS = {'ἠμί'}                           # ἦ / ἦν read as ἠμί only before δ᾽ ὅς / δ᾽ ἐγώ


def lemma_known(w, taught):
    l = w['lemma']
    if l in CORE or l in EXTRA or l in taught or is_name(l, w['postag']):
        return True
    if l in CONTEXT_LEMMAS or l in LEMMA_KEEP:          # set by a context rule, or a homograph of a core word (ἦ
        return False                                    # "truly", οὗ "where"): the form alone would mislead
    return any(a in CORE or a in taught for a in core_reads(w['form']))


def known_tok(w, taught):
    if punct(w):
        return True
    return lemma_known(w, taught) and all(k in taught or k in KNOWN0 for k in w_need(w))


# ------------------------------------------------------------------ the form layer (--dialect epic)
# A token of a core word whose form the core does not teach needs more than its lemma: the epic features it shows
# (F:…, or the core's own X:ion-… items), found by turning the form back into one the core reads; or, when no
# feature explains it, the word's own epic forms (E:lemma). A new word's card teaches all its forms, so a new
# word needs only the features its ending shows plainly.
KNOWN0 = set(known_items)                              # the core's items: X:ion-dat-pl, X:ion-uncontr, X:ion-xein …
BARE_AN = collections.defaultdict(set)                 # bare form → (lemma, tag, source) of an Attic form
if DIALECT:
    for tab in (K.GEN, K.EXTRA, K.DUALX):
        for f, al in tab.items():
            for l, t in al:
                BARE_AN[bare(f)].add((nfc(re.sub(r'\d+$', '', l)), t[:9], 'core'))
    for f, al in K.LEX.items():
        for l, t, n in al:
            if t[10:] in ('', 'gre'):                   # the Attic treebanks and the NT; not Herodotus' (κε, τοί)
                BARE_AN[bare(f)].add((nfc(re.sub(r'\d+$', '', l)), t[:9], t[10:] or 'att'))
    for f, lm in ATTIC_FORMS:                           # the review's Attic forms are targets too: βάλετο → ἐβάλετο
        BARE_AN[bare(f)].add((lm, '---------', 'core'))
    _NL = {}
    for p in ATTIC_FILES:                               # a whole Attic author, lemmatised like the pack (Xenophon)
        for s in ET.parse(p).getroot().iter('sentence'):
            for w in s.iter('word'):
                f, l, t = w.get('form'), w.get('lemma'), w.get('postag')
                if f and l and t and t[0] != 'u':
                    if l not in _NL:
                        _NL[l] = norm_lemma(l)
                    BARE_AN[bare(nfc(f.translate(APOS)))].add((_NL[l], t.ljust(9, '-')[:9], 'att'))


def compatible(tg, t):
    """the core's tag fits the token's: same part of speech; person, number, tense, mood, voice, gender, case
    the same wherever both say"""
    tg, t = tg.lower(), t.lower()                       # the core writes A for the second aorist (v3sAia)
    pos = lambda c: 'a' if c in 'apm' else c            # noqa: E731  ἄλλος, δύο: adjective, pronoun or numeral
    return (tg[:1] == '-' or pos(tg[:1]) == pos(t[:1])) and all(x == y or '-' in (x, y) or i == 4 and 'e' in (x, y) or i == 5
                                             or TRAGIC and i == 6 and {x, y} == {'n', 'v'}   # φίλαι: voc. as nom.
                                             for i, (x, y) in enumerate(zip(tg[1:8], t[1:8])))   # voice e = m/p; gender aside


def reads_bare(b, lemma, t, same=False):
    """the core reads a bare form (accents aside) in the token's cell: as a core word (ἄριστοι: GLAUx ἀγαθός, the
    core ἄριστος), or (same) as the token's own word"""
    unaugm = t[:1] == 'v' and t[4:5] == 'i' and t[3:4] in 'ial' and b[:1] not in 'εηω'
    ok = [(l, tg) for l, tg, src in BARE_AN.get(b, ()) if not (unaugm and src == 'gre')]   # not the NT's ἴδον
    if same:
        lb = bare(lemma)
        if TRAGIC and t[1:8].strip('-') == '' and any(l == lemma and tg[1:8].strip('-') == '' for l, tg in ok):
            return True                                 # an indeclinable, whatever part of speech each source calls it
        return any((l == lemma or l in CORE and bare(l)[:4] == lb[:4] and len(lb) > 3) and compatible(tg, t)
                   for l, tg in ok)
    return any(l in CORE and compatible(tg, t) for l, tg in ok)


PREVERBS = {'απ', 'απο', 'αμφ', 'αμφι', 'αν', 'ανα', 'αντ', 'αντι', 'δι', 'δια', 'εισ', 'εσ', 'εκ', 'εξ', 'εν', 'εμ', 'επ',
            'επι', 'εφ', 'καθ', 'κατ', 'κατα', 'μετ', 'μετα', 'μεθ', 'παρ', 'παρα', 'περι', 'προ', 'προσ', 'συν', 'συμ',
            'συγ', 'συλ', 'υπ', 'υπο', 'υφ', 'υπερ'}


def _subs(b, a, z, key):
    """replace one occurrence of a by z, at each place"""
    out, i = [], b.find(a)
    while i >= 0:
        out.append((b[:i] + z + b[i + len(a):], key))
        i = b.find(a, i + 1)
    return out


LENGTHEN = [('αι', 'η'), ('οι', 'ω'), ('ει', 'η'), ('αυ', 'ηυ'), ('ευ', 'ηυ'), ('α', 'η'), ('ε', 'η'), ('ε', 'ει'),
            ('ι', 'ει'), ('ο', 'ω')]                     # ἕλον εἷλον, ἴδον εἶδον
UNCONTR = [('εου', 'ου'), ('εοι', 'οι'), ('εει', 'ει'), ('οει', 'οι'), ('αει', 'α'), ('οου', 'ου'), ('εαι', 'η'),
           ('εο', 'ου'), ('εε', 'ει'), ('εω', 'ω'), ('αο', 'ω'), ('αε', 'α'), ('οε', 'ου'), ('οο', 'ου'), ('εα', 'η'),
           ('οη', 'ω'), ('εη', 'η'), ('ηι', 'ει'), ('εα', 'α')]


def transforms(b, t, lemma=''):
    """(an Attic candidate, the feature that explains the difference)"""
    lb = bare(lemma)
    first = lb.endswith(('α', 'η', 'ησ', 'ασ')) or t[6:7] == 'f'              # first declension (θεάων, Ἀτρεΐδαο)
    v, past = t[:1] == 'v', t[:1] == 'v' and t[4:5] == 'i' and t[3:4] in 'ial'
    out = _subs(b, 'η', 'α', 'F:ion.eta')                                   # ἡμέρη: η for ᾱ
    if TRAGIC:
        out += _subs(b, 'α', 'η', 'F:dor.alpha')                            # μάτηρ, γᾶ, τάν, ἁ: lyric ᾱ for η
        if t[7:8] == 'g' and t[2:3] == 'p' and b.endswith('αν'):
            out.append((b[:-2] + 'ων', 'F:dor.gen-pl-ᾶν'))                  # τᾶν θεᾶν = τῶν θεῶν
        for a, z in (('ξυν', 'συν'), ('ξυμ', 'συμ'), ('ξυγ', 'συγ'), ('ξυλ', 'συλ'), ('ξυσ', 'συσ'), ('ξυρ', 'συρ')):
            out += _subs(b, a, z, 'F:att.ξυν') if a in b else []            # ξύν, ξυμφορά: old Attic for συν-
        if t[7:8] == 'd' and t[2:3] == 'p':
            for e in ('αισιν', 'αισι'):
                if b.endswith(e):
                    out.append((b[:-len(e)] + 'αισ', 'F:poet.αισι'))           # τέχναισι: as -οισι, in the first decl.
        if v:
            out += _subs(b, 'μεσθα', 'μεθα', 'F:poet.μεσθα')                # βουλόμεσθα = βουλόμεθα
        if b.startswith(('κειθ', 'κεισ')):
            out.append(('ε' + b, 'X:ion-xein'))                             # κεῖθεν, κεῖσε: as κεῖνος
        if v and bare(lemma).startswith('ανα') and b.startswith(('αμβ', 'αμπ', 'αμφ', 'αμμ', 'ανσ', 'αντ', 'ανδ')):
            out.append(('ανα' + b[2:], 'F:epic.apocope'))                   # ἀμβάς, ἀμπνέω, ἀντέλλω
        if v and bare(lemma).startswith('κατα') and b[:4] in ('κατθ', 'καππ', 'καββ', 'καδδ', 'καλλ', 'κατθ'):
            out.append(('κατα' + b[3:], 'F:epic.apocope'))                  # κάτθανε, κάππεσε
    if IONIC:
        if 'π' in lb:
            out += _subs(b, 'κ', 'π', 'F:ion.k')                            # ὅκως, κοτε, κῶς, ὁκόσος: κ for π
        out += _subs(b, 'ευ', 'ου', 'F:ion.ευ')                             # ποιεῦσι, ἐμεῦ, ὅτευ: ευ for ου
        out += _subs(b, 'ωυ', 'αυ', 'F:ion.ωυ')                             # ἑωυτοῦ, θῶυμα, θωυμάζω
        out += _subs(b, 'ω', 'αυ', 'F:ion.ω-αυ') if 'αυ' in lb else []      # θῶμα, θωμάζω, τρῶμα: ω for αυ
        out += _subs(b, 'οω', 'ω', 'X:ion-uncontr')                         # νόῳ = νῷ
        if lb.endswith('ουν') and b.endswith('ων'):
            out.append((b[:-2] + 'ουν', 'F:ion.ων'))                        # ὦν, οὔκων, γῶν: ων for ουν
        if b.endswith('εασ') and t[:1] in 'na' and t[7:8] == 'a' and t[2:3] == 'p':
            out.append((b[:-3] + 'εισ', 'X:ion-uncontr'))                   # τριήρεας, ἀσθενέας = τριήρεις, ἀσθενεῖς
        if v and t[1:3] == '3p':
            for a, zs in (('εαται', ('ηνται', 'ανται', 'εινται')), ('εατο', ('ηντο', 'αντο', 'ειντο'))):
                if b.endswith(a):
                    out += [(b[:-len(a)] + z, 'F:ion.αται') for z in zs]   # ἐκτέαται, ἐδυνέατο, κέαται: -έαται
        out += _subs(b, 'γιν', 'γιγν', 'X:ion-ginomai')                     # γίνομαι, γινώσκω (the core's item)
        pre = [0] + [len(x) for x in PREVERBS if b.startswith(x)]
        for a, z in (('απ', 'αφ'), ('επ', 'εφ'), ('υπ', 'υφ'), ('κατ', 'καθ'), ('μετ', 'μεθ'), ('αντ', 'ανθ')):
            for i in pre:
                if b.startswith(a, i) and b[i + len(a):i + len(a) + 1] in 'αεηιουω':
                    out.append((b[:i] + z + b[i + len(a):], 'X:ion-psil'))  # ἀπικνέομαι, κατίστημι (the core's item)
        for i in pre[1:]:
            if b.startswith(('εο', 'εου', 'εω'), i):
                out.append((b[:i] + b[i + 1:], 'X:ion-uncontr'))            # παρεών, ἀπεόντων: as ἐών
        if t[:1] == 'n' and t[7:8] == 'g' and t[2:3] == 's' and lb.endswith(('ευσ', 'υ', 'υσ')) and b.endswith('εοσ'):
            out.append((b[:-3] + 'εωσ', 'F:ion.εος'))                       # βασιλέος, ἄστεος: -έος for -έως
        if t[:1] == 'n' and lb.endswith('ισ') and not lb.endswith(('εισ', 'αισ', 'οισ')):
            for a, z in (('ιοσ', 'εωσ'), ('ιεσ', 'εισ'), ('ιασ', 'εισ'), ('ιων', 'εων'), ('ισιν', 'εσιν'), ('ισι', 'εσι')):
                if b.endswith(a):
                    out.append((b[:-len(a)] + z, 'F:ion.ι-stem'))           # πόλιος, φύσιος, πόλιες: the ι kept
            if t[7:8] == 'd' and t[2:3] == 's' and b.endswith('ι'):
                out.append((b[:-1] + 'ει', 'F:ion.ι-stem'))                 # πόλι = πόλει
        if t[7:8] == 'd' and t[2:3] == 'p':
            for e, z in (('οισιδε', 'οισδε'), ('ησιδε', 'αισδε')):
                if b.endswith(e):
                    out.append((b[:-len(e)] + z, 'X:ion-dat-pl'))           # τοῖσιδε = τοῖσδε
    out += [(b[:-3] + 'ου', 'F:epic.οιο')] if b.endswith('οιο') else []     # λόγοιο
    if t[7:8] == 'g' and t[2:3] == 's' and b.endswith(('αο', 'εω')):
        out.append((b[:-2] + 'ου', 'F:epic.gen-αο'))                       # Ἀτρεΐδαο, Ἀτρεΐδεω
    if t[7:8] == 'g' and t[2:3] == 'p' and t[:1] in 'na' and first and b.endswith(('αων', 'εων')):
        out.append((b[:-3] + 'ων', 'F:epic.gen-pl-άων'))                   # θεάων
    if t[7:8] == 'd' and t[2:3] == 'p':
        for e, z in (('οισιν', 'οισ'), ('οισι', 'οισ'), ('ησιν', 'αισ'), ('ησι', 'αισ'), ('ηισ', 'αισ'), ('ησ', 'αισ')):
            if b.endswith(e):
                out.append((b[:-len(e)] + z, 'X:ion-dat-pl'))             # the core's Ionic dative plural
    for a, z in UNCONTR:
        out += _subs(b, a, z, 'X:ion-uncontr')                              # νόος, ποίεε (the core's item)
    if b.startswith(('εο', 'εου', 'εω')):
        out.append((b[1:], 'X:ion-uncontr'))                                # ἐών, ἐοῦσα, ἐόντα = ὤν, οὖσα, ὄντα
    for a, z in (('οω', 'ω'), ('ωο', 'ω'), ('αα', 'α'), ('οο', 'ω')):
        out += _subs(b, a, z, 'F:epic.diektasis') if v else []             # ὁρόωντες, ὁράασθαι
    out += _subs(b, 'σσ', 'σ', 'F:epic.σσ')                                  # ἐτέλεσσα, ὅσσος, ὀπίσσω
    out += _subs(b, 'λλ', 'λ', 'F:epic.σσ')                                  # ἔλλαβε: the same doubling
    out += _subs(b, 'σσ', 'ττ', 'X:old-attic-ss') + _subs(b, 'ρσ', 'ρρ', 'X:old-attic-ss')
    if t[:1] == 'n' and lb.endswith('ευσ'):
        for a, z in (('ηοσ', 'εωσ'), ('ηι', 'ει'), ('ηα', 'εα'), ('ηεσ', 'εισ'), ('ηασ', 'εασ'), ('ηων', 'εων')):
            out += _subs(b, a, z, 'F:epic.ηος')                             # βασιλῆος
    if b.startswith('ξειν') or b.startswith('κειν'):
        out.append((('ξεν' + b[4:]) if b[0] == 'ξ' else 'ε' + b, 'X:ion-xein'))
    out += _subs(b, 'ει', 'ε', 'F:epic.lengthening') + _subs(b, 'ου', 'ο', 'F:epic.lengthening')   # εἵνεκα, οὔνομα
    if t[:1] == 'r' and len(b) <= 4:
        out += [(b + 'α', 'F:epic.apocope'), (b + 'ι', 'F:epic.apocope')]  # πὰρ, κὰτ, ἂν (prepositions only)
    if past:
        for i in range(0, min(len(b), 7)):                                 # βάλε, ὄρνυτο, κατέβη / κάτθανε
            if i and b[:i] not in PREVERBS:
                continue                                                    # the augment: first, or after a preverb
            out.append((b[:i] + 'ε' + b[i:], 'F:epic.no-augment'))
            for a, z in LENGTHEN:
                if b.startswith(a, i):
                    out.append((b[:i] + z + b[i + len(a):], 'F:epic.no-augment'))
        if 'εσκ' in b or 'ασκ' in b:
            out += _subs(b, 'εσκ', '', 'F:epic.iterative') + _subs(b, 'σκ', '', 'F:epic.iterative')
        if t[1:3] == '3p' and b.endswith(('αν', 'εν')) and not b.endswith('σαν'):
            out += [(b[:-2] + 'ησαν', 'F:epic.3pl-ν'), (b[:-2] + 'ασαν', 'F:epic.3pl-ν'), (b[:-1] + 'σαν', 'F:epic.3pl-ν')]
    if v and t[1:3] == '3p' and b.endswith(('αται', 'ατο')):
        out.append((b[:-4] + 'νται' if b.endswith('αται') else b[:-3] + 'ντο', 'F:ion.αται'))
    if v and t[4:5] == 's' and t[1:3] == '3s' and re.search('ησιν?$', b):
        out.append((re.sub('σιν?$', '', b), 'F:epic.subj-ῃσι'))            # ἐθέλῃσι, φάγῃσιν = ἐθέλῃ, φάγῃ
    if v and t[4:5] == 's':
        for a, z in (('ομεν', 'ωμεν'), ('ετε', 'ητε'), ('εται', 'ηται'), ('ομαι', 'ωμαι'), ('ει', 'η')):
            if b.endswith(a):
                out.append((b[:-len(a)] + z, 'F:epic.short-subj'))         # ἴομεν
    if v and t[4:5] == 'n':
        for a, z in (('εμεναι', 'ειν'), ('εμεν', 'ειν'), ('ημεναι', 'ειν'), ('μεναι', 'ναι'), ('μεν', 'ναι')):
            if b.endswith(a):
                out.append((b[:-len(a)] + z, 'F:epic.inf-μεν'))            # ἀκουέμεν, ἴμεναι
    return out


def plain_features(b, t, lemma=''):
    """features an ending shows plainly, whatever the word"""
    out, lb = set(), bare(lemma)
    if b.endswith('οιο') and t[7:8] == 'g':
        out.add('F:epic.οιο')
    if re.search('φιν?$', b) and (t[:1] in 'nap' or t[4:5] == 'p') and not b.startswith('σφ'):
        out.add('F:epic.φι')                                                # βίηφι, ὄρεσφι
    if t[7:8] == 'd' and t[2:3] == 'p' and re.search('(εσσιν?|σσιν?)$', b):
        out.add('F:epic.εσσι')                                              # πόδεσσι
    if t[7:8] == 'd' and t[2:3] == 'p' and re.search('(οισιν?|ησιν?|ηισ)$', b):
        out.add('X:ion-dat-pl')
    if TRAGIC and t[7:8] == 'd' and t[2:3] == 'p' and re.search('αισιν?$', b):
        out.add('F:poet.αισι')
    if TRAGIC and t[:1] == 'v' and re.search('μεσθα?$', b):
        out.add('F:poet.μεσθα')
    if TRAGIC and t[:1] == 'v' and t[1:3] == '3p' and t[4:5] == 'o' and re.search('(οι|αι)ατο?$', b):
        out.add('F:ion.αται')                                               # ὀλοίατο, δεξαίατ᾽: -ατο for -ντο
    if IONIC and t[:1] == 'v' and t[1:3] == '3p' and (t[3:4] in 'rlt' or t[4:5] == 'o') and re.search('(αται|ατο)$', b):
        out.add('F:ion.αται')                                               # ἐτετάχατο, ἀπίκατο, γενοίατο
    if t[:1] == 'v' and t[4:5] == 'n' and re.search('μεν(αι)?$', b):
        out.add('F:epic.inf-μεν')
    if t[2:3] == 'd' and b.endswith('οιιν'):
        out.add('F:epic.οιιν')                                              # ὤμοιιν: the epic dual gen./dat.
    if t[7:8] == 'g' and t[2:3] == 'p' and re.search('αων$', b) and (lb.endswith(('α', 'η', 'ησ', 'ασ')) or t[6:7] == 'f'):
        out.add('F:epic.gen-pl-άων')
    return out


def doric_new(b, lb, t):
    """a new word in a Doric form (tragic lyric): ᾱ where its own lemma has η (ἆμαρ: ἦμαρ, ψυχάν: ψυχή, ἐμόλοντο …)"""
    if not TRAGIC or 'α' not in b or 'η' not in lb and not lb.endswith('οσ'):
        return set()
    k = len(lb) - 2                                     # the stem: all but the lemma's last two letters
    diff = [i for i in range(min(k, len(b))) if b[i] != lb[i]]
    if diff and len(b) >= k and all(b[i] == 'α' and lb[i] == 'η' for i in diff):
        return {'F:dor.alpha'}                          # ἆμαρ, μάτηρ-like: α for the stem's η
    sg = t[2:3] == 's'
    if lb.endswith('η') and sg and b[:len(lb) - 1] == lb[:-1] and b[len(lb) - 1:] in ('α', 'αν', 'ασ'):
        return {'F:dor.alpha'}                          # a first-declension noun in -η: -α, -αν, -ας
    if lb.endswith('οσ') and sg and t[6:7] == 'f' and b[:k] == lb[:k] and b[k:] in ('α', 'αν', 'ασ') and lb[k - 1:k] not in ('ε', 'ι', 'ρ'):
        return {'F:dor.alpha'}                          # the feminine of an adjective in -ος: -α for -η
    if t[:1] == 'v' and b.endswith('μαν'):
        return {'F:dor.alpha'}                          # -μαν for -μην
    return set()


_NEED = {}


def w_need(w):
    """the items a token needs besides its lemma (empty unless --dialect)"""
    if not DIALECT or punct(w) or is_name(w['lemma'], w['postag']):
        return frozenset()
    if w.get('crasis') or TRAGIC and w['form'].endswith('-'):   # κοὐδέν, τἀμά, ἁγώ, and the split-off «κα-»: the
        return frozenset()                              # core teaches crasis (X:crasis)
    k = (w['form'], w['lemma'], w['postag'])
    if k not in _NEED:
        _NEED[k] = frozenset(epic_need(*k))
    return _NEED[k]


def epic_need(form, lemma, t):
    form = form.lstrip('-')                             # GLAUx splits οὐδέ into οὐ + -δέ, οἶκόνδε into οἶκον + -δε
    b = bare(form)
    aph = set()
    if TRAGIC and form.startswith('᾽') and len(b) > 1:   # aphaeresis (prodelision): ᾽στί, ᾽γώ, ᾽πί after a long vowel
        aph = {'F:aphaeresis'}
    if TRAGIC and re.search('ξυ[νμγλσρ]', b) and not re.search('ξυ[νμγλσρ]', bare(lemma)):
        d = ud.normalize('NFD', form)                   # ξύν, ξυμφορά: old Attic for συν-, a form of its own even
        d = re.sub('ξ(?=υ[̀-ͯ]*[νμγλσρ])', 'σ', d)   # where Xenophon's text has it too (--attic)
        d = re.sub('Ξ(?=υ[̀-ͯ]*[νμγλσρ])', 'Σ', d)
        return {'F:att.ξυν'} | epic_need(nfc(d), lemma, t)
    if lemma not in CORE:
        return plain_features(b, t, lemma) | aph | doric_new(b, bare(lemma), t)
    starts = ['ε' + b, 'α' + b] if aph else [b]
    if (TRAGIC or IONIC) and b.startswith('εσ') and bare(lemma).startswith('εισ'):
        starts.append('εισ' + b[2:])                    # ἐσβαίνω, ἐσῆλθε: the core reads ἐς as εἰς
    if TRAGIC:
        d = ud.normalize('NFD', form.lower())
        if '\u0314' in d[:4] and bare(lemma)[:2] != b[:2]:   # an unsplit crasis with the article or relative
            for a, zs in (('ου', ('ε', 'ο')), ('ηυ', ('ευ',)), ('α', ('ε', 'α', '')), ('ω', ('ο', 'α'))):   # οὑμός,
                if b.startswith(a):                     # οὑξ, ηὑσέβεια, ἅπαθον, ἅτερος, ὡνήρ (X:crasis)
                    starts += [z + b[len(a):] for z in zs]
    if form.endswith('᾽'):                              # elided: through the full form (τότ᾽, θ᾽ = τε)
        st = b[:-1] + {'θ': 'τ', 'φ': 'π', 'χ': 'κ'}[b[-1]] if b[-1:] in 'θφχ' else b
        starts += [x + v for x in {b, st} for v in ('α', 'ε', 'ο', 'ι', 'αι')]   # Homer also elides -αι (βούλομ᾽)
    if re.search('[ει]ν$', b):                           # the movable ν: ἔθεεν / ἔθεε, νήεσσιν / νήεσσι
        starts.append(b[:-1])
    exact = [a for a in (K.analyses(form) or []) if a[2] in ('gen', 'extra', '')]
    if any(reads_bare(x, lemma, t) for x in starts) or \
            any(a[0] == lemma or a[0] in CORE and (compatible(a[1], t) or a[1][:1] == 'x') for a in exact):
        return aph
    if t[:1] in 'dcgbri' and bare(lemma) in starts:     # an indeclinable, whatever its accent (ὣς, μη)
        return aph
    if (form, lemma) in ATTIC_FORMS:                    # the review found it Attic (ἐβόησα, ἔριδα)
        return aph
    if OWN is not None:
        if lemma in OWN and OWN[lemma].search(b):
            return {'E:' + lemma} | aph
        for lrx, frx, key in OWN_ANY:
            if lrx.search(bare(lemma)) and frx.search(b):
                return {key} | aph
    level = [(x, frozenset(aph)) for x in starts]
    for depth in (1, 2):                                # one feature, or two together (ποίεε: augment + contraction)
        nxt = []
        for x, fs in level:
            for y, f in transforms(x, t, lemma):
                if fs - aph and (f == 'F:epic.lengthening' or 'F:epic.lengthening' in fs):
                    continue                            # metrical lengthening explains a form only on its own
                g = fs | {f}
                if reads_bare(y, lemma, t, same=True):
                    return set(g)
                nxt.append((y, g))
        level = nxt if depth == 1 else []
    pf = plain_features(b, t, lemma)
    if not pf and t[2:3] == 'd' and not (t[4:5] == 'i' and t[3:4] in 'ial' and b[:1] not in 'εηω'):
        return aph                                      # a dual: the core teaches the dual endings (χαίρετον); not
                                                        # an unaugmented past dual (στήτην)
    if OWN is not None:
        if lemma in OWN and OWN[lemma].search(b):
            return {'E:' + lemma} | aph
        lb = bare(lemma)
        for lrx, frx, key in OWN_ANY:
            if lrx.search(lb) and frx.search(b):
                return {key} | aph
        return pf | aph                                 # an Attic form the analyser lacks: known with its word
    return (pf or {'E:' + lemma}) | aph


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
# --balance: each author's tokens weigh the same in sum (the tragedians: Aeschylus is a sixth of the text, a third
# of the count). RAW keeps the plain counts: the floor and the cards' freq column use them.
def group_of(fn):
    return os.path.basename(fn)[:4] if BALANCE else ''


if DUMP_NORM:                                          # every GLAUx lemma the miner turns into a core word
    pairs = collections.defaultdict(collections.Counter)
    for p in FREQ_FILES:
        for ref, words, fn in load(p):
            for w in words:
                r = nfc(re.sub(r'\d+$', '', w.get('lemma_raw') or ''))
                if not punct(w) and r != w['lemma'] and not is_name(w['lemma'], w['postag']):
                    pairs[(r, w['lemma'])][w['form']] += 1
    with open(DUMP_NORM, 'w', encoding='utf-8') as fo:
        for (r, l), c in sorted(pairs.items(), key=lambda kv: -sum(kv[1].values())):
            fo.write('%s\t%s\t%d\t%s\n' % (r, l, sum(c.values()), ' '.join('%s:%d' % x for x in c.most_common(6))))
    print('lemmas changed: %d pairs → %s' % (len(pairs), DUMP_NORM))
    sys.exit(0)
def count_lemma(w):
    """the word a token is counted under: its lemma, or (tragic) the core word the core reads its form as"""
    l = w['lemma']
    if not TRAGIC or l in CORE or l in EXTRA or l in CONTEXT_LEMMAS or l in LEMMA_KEEP:
        return l
    cr = sorted(a for a in core_reads(w['form']) if a in CORE)
    return cr[0] if cr else l


RAW = collections.Counter()
GSIG = collections.defaultdict(collections.Counter)   # author → (lemma, items the form needs) → tokens
GIDIOM = collections.defaultdict(collections.Counter)
NEEDF = collections.defaultdict(collections.Counter)  # item → forms that need it (--dump-need)
for p in FREQ_FILES:
    g = group_of(p)
    for ref, words, fn in load(p):
        for w in words:
            if not punct(w) and not is_name(w['lemma'], w['postag']):
                cl = count_lemma(w)
                RAW[cl] += 1
                nd = w_need(w)
                GSIG[g][(cl, nd)] += 1
                for k in nd:
                    RAW[k] += 1
                    if DUMP_NEED:
                        NEEDF[k][w['form'] + '=' + w['lemma']] += 1
        for k, a, b in idioms_in(words):
            RAW[k] += 1
            GIDIOM[g][k] += 1
GTOT = {g: sum(c.values()) for g, c in GSIG.items()}
NTOT = sum(GTOT.values())
WEIGHT = {g: NTOT / len(GTOT) / GTOT[g] for g in GTOT}  # 1 for a single author
FREQ = collections.Counter()                           # weighted: what the greedy order goes by
SIG = collections.Counter()                            # (lemma, items the form needs) → weighted tokens: the coverage
for g, c in GSIG.items():
    for (lem, nd), n in c.items():
        SIG[(lem, nd)] += n * WEIGHT[g]
        FREQ[lem] += n * WEIGHT[g]
        for k in nd:
            FREQ[k] += n * WEIGHT[g]
    for k, n in GIDIOM[g].items():
        FREQ[k] += n * WEIGHT[g]
if DUMP_NEED:
    with open(DUMP_NEED, 'w', encoding='utf-8') as fo:
        for k, c in sorted(NEEDF.items(), key=lambda kv: -sum(kv[1].values())):
            fo.write('%s\t%d\t%s\n' % (k, sum(c.values()), ' '.join('%s:%d' % x for x in c.most_common(12))))
    print('form layer: %d tokens, %d with a need; %d items → %s' % (
        NTOT, sum(n for c in GSIG.values() for (l, nd), n in c.items() if nd - KNOWN0), len(NEEDF), DUMP_NEED))
    sys.exit(0)

# ------------------------------------------------------------------ units
PROSE_POST = ('δη',) if DIALECT not in ('epic', 'tragic') else ()   # prose: δή never begins a sentence (verse: Δὴ τότε)
CONNECT = {'δέ', 'γάρ', 'οὖν', 'ἀλλά', 'καί', 'τοίνυν', 'μέντοι', 'ἀτάρ', 'οὐκοῦν', 'τε'}


def text_of(words, lines=False):
    """the unit's Greek; lines=True marks each new verse line with ' ¦' (Homer: the words' line attribute)"""
    out, prev = '', None
    for i, w in enumerate(words):
        f = w['form']
        if lines and not punct(w) and w.get('line'):
            if prev and w['line'] != prev:
                out += ' ¦'
            prev = w['line']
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
    if out.count('"') % 2:                              # a speech that opens or closes beyond the unit (Homer):
        if out.startswith('"'):                         # its lone mark at the edge goes, the unit stays
            out = out[1:].lstrip()
        elif re.search(r'"[.;;·!]?$', out):
            out = re.sub(r'\s*"([.;;·!]?)$', r'\1', out).rstrip()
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
ENCLITIC = {'που', 'πω', 'πωσ', 'πη', 'ποτε', 'ποθι', 'τισ', 'τι', 'τινα', 'τινοσ', 'τινι', 'τε', 'τ', 'θ', 'γε', 'γ',
            'περ', 'νυ', 'νυν', 'ρα', 'ρ', 'τοι', 'μιν', 'κε', 'κεν', 'κ', 'χ', 'μοι', 'μευ', 'σευ', 'σφι', 'σφιν', 'σφεασ',
            'με', 'σε', 'μου', 'σου', 'σοι', 'μ', 'σ', 'νιν', 'σφε'}           # not οἱ, ἑ: the unaccented article and pronoun
SAY = {'φημί', 'ἠμί'}                                  # verbs of saying used parenthetically (ἔφη, ἦν δ᾽ ἐγώ)
DROPPED = collections.Counter()


def bad_unit(ws, all_ids):
    """why a unit is not a grammatical sentence on its own, or None (universal: works on any AGDT treebank)"""
    t = nfc(text_of(ws))
    if t in EXCLUDE:
        return 'excluded'
    if t.count('"') % 2:
        return 'quotation cut'
    if ONE_SPEAKER and len({w.get('speaker') for w in ws if not punct(w) and w.get('speaker')}) > 1:
        return 'two speakers'                           # a line two speakers share (antilabe), or a mis-cut sentence
    if any(w.get('gap') for w in ws):
        return 'gap or Latin in the text'               # an athetised line («{…}») inside the unit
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
    if np and bare(np[0]['form']).rstrip('᾽') in ENCLITIC and not re.search('[\u0301\u0342]', ud.normalize('NFD', np[0]['form'])):
        return 'cut or reported speech'               # starts with an unaccented enclitic: cut from a longer sentence
    if np and (bare(np[0]['form']).rstrip('᾽') in ('μεν', 'γαρ', 'ουν', 'δε', 'δ', 'νυ', 'ρα', 'ρ', 'αρ', 'κε', 'κεν', 'κ') + PROSE_POST
               or (bare(np[0]['form']) == 'αρα' and '\u0342' not in ud.normalize('NFD', np[0]['form']))):   # ἄρα, not ἆρα
        return 'cut or reported speech'               # starts with a postpositive particle («Μέν τοι ἐγὼν …»)
    if np and np[-1]['form'] in ('ἤ', 'ἢ', 'καί', 'καὶ', 'ἀλλά', 'ἀλλὰ', 'ἀλλ᾽', 'ὥσπερ', 'οἷον', 'ἐπεί', 'ἐπεὶ', 'ὅτι',
                                  'ὅτ᾽', 'ὅτε', 'οὕνεκα', 'ὄφρα', 'ὄφρ᾽', 'ἵνα', 'εἰ', 'εἴ', 'αἰ', 'αἴ', 'ὅπως', 'ὡς', 'ἠδέ', 'ἠδὲ', 'ἠδ᾽', 'ἠΰτε', 'ἠύτε', 'ἠΰτ᾽', 'ἠύτ᾽'):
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
    def uref(ws):                                       # drama: the line the unit itself starts at
        return next((w['line'] for w in ws if not punct(w) and w.get('line')), ref) if TRAGIC else ref
    return [(kind, uref(ws), ws, fn) for kind, ws in res]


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
            tx, vs = text_of(ws), text_of(ws, lines=True)
            UNITS.append(dict(kind=kind, ref=r, file=f, words=ws, n=n, text=tx,
                              lyric=TRAGIC and any(k.startswith('F:dor.') for w in ws for k in w_need(w)),
                              verse=vs if vs != tx and vs.replace(' ¦', '') == tx else ''))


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
    if u.get('lyric'):
        s += 1.5                                        # drama: a spoken line before a sung one, where there is one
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
    """the items a unit still needs: new words, idioms, and (--dialect) the features and epic forms of its words"""
    ck = in_core_chunk(u['words'])
    out = set()
    for w in u['words']:
        if w['id'] in ck or punct(w):
            continue
        if not lemma_known(w, taught):
            out.add(w['lemma'])
        out |= {k for k in w_need(w) if k not in taught and k not in KNOWN0}
    out |= {k for k, a, b in idioms_in(u['words']) if k not in taught}
    return out


# ------------------------------------------------------------------ greedy (indexed)
FLOOR = int((opt('--floor') or ['3'])[0])
TARGET = float((opt('--target') or ['95'])[0])
# --levels 95 98: the level a card belongs to is the first threshold the coverage has not yet reached when the card
# is taught (level 1 up to 95%: guided reading; level 2 up to 98%: independent reading; docs/DLC_PLAN.md §14)
LEVELS = [float(x) for x in (opt('--levels') or [str(TARGET)])]
TARGET = max(LEVELS + [TARGET])
tok_total = sum(SIG.values())
REQ = {}                                               # signature → the items it still waits for
REQSET = {}
BY_REQ = collections.defaultdict(list)
core_cov = 0
for sg, n in SIG.items():
    lem, nd = sg
    r = ({lem} if lem not in CORE and lem not in EXTRA else set()) | {k for k in nd if k not in KNOWN0}
    REQ[sg] = len(r)
    REQSET[sg] = frozenset(r)
    for k in r:
        BY_REQ[k].append(sg)
    if not r:
        core_cov += n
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
    cands = [l for l, us in single.items() if us and l not in taught and RAW[l] >= FLOOR]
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
    for sg in BY_REQ.get(item, ()):                     # tokens now readable: their word and their form are known
        REQ[sg] -= 1
        if not REQ[sg]:
            cov += SIG[sg]
    if item.startswith('C:'):
        k, a, b = next(x for x in idioms_in(u['words']) if x[0] == item)
        ws = u['words'][u['words'].index(a):u['words'].index(b) + 1]
        form, tag = ' '.join(x['form'] for x in ws if not x['form'].endswith('-')), ''
    elif item[:2] in ('F:', 'E:', 'X:'):
        w = next(w for w in u['words'] if item in w_need(w))
        form, tag = w['form'], w['postag']
    else:
        w = next(w for w in u['words'] if w['lemma'] == item or item in core_reads(w['form']))
        form, tag = w['form'], w['postag']
    sp = collections.Counter(w.get('speaker') or '' for w in u['words'] if not punct(w)).most_common(1)
    cards.append(dict(item=item, freq=RAW[item], ref=u['ref'], kind=u['kind'], text=u['text'], form=form,
                      tag=tag, file=u['file'], score=round(score(u), 1), level=level,
                      speaker=sp[0][0] if sp else '',    # GLAUx's speaker: in a narrated dialogue, the narrator
                      verse=u.get('verse', ''),
                      forms=' '.join('%s=%s' % (w['form'], '+'.join(sorted(w_need(w))))
                                     for w in u['words'] if w_need(w) - KNOWN0)))
    if len(cards) % 250 == 0:
        curve.append((len(cards), 100 * cov / tok_total))
    for i in by_lemma.get(item, ()):
        need[i].discard(item)
        if len(need[i]) == 1:
            single[next(iter(need[i]))].add(i)
    single.pop(item, None)

for x in opt('--why'):                                 # --why ITEM: what still blocks the units that have it
    us = sorted((len(need[i]), UNITS[i]['n'], i) for i in by_lemma.get(x, ()) if x in need[i])
    print('why %s: %d units; %s' % (x, len(us), '; '.join(
        '%s [%s]' % (UNITS[i]['text'][:70], ' '.join(sorted(need[i] - {x}))) for _, _, i in us[:12])), file=sys.stderr)

with open(OUT + '.cards.tsv', 'w', encoding='utf-8') as fo:
    fo.write('n\titem\tfreq\tref\tkind\tscore\tform\ttag\tgreek\tfile\tlevel\tspeaker\tverse\tforms\n')
    for i, c in enumerate(cards, 1):
        fo.write('%d\t%s\t%d\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%d\t%s\t%s\t%s\n' % (
            i, c['item'], c['freq'], c['ref'], c['kind'], c['score'], c['form'], c['tag'], c['text'], c['file'],
            c['level'], c['speaker'], c['verse'], c['forms']))
TOKS = []
for p in FREQ_FILES:
    for ref, words, fn in load(p):
        TOKS += [w for w in words if not punct(w) and not is_name(w['lemma'], w['postag'])]
tok_core = sum(1 for w in TOKS if known_tok(w, set())) / len(TOKS)
tok_pack = sum(1 for w in TOKS if known_tok(w, taught)) / len(TOKS)
left = sorted(((RAW[l], l) for l in RAW if not l.startswith('C:') and l not in CORE and l not in EXTRA and l not in taught
               and l not in KNOWN0), reverse=True)
with open(OUT + '.stats.txt', 'w', encoding='utf-8') as fo:
    msg = ('pack %s: %d units (%d sentences); sentences fully known after the core: %d; cards mined: %d\n'
           'author tokens (non-name words): %d; covered by the core: %.1f%%; by core + pack: %.1f%% (target %.0f%%, '
           'floor %d)\ntokens read as known (lemma or form): core %.1f%%, core + pack %.1f%%\ncoverage by cards: %s\nwords not reached (freq ≥ %d): %d; most frequent: %s\n'
           % (PACK, len(UNITS), sum(1 for u in UNITS if u['kind'] == 'S'), start_known, len(cards), tok_total,
              100 * core_cov / tok_total, 100 * cov / tok_total, TARGET, FLOOR, 100 * tok_core, 100 * tok_pack,
              ', '.join('%d: %.1f%%' % x for x in curve), FLOOR, sum(1 for f, l in left if f >= FLOOR),
              ', '.join('%s %d' % (l, f) for f, l in left[:30])))
    msg += 'units left out: %s\n' % ', '.join('%s %d' % kv for kv in DROPPED.most_common())
    once = [l for l, n in RAW.items() if n == 1 and l[:2] not in ('C:', 'F:', 'E:', 'X:') and l not in CORE and l not in EXTRA]
    twice = sum(RAW[l] for f, l in left if f >= FLOOR)
    msg += 'words used once: %d (%.1f%% of the tokens); tokens of the words not reached (freq ≥ %d): %d (%.1f%%)\n' % (
        len(once), 100 * len(once) / NTOT, FLOOR, twice, 100 * twice / NTOT)
    if BALANCE:                                         # each author's own coverage, after the core and each level
        upto = {lv: {c['item'] for c in cards if c['level'] <= lv} for lv in range(1, len(LEVELS) + 1)}
        for g in sorted(GSIG):
            cv = ['core %.1f%%' % (100 * sum(n for sg, n in GSIG[g].items() if not REQSET[sg]) / GTOT[g])]
            cv += ['level %d %.1f%%' % (lv, 100 * sum(n for sg, n in GSIG[g].items() if REQSET[sg] <= its) / GTOT[g])
                   for lv, its in upto.items()]
            msg += 'author %s: %d tokens; %s\n' % (g, GTOT[g], ', '.join(cv))
        for g in sorted(GSIG):                          # and card by card: where each author passes a threshold
            got, seen, line = sum(n for sg, n in GSIG[g].items() if not REQSET[sg]), set(), []
            wait = {sg: set(REQSET[sg]) for sg in GSIG[g] if REQSET[sg]}
            by = collections.defaultdict(list)
            for sg, r in wait.items():
                for k in r:
                    by[k].append(sg)
            for i, c in enumerate(cards, 1):
                for sg in by.get(c['item'], ()):
                    wait[sg].discard(c['item'])
                    if not wait[sg]:
                        got += GSIG[g][sg]
                if i % 500 == 0 or i == len(cards):
                    line.append('%d: %.1f%%' % (i, 100 * got / GTOT[g]))
            msg += 'author %s by cards: %s\n' % (g, ', '.join(line))
    fo.write(msg)
print(msg)
