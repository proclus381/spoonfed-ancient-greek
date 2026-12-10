"""Build a DLC pack (apkg) from the mined cards and their review (docs/DLC_PLAN.md §3.4).

usage: .venv/bin/python work/dlc/build_pack.py PACK "Author" CARDS.tsv REVIEW.tsv [REVIEW.tsv ...] OUT_DIR
           [--level N | --both] [--max N]
  --level N: one level's apkg (…_<Author>_1_Guided_reading.apkg), its deck "DLC::<Author> 1 · Guided reading (95%)".
  --both: one apkg for the pack (…_<Author>.apkg), the levels as subdecks: "DLC::<Author>::1 · Guided reading (95%)"
          and "DLC::<Author>::2 · Independent reading (98%)", under a parent deck "DLC::<Author>".
  CARDS.tsv: work/dlc/mine.py output (n, item, freq, ref, kind, score, form, tag, greek)
  REVIEW.tsv: n, english, gloss, entry, flag, note (only cards with a review row are built)
  Optional TAGFIX.tsv in the review: a note "tag fix: … (v3piia)" sets the form's tag.

- The note type is the core's own ("Spoonfed Ancient Greek", same ID, fields, templates and CSS, read from
  project/build.py), so a pack changes nothing in the core.
- Deck "Spoonfed Ancient Greek DLC::<Author>". GUID = hash(pack, item): stable however the sentence changes.
- Tags: dlc::<pack>, item::L_<lemma> (the key the sync add-on reads), flag::<flag> for cards marked in review.
- Audio: the clip name the ai33 kit uses (athv_ + sha1 of the monotonic text); OUT_DIR/audio_manifest.tsv lists
  them (OUT_DIR/audio_manifest_<level>.tsv). The user makes the clips with the kit:
  `python3 audio_kit/generate.py all --manifest work/dlc/xen/out/audio_manifest_2.tsv`; then rebuild with
  AUDIO_EMBED=audio_kit/audio to put them inside the apkg.
- Listening card at the note's position, its Cloze card three notes later (as in the core)."""
import ast
import hashlib
import html
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unicodedata as ud
import zipfile

import genanki

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'project'))
from mono import modern  # noqa: E402

args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and sys.argv[i - 1] not in ('--max', '--level')]
PACK, AUTHOR, CARDS = args[0], args[1], args[2]
REVIEWS, OUT = args[3:-1], args[-1]
MAX = int(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 10 ** 6
LEVEL = int(sys.argv[sys.argv.index('--level') + 1]) if '--level' in sys.argv else 0
BOTH = '--both' in sys.argv                            # one apkg, the levels as subdecks (2026-12-03)
# the levels of every pack, by the share of the author's words a reader then knows (docs/DLC_PLAN.md §14)
LEVEL_NAME = {1: ('Guided reading', 95), 2: ('Independent reading', 98)}
STATS_F = os.path.join(os.path.dirname(CARDS), PACK + '.stats.txt')          # written by mine.py
STATS = open(STATS_F, encoding='utf-8').read() if os.path.exists(STATS_F) else ''
m = re.search(r'by core \+ pack: ([\d.]+)%', STATS)
if m and round(float(m.group(1))) < 98:                 # a pack that cannot reach 98% says what it does reach
    LEVEL_NAME[2] = (LEVEL_NAME[2][0], round(float(m.group(1))))             # Tragedy: 96% (words used once)
os.makedirs(OUT, exist_ok=True)
nfc = lambda s: ud.normalize('NFC', s)  # noqa: E731

# ------------------------------------------------------------------ the core's note type, unchanged
src = open(os.path.join(ROOT, 'project', 'build.py'), encoding='utf-8').read()
tree = ast.parse(src)
consts = {}
for node in tree.body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], 'id', '') in ('CSS', 'BACK_INFO', 'UNUSED'):
        consts[node.targets[0].id] = ast.literal_eval(node.value)
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], 'id', '') == 'FIELDS':
        FIELDS_NODE = node.value                         # the core's fields and their editor settings
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], 'id', '') == 'MODEL':
        TEMPLATES_NODE = next(k.value for k in node.value.keywords if k.arg == 'templates')   # the core's templates
CSS, BACK_INFO = consts['CSS'], consts['BACK_INFO']
FIELDS = eval(compile(ast.Expression(FIELDS_NODE), 'build.py', 'eval'), {'UNUSED': consts['UNUSED']})
TEMPLATES = eval(compile(ast.Expression(TEMPLATES_NODE), 'build.py', 'eval'), {'BACK_INFO': BACK_INFO})
MODEL = genanki.Model(
    1846207541, 'Spoonfed Ancient Greek',
    fields=[dict(f) for f in FIELDS],                    # the core's own, settings included
    templates=[dict(t) for t in TEMPLATES],              # read from build.py, so they never drift apart
    css=CSS, sort_field_index=0)
assert "1846207541, 'Spoonfed Ancient Greek'," in src, 'the core note type changed: update build_pack.py'

DECK_IDS = {'xen': 1846207610, 'pl': 1846207620, 'hdt': 1846207630, 'hom': 1846207640, 'trag': 1846207650}
if LEVEL:
    lname, lpct = LEVEL_NAME[LEVEL]
    DECK_NAME = 'Spoonfed Ancient Greek DLC::%s %d · %s (%d%%)' % (AUTHOR, LEVEL, lname, lpct)
else:
    DECK_NAME = 'Spoonfed Ancient Greek DLC::%s' % AUTHOR
SUBDECK = {lv: 'Spoonfed Ancient Greek DLC::%s::%d · %s (%d%%)' % (AUTHOR, lv, nm, pc) for lv, (nm, pc) in LEVEL_NAME.items()}
ABBR = {'xen': 'Xen. An.', 'pl': 'Pl.', 'hom': 'Hom.', 'hdt': 'Hdt.'}
PLATO = ['Euthphr.', 'Ap.', 'Cri.', 'Phd.', 'Cra.', 'Tht.', 'Soph.', 'Plt.', 'Prm.', 'Phlb.', 'Symp.', 'Phdr.', 'Alc. 1', 'Alc. 2', 'Hipparch.', 'Amat.', 'Thg.', 'Chrm.', 'La.', 'Lys.', 'Euthd.', 'Prt.', 'Grg.', 'Men.', 'Hp. mai.', 'Hp. mi.', 'Ion', 'Menex.', 'Clit.', 'Rep.', 'Ti.', 'Criti.', 'Min.', 'Leg.', 'Epin.', 'Ep.']
WORKS_PL = {'0059-%03d' % (i + 1): 'Pl. ' + w for i, w in enumerate(PLATO)}   # Stephanus refs: Pl. Rep. 431e
WORKS = {'0032-001': 'Xen. Hell.', '0032-002': 'Xen. Mem.', '0032-003': 'Xen. Oec.', '0032-004': 'Xen. Symp.',
         '0032-005': 'Xen. Apol.', '0032-006': 'Xen. An.', '0032-007': 'Xen. Cyr.', '0032-008': 'Xen. Hier.',
         '0032-009': 'Xen. Ages.', '0032-010': 'Xen. Lac.', '0032-011': 'Xen. Vect.', '0032-012': 'Xen. Eq. Mag.',
         '0032-013': 'Xen. Eq.', '0032-014': 'Xen. Cyn.'}
WORKS.update(WORKS_PL)
WORKS.update({'0012-001': 'Hom. Il.', '0012-002': 'Hom. Od.'})              # book.line: Hom. Il. 1.1
WORKS.update({'0016-001': 'Hdt.'})                                           # book.chapter.section: Hdt. 1.1.1
AESCH = ['Supp.', 'Pers.', 'PV', 'Sept.', 'Ag.', 'Cho.', 'Eum.']             # line numbers: Aesch. Ag. 1
SOPH = ['Trach.', 'Ant.', 'Aj.', 'OT', 'El.', 'Phil.', 'OC']
EUR = ['Cyc.', 'Alc.', 'Med.', 'Heracl.', 'Hipp.', 'Andr.', 'Hec.', 'Supp.', 'HF', 'Ion', 'Tro.', 'El.', 'IT', 'Hel.',
       'Phoen.', 'Or.', 'Bacch.', 'IA', 'Rhes.']
for tlg, who, plays in (('0085', 'Aesch.', AESCH), ('0011', 'Soph.', SOPH), ('0006', 'Eur.', EUR)):
    WORKS.update({'%s-%03d' % (tlg, i + 1): '%s %s' % (who, w) for i, w in enumerate(plays)})
# a pack of several authors: who they are, and "their … them" for "his … him" in the deck descriptions
SEVERAL = {'trag': 'Aeschylus, Sophocles and Euripides'}

# ------------------------------------------------------------------ grammar of a form, for the hint
TENSE = {'p': 'present', 'i': 'imperfect', 'a': 'aorist', 'f': 'future', 'r': 'perfect', 'l': 'pluperfect',
         't': 'future perfect'}
MOOD = {'i': '', 's': 'subjunctive', 'o': 'optative', 'm': 'command', 'n': 'infinitive', 'p': 'participle'}
VOICE = {'a': '', 'm': 'middle', 'p': 'passive', 'e': 'middle/passive'}
CASE = {'n': 'nom.', 'g': 'gen.', 'd': 'dat.', 'a': 'acc.', 'v': 'voc.'}
NUM = {'s': 'sg.', 'p': 'pl.', 'd': 'dual'}
GEN = {'m': 'masc.', 'f': 'fem.', 'n': 'neut.'}
PERS = {'1s': 'I …', '2s': 'you (sg.) …', '3s': 'he / she / it …', '1p': 'we …', '2p': 'you (pl.) …',
        '3p': 'they …'}


def tag_label(tag):
    pos, pers, num, tense, mood, voice, gen, case, deg = (tag + '---------')[:9]
    if pos == 'v':
        tv = ' '.join(x for x in (TENSE.get(tense, ''), VOICE.get(voice, '')) if x)
        if mood == 'n':
            return ', '.join(x for x in ('infinitive', tv) if x)
        if mood == 'p':
            return ', '.join(x for x in ('participle', tv, ' '.join(x for x in (CASE.get(case, ''), NUM.get(num, ''),
                                                                             GEN.get(gen, '')) if x)) if x)
        rest = ' '.join(x for x in (TENSE.get(tense, ''), MOOD.get(mood, ''), VOICE.get(voice, '')) if x)
        return '%s — %s' % (PERS.get(pers + num, ''), rest) if pers + num in PERS else rest
    if pos in 'napml' and case in CASE:              # l: the article (epic τοί, ταί)
        g = GEN.get(gen, '') if pos != 'n' else ''
        d = {'c': ', comparative', 's': ', superlative'}.get(deg, '')
        return ' '.join(x for x in (CASE[case], NUM.get(num, ''), g) if x) + d
    return ''


GREEK_RE = re.compile('[\u0370-\u03ff\u1f00-\u1fff]')


def bare_w(w):
    """accent-, breathing- and movable-ν-insensitive form, to tell an adverb from its adjective's lemma"""
    b = ''.join(ch for ch in ud.normalize('NFD', w.lower()) if not ud.combining(ch)).replace('ς', 'σ')
    return b[:-1] if b.endswith('ν') and b[:-1].endswith(('ι', 'ε')) else b


def clean_gloss(g):
    """the gloss for the hint, without the Greek it quotes (it would give the answer away)"""
    out = re.sub(r'\s*\([^()]*[\u0370-\u03ff\u1f00-\u1fff][^()]*\)', '', g)
    out = re.sub(r'[;,]?\s*[^;,]*[\u0370-\u03ff\u1f00-\u1fff][^;,]*', '', out).strip(' ;,')
    return out or re.sub(r'\s*\S*[\u0370-\u03ff\u1f00-\u1fff]\S*', '', g).strip(' ;,')   # never Greek in a hint


# ------------------------------------------------------------------ cards
rows = [l.rstrip('\n').split('\t') for l in open(CARDS, encoding='utf-8')]
head, rows = rows[0], rows[1:]
cards = {int(r[0]): dict(zip(head, r)) for r in rows}
review = {}
by_key = {(c['item'], nfc(c['greek'])): n for n, c in cards.items()}
for p in REVIEWS:
    rr = [l.rstrip('\n').split('\t') for l in open(p, encoding='utf-8')]
    for r in rr[1:]:
        r += [''] * (len(rr[0]) - len(r))
        d = dict(zip(rr[0], r))
        if 'item' in d:                       # keyed by word and sentence: survives re-mining
            n = by_key.get((d['item'], nfc(d['greek'])))
            if n is not None:
                review[n] = d
        else:
            review[int(d['n'])] = d
WORD = re.compile(r"[Ͱ-Ͽἀ-῿̀-ͯ᾽']+")


def acute(s):
    return nfc(ud.normalize('NFD', s).replace('\u0300', '\u0301')).lower()


def mark(greek, form, kind):
    """the new word in red (Greek field) / blanked (cloze) / red answer"""
    m = None
    if ' ' in form:                                  # an idiom: the whole phrase
        m = re.search(re.escape(nfc(form)), nfc(greek), re.I)
    for x in ([] if m else WORD.finditer(greek)):
        if nfc(x.group(0)).lower() == nfc(form).lower():
            m = x
            break
    for x in ([] if m else WORD.finditer(greek)):    # the unit ends at this word: its grave is an acute in the sentence
        if acute(x.group(0)) == acute(form):
            m = x
            break
    if not m:
        return None
    a, b = m.span()
    w = html.escape(greek[a:b])
    inner = {'hl': '<span class="new">%s</span>' % w, 'blank': '<span class="cloze">[…]</span>',
             'ans': '<span class="new">%s</span>' % w}[kind]
    return html.escape(greek[:a]) + inner + html.escape(greek[b:])


OTHER = {}                       # item -> level in each other pack: work/dlc/<p>/<p>.cards.tsv (any pack, any order)
for d in sorted(os.listdir(os.path.join(ROOT, 'work', 'dlc'))):
    f = os.path.join(ROOT, 'work', 'dlc', d, d + '.cards.tsv')
    if d != PACK and os.path.exists(f):
        rows = [l.split('\t') for l in open(f, encoding='utf-8').read().splitlines() if l.strip()]
        h = rows[0]
        OTHER[d] = {r[h.index('item')]: (r[h.index('level')] if 'level' in h else '') or '1' for r in rows[1:]}
NOT_SAME = set()                # work/dlc/not_same.tsv: item, pack, pack — one key, two words (φῶς "light", φώς "man"):
f = os.path.join(ROOT, 'work', 'dlc', 'not_same.tsv')          # no also:: tag between those two packs
if os.path.exists(f):
    for l in open(f, encoding='utf-8').read().splitlines():
        q = l.split('\t')
        if len(q) == 3 and not l.startswith('#'):
            NOT_SAME |= {(q[0], q[1], q[2]), (q[0], q[2], q[1])}
GUID_KEEP = {}                  # work/dlc/<pack>/guid_keep.tsv: new item key → the key a released version had, whose
f = os.path.join(ROOT, 'work', 'dlc', PACK, 'guid_keep.tsv')   # note ID the item keeps (renamed or merged lemmas)
if os.path.exists(f):
    GUID_KEEP = dict(l.split('\t')[:2] for l in open(f, encoding='utf-8').read().splitlines()
                     if l.strip() and not l.startswith('#'))
SYN_HINT = {}                   # work/dlc/<pack>/cloze_glosses.tsv: a word whose gloss would fit a synonym gets a hint
f = os.path.join(ROOT, 'work', 'dlc', PACK, 'cloze_glosses.tsv')   # gloss that names its own shade (DLC_PLAN §28)
if os.path.exists(f):
    SYN_HINT = dict(l.split('\t')[:2] for l in open(f, encoding='utf-8').read().splitlines()
                    if l.strip() and not l.startswith('#'))
notes, keys, manifest, missing = [], {}, {}, []
note_level, manifest_level = {}, {1: {}, 2: {}}
BASE = 100
for n in sorted(k for k in cards if k in review and (not LEVEL or int(cards[k].get('level') or 1) == LEVEL))[:MAX]:
    c, rv = cards[n], review[n]
    tag = c['tag']
    m = re.search(r'tag fix: .*\(([a-z][\w-]{8})\)', rv.get('note', ''))
    if m:
        tag = m.group(1)
    greek = nfc(c['greek'])
    shown = nfc(c.get('verse') or '') or greek            # verse: a line break where each verse line ends (Homer)
    hl, blank, ans = (mark(shown, c['form'], k) for k in ('hl', 'blank', 'ans'))
    if hl is not None and shown != greek:
        hl, blank, ans = (x.replace(' ¦ ', '<br>').replace(' ¦', '<br>') for x in (hl, blank, ans))
    if hl is None:
        missing.append(n)
        continue
    t = modern(greek)
    fn = 'athv_%s.mp3' % hashlib.sha1(t.encode()).hexdigest()[:12]
    manifest[fn] = t
    lv = int(c.get('level') or 1)
    manifest_level[lv][fn] = t
    gl = tag_label(tag)
    if not gl and tag[:1] == 'd' and (bare_w(c['form']) != bare_w(c['item']) or tag[8:9] in ('c', 's')):
        gl = {'c': 'comparative adverb', 's': 'superlative adverb'}.get(tag[8:9], 'adverb')   # ἐρρωμένως from ἐρρωμένος
    hg = SYN_HINT.get('L:' + c['item']) or clean_gloss(rv['gloss'])
    hint = '(%s%s)<br>%s' % (html.escape(hg), ' — ' + gl if gl else '', html.escape(rv['english']))
    new = '<span class="gr">%s</span> — %s' % (html.escape(rv['entry']), html.escape(rv['gloss']))
    notes_f = html.escape(re.sub(r'^tag fix: [^()]*\([a-z][\w-]{8}\)(; )?', '', rv.get('note', '')))   # the fix is for the hint only
    work = os.path.splitext(c.get('file', ''))[0]
    ref = '%s %s' % (WORKS.get(work) or ABBR.get(PACK, PACK), c['ref'])
    if PACK in SEVERAL and c.get('speaker'):            # drama: who speaks — Eur. Med. 706 (Μήδεια)
        ref += ' (%s)' % c['speaker']
    key =c['item'] if c['item'][:2] in ('C:', 'F:', 'E:', 'X:') else 'L:' + c['item']   # F: feature, E: a word's epic forms
    item = key.replace(':', '_', 1).replace(' ', '_')
    tags = ['dlc::' + PACK, 'item::' + item] + (['flag::' + rv['flag']] if rv.get('flag') and rv['flag'] != 'ok' else [])
    tags += ['also::%s::%s' % (o, OTHER[o][c['item']]) for o in sorted(OTHER)
             if c['item'] in OTHER[o] and (c['item'], PACK, o) not in NOT_SAME]   # §3.3
    g = genanki.guid_for('spoonfed-dlc', PACK, GUID_KEEP.get(key, key))
    note = genanki.Note(model=MODEL, guid=g, tags=tags,
                        fields=['%s%04d' % (PACK, n), hl, '[sound:%s]' % fn, html.escape(rv['english']), new, notes_f,
                                blank, ans, hint, '', '', '', html.escape(ref), '%s · words' % AUTHOR, greek])
    if LEVEL or BOTH:
        note.tags.append('level::%d' % (LEVEL or lv))
    notes.append(note)
    note_level[g] = lv
    i = len(notes) - 1
    keys[g] = {0: BASE + i * 10, 1: BASE + (i + 3) * 10 + 5}

name = 'Spoonfed_Ancient_Greek_DLC_%s%s.apkg' % (AUTHOR.replace(' ', '_'),
                                                 '_%d_%s' % (LEVEL, LEVEL_NAME[LEVEL][0].replace(' ', '_')) if LEVEL else '')
m = re.search(r'covered by the core: ([\d.]+)%', STATS)
CORE = ' (the core deck alone gives about %d%%)' % round(float(m.group(1))) if m else ''   # Homer 62%, Xenophon 90%
path = os.path.join(OUT, name)
LEVEL_DESC = {
    1: 'Level 1, <b>Guided reading</b>: after it you know about 95%% of the words of all of %s\'s works' + CORE.replace('%', '%%') +
       '. One word in twenty is still new: you can read him with a glossary or a commentary at hand.',
    2: 'Level 2, <b>Independent reading</b>: after it you know about 98%% of the words of all of %s\'s works. One '
       'word in fifty is new, few enough to guess from context: you can read him on your own, without a dictionary. '
       'Do level 1 first.'}
DESC = ('Spoonfed Ancient Greek DLC: %s, in his own words. Every sentence brings one new word or idiom; everything '
        'else comes from the core deck or earlier cards of this pack. Where a word\'s meaning would fit a synonym you '
        'know, the Cloze hint names its own shade; if you wrote a synonym that fits the sentence, grade <i>Hard</i>, not '
        '<i>Again</i>.' % AUTHOR)
if PACK in SEVERAL:                                    # Tragedy: three poets
    who = SEVERAL[PACK]
    LEVEL_DESC = {lv: t.replace("all of %s\'s works", 'all the surviving plays of ' + who.replace('%', '%%'))
                  .replace('read him', 'read them') + '%.0s' for lv, t in LEVEL_DESC.items()}
    # each poet's own figure (mine.py --balance counts the poets equally; Aeschylus stays behind the other two)
    POET = {'0085': 'Aeschylus', '0011': 'Sophocles', '0006': 'Euripides'}
    per = {t: (round(float(a)), round(float(b))) for t, a, b in
           re.findall(r'^author (\d{4}): .*?level 1 ([\d.]+)%, level 2 ([\d.]+)%', STATS, re.M)}
    each = lambda i: ', '.join('%s %d%%%%' % (POET[t], per[t][i]) for t in POET if t in per)  # noqa: E731
    if per:
        LEVEL_DESC[1] = LEVEL_DESC[1].replace('. One word in twenty', ': %s. One word in twenty' % each(0))
    if per and LEVEL_NAME[2][1] < 98:
        LEVEL_DESC[2] = ('Level 2, <b>Independent reading</b>: every other word the three poets use at least twice that '
                         'a sentence can teach on its own. After it you know about %d%%%% of their words (%s). Most of the '
                         'rest are words that occur once in all of tragedy, above all in the choral songs and in '
                         'Aeschylus: those a commentary explains. Do level 1 first.%%.0s' % (LEVEL_NAME[2][1], each(1)))
    DESC = DESC.replace('%s, in his own words' % AUTHOR, '%s (%s), in their own words' % (AUTHOR, who)) \
        .replace('one new word or idiom', 'one new word, form or idiom')
if PACK == 'hdt':                                      # one work; Ionic forms are items of their own
    LEVEL_DESC = {lv: t.replace("all of %s\'s works", 'the whole of the <i>Histories</i>').replace('read him', 'read it')
                  + '%.0s' for lv, t in LEVEL_DESC.items()}
    m = re.search(r'words used once: \d+ \(([\d.]+)% of the tokens\)', STATS)
    if LEVEL_NAME[2][1] < 98:
        LEVEL_DESC[2] = ('Level 2, <b>Independent reading</b>: every other word Herodotus uses at least twice that a '
                         'sentence can teach on its own. After it you know about %d%%%% of the words of the '
                         '<i>Histories</i>. About half of the rest are words he uses only once%s: those a commentary explains. '
                         'Do level 1 first.%%.0s' % (LEVEL_NAME[2][1], ' (%s%%%% of the text)' % m.group(1) if m else ''))
    DESC = DESC.replace('one new word or idiom', 'one new word, Ionic form or idiom')
deck = genanki.Deck(DECK_IDS.get(PACK, 1846207699) + LEVEL, DECK_NAME,
                    description=DESC + (('<br><br>' + LEVEL_DESC[LEVEL] % AUTHOR) if LEVEL else
                                        ('<br><br>' + '<br><br>'.join(LEVEL_DESC[lv] % AUTHOR for lv in (1, 2))) if BOTH else ''))
if BOTH:                                              # the parent deck holds no cards; each level is a subdeck
    sub = {lv: genanki.Deck(DECK_IDS.get(PACK, 1846207699) + lv, SUBDECK[lv],
                            description=DESC + '<br><br>' + LEVEL_DESC[lv] % AUTHOR) for lv in (1, 2)}
    for nt in notes:
        sub[note_level[nt.guid]].add_note(nt)
    pkg = genanki.Package([deck] + [sub[lv] for lv in (1, 2) if sub[lv].notes])
else:
    for nt in notes:
        deck.add_note(nt)
    pkg = genanki.Package(deck)
fonts = [os.path.join(ROOT, 'project', 'out', 'media', f) for f in os.listdir(os.path.join(ROOT, 'project', 'out', 'media'))
         if f.startswith('_')]
EMBED = os.environ.get('AUDIO_EMBED')                 # the kit's audio/ folder: put the clips made so far inside
clips = [os.path.join(EMBED, f) for f in manifest if EMBED and os.path.exists(os.path.join(EMBED, f))]
pkg.media_files = fonts + clips
pkg.write_to_file(path)
tmp = tempfile.mkdtemp()
with zipfile.ZipFile(path) as z:
    z.extractall(tmp)
db = sqlite3.connect(os.path.join(tmp, 'collection.anki2'))
rws = db.execute('select c.id, c.ord, n.guid from cards c join notes n on c.nid = n.id').fetchall()
for pos, (cid, _, _) in enumerate(sorted(rws, key=lambda r: (note_level[r[2]] if BOTH else 0,   # level 2 after all of 1
                                                             keys[r[2]].get(r[1], keys[r[2]][0]))), 1):
    db.execute('update cards set due=? where id=?', (pos, cid))
db.commit()
db.close()
with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(tmp):
        z.write(os.path.join(tmp, f), f)
shutil.rmtree(tmp)
with open(os.path.join(OUT, 'audio_manifest%s.tsv' % ('_%d' % LEVEL if LEVEL else '')), 'w', encoding='utf-8') as fh:
    for fn, t in manifest.items():
        fh.write('%s\t%s\n' % (fn, t))
if BOTH:                                              # the kit still takes one manifest per level
    for lv in (1, 2):
        with open(os.path.join(OUT, 'audio_manifest_%d.tsv' % lv), 'w', encoding='utf-8') as fh:
            for fn, t in manifest_level[lv].items():
                fh.write('%s\t%s\n' % (fn, t))
print('%s: %d notes, %d cards; audio: %d clips, %d characters; form not found: %s'
      % (name, len(notes), len(rws), len(manifest), sum(len(t) for t in manifest.values()), missing))
if EMBED:
    print('audio inside the apkg: %d of %d clips' % (len(clips), len(manifest)))
