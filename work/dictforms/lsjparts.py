"""Principal parts as LSJ lists them at the head of a verb's entry (Attic forms; dialect and late forms skipped).

lsj_parts(text) -> {'fut.': form, 'aor.': form, 'pf.': form, 'pf. mid.': form, 'aor. pass.': form}"""
import re
import unicodedata as ud

GREEK = r"[Ͱ-Ͽἀ-῿̀-ͯ'ʼ᾽-]+"
SKIP = re.compile(r'(Ep|Ion|Dor|Aeol|Boeot|Lacon|Cret|Thess|Arc|Cypr|El|Locr|poet|later|late|Hom|Trag|Lyr|Att\.\s*Inscr|'
                  r'Inscr|Delph|Ark|Megar|Coan|Rhod|Heracl|Theoc|Pi|Hdt|Hes|Il|Od|Call|LXX|Ev|NT|Plb|Luc|Gal|Hp|'
                  r'A\.R|Nonn|Opp|Q\.S|Orph|Anth|AP|Lyc|Herod|Hsch|EM|Suid|Gramm|med|dub|v\.l|f\.l|cj|Dor\.|Aeol\.)\.?\s*$')


def first_greek(seg):
    """the first Greek word of a segment, unless a dialect / late label stands right before it"""
    for m in re.finditer(GREEK, seg):
        raw = m.group(0)
        w = raw.strip("-'ʼ᾽")
        if len(w) < 3:
            continue
        hyph = raw.startswith('-')
        before = seg[max(0, m.start() - 25):m.start()]
        if SKIP.search(before.strip()) or re.search(r'(Ep|Ion|Dor|Aeol|poet|late|later)\.?\s*(\d\s*)?(sg|pl)?\.?\s*$', before.strip()):
            return None
        w = ''.join(c for c in ud.normalize('NFD', w) if c not in '\u0304\u0306')
        return ('-' if hyph else '') + ud.normalize('NFC', w)
    return None


def lsj_parts(text, middle_lemma=False):
    text = text[:2500]
    out = {}
    voice = 'mid' if middle_lemma else 'act'
    # split at labels, tracking the Med. / Pass. sections
    toks = re.split(r'((?:—\s*)?(?:Med|Pass|Act)\.\s*,?|fut\.\s*(?:pass\.|med\.|1|2)?|aor\.\s*(?:1|2)?\s*(?:pass\.|med\.|inf\.|part\.|subj\.|opt\.|imper\.)?|pf\.\s*(?:pass\.|med\.)?|plpf\.|impf\.)', text)
    label = None
    prev = ''
    for t in toks:
        s = t.strip()
        if re.match(r'(—\s*)?Med\.', s):
            voice = 'mid'
            label = None
            continue
        if re.match(r'(—\s*)?Pass\.', s):
            voice = 'pass'
            label = None
            continue
        if re.match(r'(—\s*)?Act\.', s):
            voice = 'act'
            label = None
            continue
        m = re.match(r'(fut|aor|pf|plpf|impf)\.\s*(1|2)?\s*(pass\.|med\.|inf\.|part\.|subj\.|opt\.|imper\.)?', s)
        if m:
            label = (m.group(1), m.group(3) or '')
            if re.search(r'(Ep|Ion|Dor|Aeol|poet|late|later|Lacon|Boeot|Cret|also)\.?\s*(\d\s*)?[(]?\s*$', prev[-20:]):
                label = None                            # "late aor.", "Ep. fut." …
            prev = t
            continue
        prev = t
        if not label:
            continue
        kind, sub = label
        label = None
        if sub and sub not in ('pass.', 'med.'):
            continue                                    # aor. inf., aor. part. … : not the indicative
        w = first_greek(t[:120])
        if not w:
            continue
        v = 'pass' if sub == 'pass.' else 'mid' if sub == 'med.' else voice
        if kind == 'fut':
            slot = 'fut.' if v != 'pass' or middle_lemma else None
            if v == 'mid' and not middle_lemma and 'fut.' in out:
                slot = None
        elif kind == 'aor':
            if w.endswith('μην'):
                slot = 'aor.' if middle_lemma else None        # a middle aorist: the deponent's aorist only
            elif w.endswith('ην'):
                slot = 'aor. pass.' if v == 'pass' or sub == 'pass.' or w.endswith('θην') or middle_lemma else 'aor.'
            else:
                slot = 'aor.' if v == 'act' or middle_lemma else None
        elif kind == 'pf':
            slot = 'pf. mid.' if w.endswith(('μαι', 'σται', 'ται')) else 'pf.'
        else:
            slot = None
        if slot and slot not in out:
            out[slot] = w
    return out
