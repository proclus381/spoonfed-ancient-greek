# Expansion packs: how they are made

An expansion pack is a deck of an author's own sentences. Each sentence brings exactly one new word or idiom, and
everything else in it is already known from the core deck or from earlier cards of the pack. This page explains
how the sentences are chosen, checked and translated, using the Xenophon, Plato, Homer, Tragedy and Herodotus
packs as the examples.

## 1. Scope

- **A pack covers all of an author's works,** never one work or one book. It prepares you to read the author, not
  one text.
  - For Xenophon, that means all 14 works, about 301,000 running words (names aside).
- **Two levels,** named for the reading they make possible. They are measured by the share of the author's running
  words that a reader knows:
  - **level 1, Guided reading, up to 95%:** one word in twenty is new, so you read with a glossary or a
    commentary;
  - **level 2, Independent reading, up to 98%:** one word in fifty is new, few enough to guess from context.
  - The thresholds follow reading research: Hu & Nation (2000); Laufer & Ravenhorst-Kalovski (2010).
  - For Xenophon, the core deck alone covers 90.2% of his words, level 1 reaches 95% and level 2 reaches 98.0%.
  - Plato's pack covers the 36 works of the Thrasyllan canon, about 559,000 running words. The core covers 89.5%
    of them.
  - Homer's pack covers the *Iliad* and the *Odyssey*, about 187,000 running words. The core covers only 62% of
    them, because Homer's forms are not Attic (§4, *Homer's forms*).
  - The Tragedy pack is the one pack with three authors: Aeschylus, Sophocles and Euripides, 33 plays, about
    241,000 running words. The core covers 75.5% of them. Alone, Aeschylus and Sophocles are too small for a pack
    (a quarter of Aeschylus's words are forms he uses once), and the three share one poetic language.
    - **Each poet counts equally** when the miner ranks the words: a word's weight is its share of each poet's
      own words (`--balance`), so Euripides's 60% of the text does not drown Aeschylus.
    - **A level that cannot reach its target is named for what it reaches.** Words used once in all of tragedy
      are 2.1% of its running words, and the miner needs a word twice. Tragedy's level 2 reaches 95.6%, so it is
      "2 · Independent reading (96%)". By poet: Euripides 97.3%, Sophocles 96.9%, Aeschylus 92.6%.
  - Herodotus's pack covers the *Histories*, about 169,000 running words. The core covers 82.3% of them. Level 2
    reaches 97.3%, and is named "(97%)": words he uses once are 1.3% of the text, and another 1.4% are words that no
    sentence can teach alone.

## 2. The text and its analysis

- **The text** is the Perseus Digital Library's edition (CC BY-SA 4.0).
- **The analysis** comes from the GLAUx corpus (A. Keersmaekers, KU Leuven): a lemma, a morphological tag and a
  dependency parse for every word of every work.
  - Most of it is automatic: lemmas are about 99% accurate, morphology about 97%. Where a work has a hand-made
    treebank, GLAUx uses that.
  - That is why every card is still read by hand (§5).
  - The same method works for any author in GLAUx. Nothing depends on hand-made treebanks of a few works.
  - For Homer, GLAUx's analysis is the hand-made Perseus Ancient Greek Dependency Treebank. References are to book
    and line (Hom. *Il.* 17.471), and a card shows Homer's line breaks.
  - For tragedy, GLAUx's analysis is the hand-made treebank for Aeschylus, five plays of Sophocles and the
    *Medea*, and automatic for the rest. Each word has its line and its speaker, so a reference reads
    Eur. *Med.* 1069 (Μήδεια), and a card shows the verse breaks.
  - For Herodotus, GLAUx's analysis is the hand-made PROIEL treebank for most of books 1, 5, 6 and 7 (45% of the
    text), and automatic for the rest. References are to book, chapter and section (Hdt. 1.78.1).

## 3. Which sentences may become cards

A card is a grammatical sentence that makes sense on its own.

- **The units** are the treebank's sentences, which are cut at the full stop, the question mark and the high stop.
  A unit can also be one main clause of such a sentence: the clause's finite verb with all its dependents, when
  they stand together. Units have 3 to 20 words.
- **These units are left out,** by rules that work for any author:
  - an answer whose only verb is a parenthetical ἔφη, with the rest hanging on a verb left out («Πάνυ μὲν οὖν, ἔφη,
    …»). When only ἐστί is left out, the answer stays. Plato's «ἦν δ᾽ ἐγώ» and «ἦ δ᾽ ὅς» count like ἔφη: the
    analysis files their ἦν under εἰμί, so the miner reads it as ἠμί;
  - a subordinate clause with no main clause above it («Ὅτι, ἔφη, …»). This includes a unit whose only finite
    verbs are third-person subjunctives, unless the form shows that the analysis misread an indicative
    (προσελαύνει);
  - a unit that starts after a cut («Ἔφη, …»), and reported speech with no verb of saying;
  - a unit that starts with an unaccented enclitic or a postpositive particle: μέν, γάρ, οὖν, δέ, and in Homer
    νυ, ῥα, ἄρ(α), κε(ν). In prose δή counts too (verse has Δὴ τότε …);
  - a unit cut before its end, which ends in ἤ, καί, ἀλλά, ὥσπερ or οἷον, or in a subordinating conjunction such as
    ἐπεί, ὅτε, ὄφρα, ἵνα, εἰ or ἠΰτε;
  - a quotation cut in the middle. A lone quotation mark at the edge of a unit is dropped instead, because Homer's
    speeches run over many sentences;
  - a unit with a gap, a crux or an athetised word in the edition;
  - in drama, a unit that two speakers share: a line split between speakers, or a sentence the analysis cut
    wrongly (`--one-speaker`). `speaker_fix.tsv` corrects a speaker the analysis has wrong.
- **Names:** a capitalised word inside a sentence is a name, whatever its lemma in the analysis (Ξάνθε is the
  horse, not ξανθός).
- **δέ and μέν … δέ stay** («Ὁ δὲ Κῦρος …»). They belong to the author's sentences.
- **Several cards may share a sentence,** because each card's cloze blanks a different word.

## 4. Choosing the cards

- **What counts as known:** every word, form and phrase the core deck teaches, read by the core deck's own checker.
- **The order:** the miner takes the author's most frequent unknown word that has a sentence in which it is the only
  unknown word. That sentence becomes the next card, and the word becomes known. The miner then repeats, until the
  level's coverage is reached.
  - Among the sentences that qualify, it prefers:
    - a whole sentence to a clause cut out of one;
    - 5 to 12 words, about 8 if possible;
    - no opening καί, ἀλλά, γάρ or οὖν that points back to a sentence the card doesn't show.
- **Idioms** become items of their own only when their meaning cannot be worked out from their words: ἄλλως τε
  καί, ὡς ἐπὶ τὸ πολύ, χάριν οἶδα; in Plato also ἄλλο τι ἤ, ὡς ἔπος εἰπεῖν, οὐ μὴν ἀλλά.
  - A match may not cross punctuation, and an idiom may fix the case, number or gender of a word: πολλοῦ δεῖ
    ("far from it") is an idiom, πολλῶν δεῖ is not.
- **Homer's forms.** The core deck is Attic, so a Homeric form counts as known only if it is Attic too. Otherwise
  the pack teaches it:
  - **A form is Attic** when the core's own analyser reads it, or Xenophon's works or the Attic treebanks use it as
    the same word in the same cell, or the review has listed it (`work/dlc/hom/attic_forms.tsv`).
  - **Otherwise the miner turns the form back into an Attic one,** one or two steps at a time: add the augment,
    contract, -οιο → -ου, η → ᾱ, -εσσι → -σι, -μεν(αι) → -ειν, -σσ- → -σ-, -ῆος → -έως, and so on. Each step is a
    feature, and each feature is an item of its own, taught once: `F:epic.οιο`, `F:epic.no-augment` and 16 more.
  - **When no step explains it,** the form is one of its word's own epic forms, and the card teaches them as one
    item: `E:ἄν` for κε(ν), `E:ναῦς` for νηός, `E:πόλις` for πτόλις. Its hint says "(epic forms)", and the entry
    starts from the Attic word.
  - **New words** need only the features their ending shows plainly (-οιο, -φι, -εσσι, -μεν(αι), -οιιν).
  - **Elided forms** are tried with each vowel they may have lost.
- **Tragedy's forms** (`--dialect tragic`) are Homer's layer plus what tragedy adds. Twelve features got a card:
  - the Doric of the lyrics: `F:dor.alpha` (μάτηρ, γᾶ, τάν), `F:dor.gen-pl-ᾶν` (τᾶν θεᾶν);
  - old Attic: `F:att.ξυν` (ξύν, ξυμφορά);
  - poetic endings: `F:poet.αισι`, `F:poet.μεσθα`, `F:ion.αται` (ὀλοίατο), `F:epic.εσσι`, `F:epic.3pl-ν`,
    `F:epic.no-augment`, `F:epic.apocope`, `F:epic.lengthening`;
  - `F:aphaeresis` (᾽στί, ᾽γώ after a long vowel).
  - **Which forms of a known word get a card of their own** is a list here (`own_forms.tsv`: χερός, σέθεν,
    ὔμμιν …), not a rule. Any other form of a core word that the analyser cannot read counts as an Attic form
    it lacks. Without the list, hundreds of plain Attic forms would have become cards.
- **Herodotus's forms** (`--dialect ionic`) are Homer's layer plus his own rules: κ for π (ὅκως, κοῖος), ευ for ου
  (ποιεῦσι), ωυ (ἑωυτοῦ), ω for αυ (θωμάζω), γίνομαι, no rough breathing in compounds (ἀπικνέομαι), -έος,
  δυνάμιος, -έαται and -έατο, ὦν. Fifteen features got a card.
  - As for tragedy, `own_forms.tsv` lists the forms of known words that get a card of their own (ἱρός, ὦν,
    ἐνθαῦτα …): 78 words. Their hint says "Ionic form".
- **Spelling variants** count as one word:
  - -ττ- and -σσ-, -ρρ- and -ρσ-;
  - γιγν- and γιν-, ξυν- and συν-;
  - εἰσ- and ἐσ-;
  - contracted and uncontracted forms (ἁπλοῦς and ἁπλόος);
  - and two spellings of one lemma.

## 5. The review

Every card was read and checked by hand. Each card got:

- an **English translation** of the sentence;
- a **gloss** of the new word, in the sense it has in that sentence;
- the word's **dictionary entry** (genitive and article, adjective endings, or principal parts), as in the core
  deck;
- a **flag:**
  - `ok`;
  - `long`;
  - `hard`: the sentence needs its context, which the card's note gives ("Cyrus and the bear").

The review also:

- **rejected units** that the rules in §3 miss, such as elliptic answers, clauses cut out of a purpose clause, or
  terms unclear out of context. These are listed in `work/dlc/xen/exclude.tsv`.
- **corrected wrong lemmas:**
  - Some were automatic misparses: ἐπιλήσομαι filed under ἐπιλήθω instead of ἐπιλανθάνομαι, and ὤτοιν under ἄατος
    instead of οὖς.
  - Others were two spellings of one word.
  - A word that turned out to be a core word leaves the pack.
  - For Homer, `work/dlc/hom/lemma_fix.tsv` corrects single forms (πυρόν is πυρός "wheat", not πῦρ), so the
    sentence stays usable.
  - `lemma_fix.tsv` may name a tag, a work, or every form of a lemma (`*`): ἀίω and ἀΐω are one word that the
    analysis files under two lemmas. `lemma_keep.tsv` lists lemmas that must not be merged into a core word
    (ἦ "truly" is not ἤ, φώς "man" is not φῶς).

## 6. The cards in Anki

- **The note type is the core deck's own, unchanged.** A pack adds a deck and changes nothing in the core.
  - The build reads the fields, the card templates and the CSS from the core's `project/build.py`, so a pack's
    note type is always the core's.
- **One file per pack.** The two levels are subdecks of `Spoonfed Ancient Greek DLC::<Author>`:
  `…::1 · Guided reading (95%)` and `…::2 · Independent reading (98%)` (96% for Tragedy, 97% for Herodotus). All of level 1 comes
  before level 2.
- **The cloze hint** gives three things:
  - the gloss, without any Greek;
  - the grammar of the missing form, from its tag in the sentence (case and number, or tense, mood and person);
  - the English of the sentence.
  - A hint never contains the answer.
  - **Synonyms.** Where the gloss would fit another word just as well (ἔγχος, ἐγχείη and δόρυ are all "spear"),
    the hint names the word's own shade instead: "(epic)", "(compound)", "(the simple verb)", "(of an army)",
    or a rival the learner knows, "(not φημί)". `work/dlc/<pack>/cloze_glosses.tsv` holds these glosses: 1,129
    Xenophon words, 1,143 Plato words, 2,053 Homer words, 2,638 Tragedy words, 1,059 Herodotus words.
    - The rivals are the core's words, the pack's own words and the other packs' words whose gloss shares a whole
      sense (`work/dlc/syn_rivals.py`).
    - A rival named in a hint is a core word or a word the pack teaches earlier, never one that only another
      pack teaches, and it shares no stem with the answer (`work/dlc/syn_audit.py` checks this). Never Greek
      initials.
    - The deck descriptions say: if you wrote a synonym that fits the sentence, grade *Hard*, not *Again*.
- **Tags:**
  - `dlc::xen`, `dlc::pl`, `dlc::hom`, `dlc::trag` or `dlc::hdt`;
  - `item::L_<lemma>`, `item::C_<idiom>`, and for Homer, Tragedy and Herodotus `item::F_<feature>` or `item::E_<lemma>`;
  - `level::1` or `level::2`;
  - `flag::long` / `flag::hard`;
  - `also::<pack>::<level>` when another pack teaches the same item, e.g. `also::xen::1` on a Plato note or
    `also::hom::2` on a Xenophon note.
- **Note IDs** are a hash of the pack and the item. Rebuilding the pack keeps them stable, so updates import over
  the old version with your review history.
  - A note may move between the two levels when a pack is rebuilt. It keeps its ID, so importing the other level
    updates it in place.
- **Packs in any order.** Every pack is mined against the core deck alone. So whichever author comes first, the
  other's cards stay n+1 once the items it shares with the first are suspended (`tag:also::<pack>`): each word
  a remaining card uses comes from the core, from the pack's own earlier cards, or from the first author.
  - Item keys must mean the same in every pack, so the lemma corrections are shared by all packs.
  - Two packs may use one key for two different words (ἐνδέω "bind" and ἐνδέω "lack", πῶμα "lid" and πῶμα
    "drink"). `work/dlc/not_same.tsv` lists them, and such notes get no `also::` tag.
- **Updates keep cards.**
  - The items of a released version are listed in `work/dlc/<pack>/released.txt`. The next version keeps them
    even past its coverage target, so an update never takes away a card that is still correct.
  - An item whose lemma is corrected keeps its old note ID through `work/dlc/<pack>/guid_keep.tsv`, so its review
    history is kept.
- **Audio:** the ElevenLabs voice of the core deck, in the modern pronunciation. The clip's file name is a hash of
  the sentence, as in the core. The voice service sometimes returns another sentence; `tools/audio_check/wrong_speech.py`
  finds such clips by their sound.

## 7. Rebuilding a pack

The scripts are in `work/dlc/`. They need the GLAUx XML of the author (`corpus/glaux/xml/` for Xenophon,
`corpus/glaux_pl/xml/` for Plato, `corpus/glaux_hom/xml/` for Homer, `corpus/glaux_trag/xml/` for the tragedians,
`corpus/glaux_hdt/xml/` for Herodotus)
and Python with `requirements.txt`.

```bash
.venv/bin/python work/dlc/core_known.py          # what the core deck teaches → work/tmp/core_known.pkl
work/dlc/xen/mine.sh                             # → work/dlc/xen/xen.cards.tsv, xen.stats.txt
.venv/bin/python work/dlc/build_pack.py xen Xenophon work/dlc/xen/xen.cards.tsv \
    work/dlc/xen/review_level1.tsv work/dlc/xen/review_level2.tsv work/dlc/xen/out --both
```

| File | What it is |
|---|---|
| `work/dlc/mine.py` | the miner: units, the filters of §3, n+1 selection, levels by coverage, lemma corrections |
| `work/dlc/core_known.py` | lists every item the core deck teaches, for the miner |
| `work/dlc/review_tool.py` | `show` lists cards still to review; `merge` adds a batch of reviews |
| `work/dlc/build_pack.py` | builds the pack's apkg (`--both`: both levels as subdecks; `--level N`: one level) and its audio manifests; `AUDIO_EMBED=<clips folder>` puts the audio inside |
| `work/dlc/syn_rivals.py`, `syn_audit.py` | the synonym rivals of a pack's words; the check of the hint glosses |
| `work/dlc/core_syn_items.py` | the core's word clozes and their rivals, which `syn_rivals.py` reads |
| `work/dlc/xen/cloze_glosses.tsv` | the hint glosses of the words with synonyms (the same file in `pl/` and `hom/`) |
| `work/dlc/xen/review_level1.tsv`, `review_level2.tsv` | the review: translation, gloss, entry, flag and note for each card |
| `work/dlc/xen/exclude.tsv`, `idioms.tsv` | the rejected units; the idioms that may become items |
| `work/dlc/xen/released.txt`, `guid_keep.tsv` | the items of the last release (kept by the next); renamed items' old keys |
| `work/dlc/pl/…` | the same files for Plato (`work/dlc/pl/mine.sh`) |
| `work/dlc/hom/…` | the same files for Homer (`work/dlc/hom/mine.sh`), plus `attic_forms.tsv` and `lemma_fix.tsv` |
| `work/dlc/trag/…` | the same files for Tragedy (`work/dlc/trag/mine.sh`), plus `own_forms.tsv`, `lemma_keep.tsv`, `speaker_fix.tsv` |
| `work/dlc/hdt/…` | the same files for Herodotus (`work/dlc/hdt/mine.sh`), plus `own_forms.tsv`, `lemma_fix.tsv`, `lemma_keep.tsv` |
| `work/dlc/not_same.tsv` | item keys that are two different words in two packs: no `also::` tag between them |
