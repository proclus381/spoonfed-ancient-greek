"""Cells and stems of core words that no card teaches but that follow from what the core teaches (the user,
2026-11-30: "which ones can be regularly derived when giving a remark to the scheme"):

  - the word's scheme, given its dictionary entry: ἄλλος, -η, -ο (like αὐτός) → ἄλλον is σοφόν's cell;
  - general rules the core teaches: a neuter's accusative is its nominative; the vocative plural is the nominative
    plural; a compound of εἰμί is εἰμί's form with the prefix (Smyth §426);
  - the principal parts in the word's dictionary entry (shown on the card that introduces the word).

Writes project/derived_cells.tsv (read by check2.py) and work/dictforms/not_derived.tsv (the cells that are rare,
poetic or not Attic, and the real items that get cards of their own).

usage: ATH_NODERIVE=1 .venv/bin/python -I work/dictforms/derive.py [PROBE_UNITS.tsv ...]
(ATH_NODERIVE=1: the checker must not apply the previous table while the candidates are collected)
Candidates: (1) every cell of every lemma-keyed word (check2.SPECIFIC), enumerated; (2) every form of every syllabus
word (generator, forms_extra, treebank lexicon) read alone against the core's known items; (3) the DLC probe's units."""
import collections
import os
import pickle
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import config as P  # noqa: E402
import check2 as K  # noqa: E402
import schemes as SCH  # noqa: E402

known = pickle.load(open(os.path.join(P.SCRATCH, 'core_known.pkl'), 'rb'))
DICT = {}
for line in open(os.path.join(P.PROJECT, 'dictforms.tsv'), encoding='utf-8'):
    if not line.startswith('#') and '\t' in line:
        a, b = line.rstrip('\n').split('\t', 1)
        DICT[K.nfc(a)] = K.nfc(b)

# regular words whose cells follow from a scheme the core teaches; (scheme, reason)
SCHEME = {
    'ἄλλος': ('Aοη', 'Smyth §335: like αὐτός (σοφός\'s endings, neuter ἄλλο)'),
    'ἐκεῖνος': ('Aοη', 'Smyth §333: -ος, -η, -ο (σοφός\'s endings, neuter ἐκεῖνο)'),
    'αὐτός': ('Aοη', 'σοφός\'s endings (neuter αὐτό)'),
    'ἑαυτόν': ('Aοη', 'σοφός\'s endings'), 'ἐμαυτόν': ('Aοη', 'σοφός\'s endings'),
    'σεαυτόν': ('Aοη', 'σοφός\'s endings'),
    'τοιοῦτος': ('οὗτος', 'Smyth §333: like οὗτος'), 'τοσοῦτος': ('οὗτος', 'Smyth §333: like οὗτος'),
    'πνεῦμα': ('3ματ', 'like σῶμα'), 'ὕδωρ': ('3ματ', 'Smyth §285: stem ὑδατ- (gen. ὕδατος), then like σῶμα'),
    'στῆθος': ('3εσn', 'like γένος'), 'ξίφος': ('3εσn', 'like γένος'), 'τέμενος': ('3εσn', 'like γένος'),
    'ὄρος': ('3εσn', 'like γένος'), 'ἄνθος': ('3εσn', 'like γένος'),
    'κρέας': ('3εσn', 'Smyth §264: σ-stem like γένος, with α (κρέως, κρέᾳ, κρέα)'),
    'νύξ': ('3κ', 'velar stem like φύλαξ (accent: Smyth §252)'),
    'ὗς': ('3υος', 'like ἰχθῦς'), 'πλείων': ('Aων', 'comparative like σώφρων (Smyth §293)'),
    'ὄψις': ('πόλις', 'like πόλις'), 'ἄστυ': ('πόλις', 'like πόλις, neuter (ἄστεως, ἄστει, ἄστη)'),
    'βασίλεια': ('1α', 'short α, gen. -ας: like the -α nouns of the 1st declension'),
    'μάχαιρα': ('1α', '-α, gen. -ας after ρ: 1st declension'),
    'κανοῦν': ('2n', 'contracted 2nd declension neuter (κανοῦ, κανῷ, κανᾶ, κανῶν, κανοῖς)'),
}
NEUT_O = {'ἄλλος', 'ἐκεῖνος'}
EIMI = {'πάρειμι', 'ἄπειμι', 'ἔξεστι', 'ἔνειμι', 'μέτειμι'}
CASE = {'n': 'nom', 'g': 'gen', 'd': 'dat', 'a': 'acc', 'v': 'voc'}

# not taught on purpose: not a form in Attic, rare, poetic, or a generator artifact; (pattern, reason)
EXCLUDE = [
    (r'^(Ζεύς|Πειραιεύς|ἰσχύς):.*\.p\.', 'no plural in use'),
    (r'^(εἷς|οὐδείς|μηδείς):.*\.p\.', 'no plural in use (οὐδένες rare)'),
    (r'^(τρεῖς|τέτταρες):.*\.s\.', 'plural only'),
    (r'^δύο:', 'δύο is indeclinable in Attic; δυοῖν is the dual (ending -οιν, ch. 30); δυσί, δυῶν are later or Ionic'),
    (r'^(ἑαυτόν|ἐμαυτόν|σεαυτόν|ἀλλήλων):nom\.', 'a reflexive / reciprocal pronoun has no nominative'),
    (r'^(ἐμαυτόν|σεαυτόν):.*\.p\.', 'plural is ἡμᾶς αὐτούς, ὑμᾶς αὐτούς (two words)'),
    (r'^ἀλλήλων:.*\.s\.', 'plural only'),
    (r'^(εἷς|οὐδείς|μηδείς|τίς|τις|ὅστις|πᾶς|ἅπας|τρεῖς|τέτταρες|πλείων|αὐτός|οὗτος|ἐκεῖνος|ἄλλος|ὅς|πρᾷος|τοιοῦτος|τοσοῦτος|ἀλλήλων):voc\.',
     'no vocative in use'),
    (r'^(ναῦς|πούς|χείρ|νύξ|ὄψις|ἰσχύς|ὗς|λαγώς|Πειραιεύς):voc\.s', 'rare vocative (PARADIGM_COVERAGE.md)'),
    (r'^ὅδε:', 'no keys: article + δε (check2.NOKEY)'),
    (r'^πῦρ:.*\.p\.', 'the plural τὰ πυρά is 2nd declension (2n keys)'),
    (r'^πόσις:', 'πόσις "husband" is poetic (πόσιος …)'),
    (r'^ὄναρ:(gen|dat)|^ὄναρ:.*\.p\.', 'ὄναρ has only nom. and acc. sg. in Attic; the other cases come from ὄνειρος'),
    (r'^σύ:voc\.p|^ὅς:voc', 'rare or no vocative'),
    (r'^φημί:pptc', 'φάς, φᾶσα is poetic and Ionic; Attic prose says φάσκων (Smyth §783): the Herodotus pack'),
    (r'^φημί:pm', 'φαθί, φάτω: rare'),
    (r'^οἶδα:rm3p$', 'card: ἴστων (ch. 31)'),
    (r'^χρή:(ps|pptc|fi)', 'χρῇ, χρεών: rare'),
    (r'^ἄγω:A', 'generator artifact: ἀπηγαγόμην read as a second aorist key of ἄγω (PARADIGM_COVERAGE.md)'),
    (r'^Vp[am][imο]*μ|^Vi[am]iμ|^Vpaptcμ|^Vpainfμ', 'generator artifact: δύναμαι conjugated as a contract verb'),
    (r'^εἰμί:pm3p$', 'card: ἔστων (ch. 31)'),
    (r'^εἶμι:pm3p$', 'card: ἰόντων (ch. 31)'), (r'^εἶμι:pm3s$', 'card: ἴτω (ch. 31)'),
    (r'^Ζεύς:voc\.s', 'shown since ch. 2 («Ἵλεως ἴσθι, ὦ Ζεῦ»), read as the name'),
    (r'^εἰμί:fo', 'future optative: one item (PARADIGM_COVERAGE.md)'),
]


def gender_variants(sc, case_num, g):
    out = [sc + ':' + case_num + ('.' + g if g else ''), sc + ':' + case_num]
    for gg in ('mfn', 'mn', 'mf', 'm', 'f', 'n'):
        if g and set(g) <= set(gg):
            out.append('%s:%s.%s' % (sc, case_num, gg))
    return out


PERI = {'Vrmiκ': ('Vrmptc', 'εἰμί:pi'), 'Vlmiκ': ('Vrmptc', 'εἰμί:ii'), 'Vras': ('Vraptc.mn', 'εἰμί:ps'),
        'Vrao': ('Vraptc.mn', 'εἰμί:po'), 'Vrms': ('Vrmptc', 'εἰμί:ps'), 'Vrmo': ('Vrmptc', 'εἰμί:po')}


def derive(x, depth=0):
    """→ (replacement items as a string, reason) or None"""
    lemma, _, rest = x.partition(':')
    parts = rest.split('.')
    if lemma in PERI and rest:
        a, b = PERI[lemma]
        if a in known and b + rest in known:
            return '%s %s%s' % (a, b, rest), ('Smyth §599: the perfect participle with a form of εἰμί (periphrastic); '
                                               'the rare simple forms take the same endings on the perfect stem')
    if lemma == 'ὅστις' and len(parts) >= 3:
        a = 'ὅς:' + rest
        b = next((k for k in gender_variants('τις', parts[0] + '.' + parts[1], parts[2]) if k in known), None)
        if a not in known and parts[2] == 'n' and parts[0] in ('nom', 'acc'):
            a = 'ὅς:nom.%s.n' % parts[1]
        if a in known and b:
            return '%s %s' % (a, b), 'ὅστις = ὅς + τις, both declined (ὅ τι, αἷστισι)'
    if lemma in K.SYL and len(parts) >= 2 and parts[0] in CASE.values():
        case, num = parts[0], parts[1]
        g = parts[2] if len(parts) > 2 else ''
        if case == 'nom' and num == 's' and (lemma in K.SPECIFIC3 or g == 'n'):
            if g == 'n' and lemma in ('τίς', 'τις'):
                pass
            else:
                return '', 'the nominative singular is the citation form (the word itself)'
        if case == 'voc' and num == 'p':
            for k in gender_variants(lemma, 'nom.p', g):
                if k in known:
                    return k, 'the vocative plural is the nominative plural'
            if depth == 0:
                d = derive('%s:nom.p.%s' % (lemma, g), 1)
                if d:
                    return d[0], 'the vocative plural is the nominative plural; ' + d[1]
        if case == 'nom' and g == 'n':
            for k in gender_variants(lemma, 'acc.' + num, g):
                if k in known:
                    return k, 'a neuter\'s nominative is its accusative'
        if case == 'acc' and g == 'n':
            if num == 's' and lemma not in NEUT_O:
                for k in gender_variants(lemma, 'nom.s', g):
                    if k in known:
                        return k, 'a neuter\'s accusative is its nominative'
                if lemma in SCHEME and SCHEME[lemma][0] in ('3εσn', '3ματ', '2n'):
                    return '%s:acc.s' % SCHEME[lemma][0], 'a neuter\'s accusative is its nominative (%s)' % SCHEME[lemma][1]
                if K.SYL.get(lemma) and lemma not in SCHEME:
                    return '', 'a neuter\'s accusative is its nominative (the citation form)'
            if num == 'p':
                for k in gender_variants(lemma, 'nom.p', g):
                    if k in known:
                        return k, 'a neuter\'s accusative is its nominative'
        if lemma == 'βοῦς' and g == 'f':
            k = 'βοῦς:%s.%s.m' % (case, num)
            if k in known:
                return k, 'βοῦς is ὁ, ἡ: the cow has the ox\'s forms'
        if lemma in SCHEME:
            sc, why = SCHEME[lemma]
            if lemma in NEUT_O and num == 's' and g == 'n' and case in ('nom', 'acc'):
                return 'αὐτός:%s.s.n' % case, why
            if lemma == 'πρᾷος':
                pass
            for k in gender_variants(sc, case + '.' + num, g if sc not in ('3εσn', '3ματ', '3κ', '3υος', '1α', '2n') else ''):
                if k in known:
                    return k, why
            if sc == 'πόλις':
                k = 'πόλις:%s.%s.f' % (case, num)
                if k in known:
                    return k, why
        if lemma == 'πρᾷος':
            sc = 'Aοη' if num == 's' and g in ('m', 'n', 'mn') else 'Aυς'
            for k in gender_variants(sc, case + '.' + num, g):
                if k in known:
                    return k, 'Smyth §311: πρᾷος, πρᾳεῖα, πρᾷον: masc./neut. sg. like σοφός, the rest like ἡδύς'
    if lemma in EIMI and rest:
        k = 'εἰμί:' + rest.replace('ai3p', 'ii3p')
        if k in known:
            return k, 'compound of εἰμί: εἰμί\'s form with the prefix (Smyth §426)'
    if lemma == 'φημί' and rest.startswith('-s'):
        return 'ἵστημι:pas', 'φῶ, φῇς, φῇ: the subjunctive of the -μι verbs (στῶ, θῶ), Smyth §783'
    if lemma == 'φημί' and rest.startswith('fi'):
        return 'Vfai:' + rest[2:], 'fut. φήσω, given in the dictionary entry'
    if lemma == 'οἶδα' and rest.startswith('fi'):
        return 'S:οἶδα~fut Vfmi:' + rest[2:], 'fut. εἴσομαι: a stem of its own (card), then the future middle endings'
    if lemma == 'εἰμί' and rest == 'pm3s':
        return 'L:ἔστω', 'ἔστω "let it be" (ch. 8) is the 3rd sg. imperative of εἰμί'
    if lemma == 'εἰμί' and rest == 'fptc.f':
        return 'εἰμί:fptc.mn', 'ἐσόμενος, -η, -ον: the -μενος participle'
    if lemma == 'δεῖ' and rest == 'pinf':
        for k in ('Vpainfε', 'Vpainf'):
            if k in known:
                return k, 'δεῖν: the infinitive of a contract verb in -έω (δέ-ειν)'
    if x in ('S:καταχέω', 'S:προχέω', 'S:ἐγχέω'):
        return 'S:χέω', 'the aorist of χέω, ἔχεα (card), with the prefix'
    if x.startswith('S:'):
        lm = x[2:].split('~')[0]
        if lm in K.SYL and lm in DICT:
            return '', 'principal part in the dictionary entry: ' + DICT[lm]
    if x.startswith('L:') and re.search('ως$', K.bare(x[2:]).replace('σ', 'ς')) and x[2:] not in K.SYL \
            and x[2:] not in ('σῶς',):
        adv = K.bare(x[2:])
        for l in K.SYL:
            gp = K.lemma_forms(l).get('a-p---mg-')
            if gp and K.bare(gp)[:-1] + 'σ' == adv and 'L:' + l in known:
                return 'L:%s X:adv-ως' % l, 'Smyth §343: adverb of manner from the gen. pl. of %s' % l
    return None


def expected():
    """every cell of every lemma-keyed word"""
    out = set()

    def gend(l):
        g = collections.Counter()
        for t in K.lemma_forms(l):
            if t[6] in 'mfn':
                g[t[6]] += 1
        for f, al in K.LEX.items():
            for lm, t, n in al:
                if lm == l and t[6] in 'mfn':
                    g[t[6]] += n
        return [x for x in 'mfn' if g[x] > 0.05 * sum(g.values())] or ['m']
    for l in sorted((K.SPECIFIC | {'ἐκεῖνος'}) & set(K.SYL)):
        kl = K.KEYLEMMA.get(l, l)
        if kl != l or l in K.NOKEY:
            continue
        if l in ('ἐγώ', 'σύ', 'ἕ', 'σφεῖς'):
            continue
        gs = gend(l)
        nouny = len(gs) == 1 or l in K.SPECIFIC3
        for c in 'ngdav':
            for n in 'sp':
                for gg in gs:
                    if nouny and c == 'n' and n == 's' or not nouny and c == 'n' and n == 's' and gg == 'm':
                        continue
                    m = SCH.lemma_genders(kl, c, n, gg) or gg
                    case = 'nom' if gg == 'n' and c == 'v' else CASE[c]
                    out.add('%s:%s.%s.%s' % (kl, case, n, m))
    return out


def candidates():
    out = set(x for x in expected() if x not in known)
    forms = collections.defaultdict(set)
    for f, lst in K.GEN.items():
        for l, t in lst:
            if l in K.SYL:
                forms[l].add(K.nfc(f))
    for f, al in K.EXTRA.items():
        for a in al:
            if len(a) == 2 and a[0] in K.SYL:
                forms[a[0]].add(K.nfc(f))
    for f, al in K.LEX.items():
        for l, t, n in al:
            if l in K.SYL and '|hdt' not in t:
                forms[l].add(K.nfc(f))
    for l, fs in forms.items():
        for f in fs:
            if f[:1].isupper() and not l[:1].isupper():
                continue
            it, _, _, pr = K.card_items(f, known, 32)
            out |= {x for x in it if x not in known and not K.DUAL_RE.search(x)}
    for path in sys.argv[1:]:
        for line in open(path, encoding='utf-8'):
            p = line.rstrip('\n').split('\t')
            if len(p) == 5 and p[0] == 'S':
                out |= {x for x in p[3].split() if x and not x.startswith('U:')}
    core = lambda x: x.split(':')[0] in K.SYL or x.startswith('S:') and x[2:].split('~')[0] in K.SYL or \
        x.startswith('L:') and K.bare(x).endswith('ωσ') or x.startswith('V')  # noqa: E731
    return sorted(x for x in out if core(x))


rows, excluded, unresolved = [], [], []
for x in candidates():
    why = next((r for p, r in EXCLUDE if re.search(p, x)), None)
    if why:
        excluded.append((x, why))
        continue
    d = derive(x)
    if d:
        rows.append((x,) + d)
    elif x.startswith(('L:', 'V')) and not x.split(':')[1:] or x.startswith('L:'):
        continue                                           # a new word (DLC), not a core cell
    else:
        unresolved.append(x)
with open(os.path.join(P.PROJECT, 'derived_cells.tsv'), 'w', encoding='utf-8') as fo:
    fo.write('# key\tread as (empty: known through the dictionary entry)\twhy  (work/dictforms/derive.py; '
             'docs/DICTIONARY_ENTRIES.md)\n')
    for r in rows:
        fo.write('\t'.join(r) + '\n')
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'not_derived.tsv'), 'w', encoding='utf-8') as fo:
    fo.write('# key\twhy it is not taught or derived (cards: the real items)\n')
    for r in excluded + [(x, 'UNRESOLVED') for x in unresolved]:
        fo.write('\t'.join(r) + '\n')
print('derived:', len(rows), ' excluded:', len(excluded), ' unresolved:', len(unresolved))
print(' '.join(unresolved))
