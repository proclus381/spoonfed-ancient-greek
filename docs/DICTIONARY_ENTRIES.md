# Dictionary entries on the cards, and the cells that follow from them

Status 2026-11-30 (release 1.1). Design notes; files named here that are not in the repository were working files.
The changes of this release answer two questions:

- which of the untaught forms are really paradigmatic, and which follow regularly from the scheme given in a dictionary
  entry (like ἄλλος, -η, -ο);
- how to show, for every new word, the dictionary entry from which its forms follow.

## 1. The dictionary entry on every word's card

The card that introduces a word shows its dictionary entry on the back, in the `New` field, where the bare headword
used to be:

| Kind | Example |
|---|---|
| noun, 1st and 2nd declension | λόγος, -ου, ὁ · χώρα, -ας, ἡ · θάλαττα, -ης, ἡ |
| noun, 3rd declension | νύξ, νυκτός, ἡ · ὕδωρ, ὕδατος, τό · πόλις, πόλεως, ἡ (the full genitive) |
| irregular noun | παῖς, παιδός, ὁ, ἡ (voc. παῖ; gen. pl. παίδων) · πῦρ, πυρός, τό (pl. τὰ πυρά, 2nd declension) |
| adjective | σοφός, -ή, -όν · ἀθάνατος, -ον · ἀληθής, -ές, gen. -οῦς · ταχύς, -εῖα, -ύ, gen. -έος |
| pronoun, numeral | ἄλλος, -η, -ο (like αὐτός) · οὗτος, αὕτη, τοῦτο · τρεῖς, τρία, gen. τριῶν · πέντε (indecl.) |
| verb | λύω, fut. λύσω, aor. ἔλυσα, pf. λέλυκα, pf. mid. λέλυμαι, aor. pass. ἐλύθην |
| irregular verb | ἔρχομαι, fut. εἶμι, aor. ἦλθον, pf. ἐλήλυθα · ἵστημι, … aor. ἔστησα (trans.) and ἔστην (intr.) … |

- The card that introduces a form of a lemma-keyed word shows the entry after the form: "Ὕδατος — gen. sg. neut. ·
  ὕδωρ, ὕδατος, τό".
- **The Cloze hints are unchanged.** They still give only the English, so the entry never gives the answer away.
- **Fields only:** the note type, the templates and the GUIDs are unchanged.
- **Entries:** 2,069 words in `project/dictforms.tsv`.
  - No entry for indeclinable words: particles, adverbs, prepositions, interjections. None for names.
  - Verbs list the Attic principal parts that exist. Missing parts are left out, alternatives are joined by "or",
    and an irregular imperfect is given (εἶχον, ἑώρων, ᾖα).

### How the entries were made

1. **Generated** (`work/dictforms/mkdict.py`) from the deck's own paradigm generator and the treebank lexicon:
   - nouns: the genitive and the gender;
   - adjectives: the feminine, the neuter, and the genitive of 3rd-declension ones;
   - verbs: the principal parts.
   - Compound verbs are composed from their simplex: prefix elision and aspiration (κατ-, καθ-), and the augment
     after the prefix.
2. **Checked against LSJ:**
   - for nouns, the article and the genitive;
   - for adjectives, the endings;
   - for verbs, every principal part against the parts LSJ lists at the head of the entry
     (`work/dictforms/lsjparts.py`).
3. **Read by hand.** Every verb entry was read, all 834, and 326 were corrected.
   - Kinds of correction:
     - Attic futures: δίειμι for διέρχομαι, σιγήσομαι, ἁρπάσομαι;
     - the two aorists of ἵστημι and its compounds;
     - passive aorists of deponents: ἐδεήθην, ἐβουλήθην;
     - wrong compounds: διαρρέω is from ῥέω, ἀπορέω is not a compound;
     - parts LSJ calls late or poetic;
     - rare perfects that were made only by rule.
   - 103 noun, adjective, pronoun and numeral entries were corrected the same way: the article (ὁ, ἡ), the Attic
     genitive, and the irregular words.
   - The corrections are in `work/dictforms/overrides.tsv`; `finalize.py` merges them into `project/dictforms.tsv`.

## 2. Paradigmatic or derivable: the cells no card taught

A test against Xenophon found cells of core words that no card teaches: ἄλλον, ἐκείνου, νύκτας …

- **Why they were missed.** `catalog.py` lists only the forms of the paradigm generator and `forms_extra.txt`. The
  words read only through the treebank lexicon were never on its list.
- **Since then every cell of every lemma-keyed word has been enumerated** (all cases, numbers and genders).
  `work/dictforms/derive.py` sorts them in `project/derived_cells.tsv` (258 keys). Each key is listed with the items it
  is read as and the reason:

| Reason | Keys | Examples |
|---|---|---|
| the word's scheme, given its entry | 109 | ἄλλος, -η, -ο like αὐτός → ἄλλον = σοφόν's cell (Smyth §335); ἐκεῖνος (§333); τοιοῦτος like οὗτος (§333); πνεῦμα, ὕδωρ like σῶμα (ὕδωρ: §285); στῆθος, ξίφος, ὄρος, κρέας like γένος (κρέας: §264); νύξ like φύλαξ (§252); ὗς like ἰχθῦς; πρᾷος (§311) |
| general rules the core teaches | 61 | a neuter's accusative is its nominative; the vocative plural is the nominative plural; the nominative singular is the citation form |
| compounds of εἰμί | 25 | παρῆν = εἰμί's ἦν with the prefix (§426) |
| adverbs in -ως | 23 | καλῶς, ὀρθῶς, δικαίως from the gen. pl. (§343), after the new rule card |
| principal parts in the entry | 15 | ἤγειρα, ἐξήρανα (liquid aorists, §544), ἤρκεσα (§488), ἔφυσα |
| other | 25 | βοῦς as ἡ; ὅ τι = ὅ + τι; φῶ like στῶ (§783); the periphrastic perfect (§599); εἴσομαι after its card |

**Not taught and not derived** (`work/dictforms/not_derived.tsv`, 209 keys, each with its reason):

- forms that do not exist in Attic: the plural of εἷς, of Ζεύς or of the reflexives, the singular of τρεῖς;
  δύο is indeclinable;
- vocatives of pronouns; rare vocatives;
- poetic or Ionic forms: φάς (Attic prose says φάσκων), πόσις;
- generator artifacts.

**Real items, now cards** (6 new notes):

| Card | Item | Chapter |
|---|---|---|
| Ὀρθῶς λέγεις, ὦ φίλε. | adverbs of manner in -ως (Smyth §343), `X:adv-ως` | 14 |
| Αὔριον εἰσόμεθα ὅ τι γενήσεται. | εἴσομαι, the future of οἶδα, `S:οἶδα~fut` | 29 |
| Ἴστων οἱ πολῖται τοῦτο. | οἶδα, 3rd pl. imperative | 31 |
| Ἴτω ὁ δοῦλος εἰς τὴν ἀγοράν. | εἶμι, 3rd sg. imperative | 31 |
| Οἱ παῖδες οἴκαδε ἰόντων. | εἶμι, 3rd pl. imperative | 31 |
| Οἱ νόμοι κύριοι ἔστων. | εἰμί, 3rd pl. imperative | 31 |

- The 3rd-person imperatives stand with the other 3rd-person imperatives of ch. 31 (φερέτω, μενόντων, ἴστω).
- ἔστω is the ch. 8 word "let it be!". The aorist ἔχεα is already a card (ch. 19); its compounds now read through
  it.

## 3. How the checker uses it

- `check2.py` reads `project/derived_cells.tsv`. A key listed there is replaced by the items it is read as.
- Only keys that no core card introduces are listed, so no card's items change. The check: `regress_notes.py` shows
  0 changed notes besides the 6 new ones.
- New cards and new texts now count these forms as known, gated by the chapter of the scheme cell they are read
  as.
- `ATH_NODERIVE=1` switches the table off. `derive.py` must run with it, so that it does not read its own previous
  table.

## 4. Cloze hints (2026-11-30)

Two fixes: no hint may give the answer away, and every hint must say enough to tell the form. `build.py` (`cloze_for`) now builds every hint so:

- **It never contains the answer.**
  - If the blanked form is the word's dictionary form, the hint gives the meaning instead of the lemma.
    - Before: «Φιλεῖ τὸ […]» with "(δένδρον, acc. sg.)".
    - Now: "(“tree”, acc. sg.)".
  - Glosses lose the Greek they quote: "go (… ἴθι “go!”)" is now "go".
  - The -ως rule card says "adverb of manner", not the ending.
  - Audit: `work/hints/dump.py` dumps every Cloze card of a built apkg. 138 hints contained the answer; now none
    do.
- **It tells the form apart.**
  - New words, senses and stems: the hint gives the English of the sentence, and the grammar of the blanked form.
    The grammar shows only the features that every reading of the form shares. λευκόν can be acc. masc. or
    nom./acc. neut., so it is not called "acc. masc.".
  - Before, a new word's hint was only its meaning: Βόσκει "(feed)" could have been any tense. Now it is
    "(feed, pasture (animals) — present, sg.) · He pastures the sheep."
  - Grammar items: the full label of the cell the card teaches.
    - Case, number and gender, with shared genders written out (masc./neut.).
    - Tense, mood, voice and person.
    - For participles, the case as well.
  - Labels the old code garbled are gone: "(τίς, m — n)", "(πατρίς, c — v)", "(τρεῖς, τρεῖς:acc.p.mf)".
- **What is left:** a few cells have two correct Attic forms, such as τοιοῦτο / τοιοῦτον, βούλει / βούλῃ and ἦ / ἦν.
  The card asks for one of them, and both are right.

### Constructions and synonyms (2026-12-03, release 1.3)

- **A construction card blanks the whole construction.** Before, a card that teaches a construction (a genitive
  absolute, οὐ μόνον … ἀλλὰ καί, ὁ δέ) blanked one of its words at random, so the Cloze did not test what the card
  teaches.
  - `project/construction_spans.tsv` lists, for each construction card, the words that make up the construction.
    The Cloze blanks all of them: neighbouring words make one gap, others several.
  - `project/construction_hints.tsv` names the construction without its Greek: "(genitive absolute)".
  - 167 notes changed.
- **A word with synonyms gets a hint that tells it apart.** A dictionary gloss can fit an earlier word just as well:
  ὁράω and βλέπω both "see". Out of context, the learner could not tell which word the card wants.
  - `project/cloze_glosses.tsv` gives 761 such words a gloss that names their own shade: "(poetic)",
    "(compound)", "(+ subjunctive)", "(indirect question)", "(the usual spelling)".
  - It may name an earlier rival ("see, perceive (not βλέπω)"), but never Greek initials, and never a rival that
    shares the answer's stem (not "not πότερος" for ὁπότερος).
  - It replaces the dictionary gloss in the Cloze hint only; the back of the card keeps the dictionary entry.
  - The deck description says: if you wrote a synonym that fits the sentence, grade *Hard*, not *Again*.
  - 701 notes changed. The expansion packs have the same kind of hints (`docs/EXPANSIONS.md`).

## Files

| Path | What it is |
|---|---|
| `project/dictforms.tsv` | lemma → dictionary entry (read by `build.py`) |
| `project/derived_cells.tsv` | derived key → the items it is read as, and why (read by `check2.py`) |
| `work/dictforms/mkdict.py`, `lsjparts.py` | the generator and the LSJ principal-parts reader; output `dict_auto.tsv` with the flags |
| `work/dictforms/overrides.tsv` | the hand corrections (the last line for a lemma wins; `-` = no entry) |
| `work/dictforms/finalize.py` | merges `dict_auto.tsv` and `overrides.tsv` into `project/dictforms.tsv` |
| `work/dictforms/derive.py` | writes `derived_cells.tsv` and `not_derived.tsv` |
| `work/dictforms/new_cards*.ops` | the `deck_edit.py` operations of the 6 new cards |
| `project/construction_spans.tsv` | per construction card: the words its Cloze blanks (read by `build.py`) |
| `project/construction_hints.tsv` | per construction: the Cloze hint that names it |
| `project/cloze_glosses.tsv` | per word with synonyms: the gloss its Cloze hint shows instead of the dictionary gloss |

**For a new syllabus word:**

1. Add its entry to `overrides.tsv`, or rerun `mkdict.py` and `finalize.py`.
2. Read the entry against LSJ.
3. If it is a lemma-keyed word, rerun `derive.py` and look at what is unresolved.
