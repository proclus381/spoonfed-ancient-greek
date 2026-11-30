# End-of-book vocabulary (2026-11-30)

The user asked whether the words the core lacked, the ones a Xenophon DLC review turned up, appear in the books'
end vocabularies. Those are the *Vocabolario greco-italiano* at the back of Athenaze I and II. If a word appears
there, it should have a card, built in the word-order scheme.

## Method

- **Extraction** (`work/endvocab/extract.py`; the output stays in git-ignored `private/book_inventory/endvocab/`).
  - Athenaze I: `text/ath1.txt`, lines 23849–24662, three columns.
  - Athenaze II: OCR half-pages `ocr2/p-287-R` … `p-300-L`.
  - A token counts as a headword if LSJ has it as one. Athenaze II entry heads that LSJ cites otherwise also count
    (ὅπλα).
  - Each headword is tested against the core: its lemma, the analyser's reading of the form, or a set phrase.
- **Filtering** (`filter.py`, `restore.py`):
  - OCR variants of core lemmas are dropped, including entries whose first letter the OCR lost (κπλέω = ἐκπλέω).
  - Every remaining candidate was read by hand in the vocabulary entry, and against the core's set phrases.
- **First use** (`place.py`, `known.py`, using `stems.tsv`): the first page in the books where each word is used.
  - The search is accent-insensitive, by hand-given stems (aorist and perfect stems included).
  - Tokens that the core already reads as its own words are skipped, and so are names.
  - A card goes in the chapter of the first use, in this order of preference:
    1. a reading;
    2. else an exercise;
    3. else the grammar section;
    4. else, if no use was found at all, ch. 31.
  - The sense is the one the book introduces, e.g. ἀναβλέπω "recover one's sight" (ch. 11) and ἐπίκειμαι "lie off"
    (of an island, ch. 16).

## Result

About 1,760 LSJ headwords are in the two vocabularies. Of the candidates the core did not teach:

- **The core already teaches these, so no card:**
  - Spelling variants of core words: ἐλαία (= ἐλάα), εἴσω (= ἔσω), εἰσβολή (= ἐσβολή), οἴομαι (= οἶμαι),
    θέλω (= ἐθέλω), πύλη (= πύλαι), ἀνοίγνυμι (= ἀνοίγω), κεῖσε (= ἐκεῖσε, the OCR lost the ἐ-).
  - Words the core teaches as a set phrase, which is how the book uses them: μαστιγίας (ὦ μαστιγία),
    πάππας (ὦ πάππα), πλήθω (περὶ πλήθουσαν ἀγοράν), ἀριθμός (ἐς ἀριθμόν), διάγω (διάγω τὸν βίον),
    ἥμισυς (τὸ ἥμισυ).
  - οὐχί: the analyser reads it as οὐ, so a card would have nothing new.
  - τήμερον, which has had a card since ch. 17.
  - θνῄσκω: the book only glosses ἀποθνῄσκω with it; the core teaches τέθνηκα as the perfect of ἀποθνῄσκω.
  - ῥίον: in the readings it is only the place name Rhium.
  - περ: it occurs only inside ὥσπερ, ὅσπερ, εἴπερ and καίπερ, which the core teaches.
- **92 new cards** (`work/endvocab/new_cards.tsv`; syllabus lines under a comment in each chapter file):
  - 91 new words, among them ἴσως, ἐντεῦθεν, ὅπλα, ἱππεύς, στράτευμα, γέφυρα, πρότερος, νίκη, ἀλήθεια and
    ψεύδομαι;
  - among those 91, the free use of three words the core had only in a phrase: ἄκρος (τὸ ἄκρον), δίκη ("justice")
    and χάρις ("charm");
  - the ordinals ἕκτος, ἕβδομος, ὄγδοος, ἔνατος, ἑνδέκατος and δωδέκατος, from the numeral tables in the grammar
    of ch. 8 and ch. 16;
  - κέκραγα, the perfect of κράζω with present meaning, in ch. 28, where Athenaze teaches such perfects.
- **No first use found in the books** (OCR gaps), so they went to ch. 31 or to a chapter on the same topic:
  - τείχισμα (ch. 28), εἰσηγέομαι (ch. 31);
  - ἐπιπέμπω, περιπέμπω and συμπέμπω were found on a second, looser search.
- **Generator gaps fixed in `forms_extra.txt`:**
  - short α after ρ and ι: γέφυρα, ἀλήθεια and βοήθεια had been generated as γεφύραν, ἀληθεία, βοηθείης;
  - ἱππεύς and φονεύς: the treebanks give ἱππεῖς only as acc. pl., so they now decline like ἱερεύς;
  - the πλέω compounds, the adverbs σῖγα and ἄλλοσε, and χρυσοῦν.
- **One existing card** («Τί θεᾷ, ὦ παῖ;») got the hint `@θεᾷ=θεάομαι`, because θεᾷ is now also the dative of
  θεά.

## Checks

- **Checker:** 0 problems, 4,833 cards, 4,949 items.
- **Per-note regression:** no existing note's new items changed.
- **GUIDs:** the 4,741 old notes keep their GUIDs; there are 92 new notes.
- **Book overlap:** at most four consecutive words are shared with the books, and only common phrases such as
  «ὁ πατὴρ τῷ παιδί».
- **Audio:** 92 new clips, 3,022 characters (`tools/audio_cost.py`).

## The position of the possessive genitive (the user's question)

Smyth §1161 gives four positions for an articular genitive that limits an articular noun:

- (a) τὸ τοῦ πατρὸς βιβλίον, "very common";
- (b) τὸ βιβλίον τὸ τοῦ πατρός, "less common";
- (c) τοῦ πατρὸς τὸ βιβλίον, to stress the genitive;
- (d) τὸ βιβλίον τοῦ πατρός, "very common".

«αἱ δέσποιναι τῶν οἰκιῶν» is (d): grammatical and idiomatic.

Counted with `work/endvocab/genpos.py`, the positions are distributed like this:

| Source | (a) | (d) | (c) | (b) |
|---|---|---|---|---|
| Xenophon, Gorman treebanks (hand-annotated) | 43% | 40% | 11% | 5% |
| Xenophon, GLAUx | 37% | 50% | 11% | 2% |
| The core deck before this change | 28% | 67% | 5% | under 1% |

- **The deck leans on (d):** in chapters 2–9 it has about 70 cards of type (d) and only one of type (a)
  (ch. 1, «Μικρὸς ὁ τοῦ αὐτουργοῦ οἶκος»).
- **Where the deck teaches the article constructions:**
  - X:attr, attributive position: ch. 5;
  - X:art-ptc: ch. 9;
  - X:dem-pos, the demonstrative outside the article: ch. 14;
  - X:autos-self: ch. 18;
  - ch. 19 (as in Athenaze): X:pred-pos, X:art-gen (ὁ Δαρείου, τὰ τῆς πόλεως), X:art-repeat (ὁ ἀγρὸς ὁ τοῦ
    ἀδελφοῦ), X:art-adv and X:art-prep.
- **The new cards use (a) where it reads naturally** (τὸ τῶν ἵππων τάχος, ἡ τοῦ στρατηγοῦ ἁμαρτία).
- **Not done yet:** rebalancing the existing cards would change their Greek and so their audio. That waits for the
  user's decision.
