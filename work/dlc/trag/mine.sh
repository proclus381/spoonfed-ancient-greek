#!/bin/sh
# re-mine the Tragedy pack (Aeschylus, Sophocles, Euripides: 33 plays; two levels; the tragic form layer; each poet
# counted equally; review exclusions). docs/DLC_PLAN.md §29
cd "$(dirname "$0")/../../.." || exit 1
X=corpus/glaux_trag/xml
F=$(ls $X/0085-00[1-7].xml $X/0011-00[1-7].xml $X/0006-0[01][0-9].xml)
A=$(for i in 01 02 03 04 05 06 07 08 09 10 11 12 13 14; do echo corpus/glaux/xml/0032-0$i.xml; done)   # Xenophon: Attic forms
D=work/dlc/trag
P=""
for f in $D/review_level1.tsv $D/review_level2.tsv; do [ -f "$f" ] && P="$P $f"; done
I=""; [ -f $D/idioms.tsv ] && I="--idioms $D/idioms.tsv"
E=""; [ -f $D/exclude.tsv ] && E="--exclude $D/exclude.tsv"
T=""; [ -f $D/attic_forms.tsv ] && T="--attic-forms $D/attic_forms.tsv"
L=""; [ -f $D/lemma_fix.tsv ] && L="--lemma-fix $D/lemma_fix.tsv"
K=""; [ -f $D/lemma_keep.tsv ] && K="--lemma-keep $D/lemma_keep.tsv"
O=""; [ -f $D/own_forms.tsv ] && O="--own-forms $D/own_forms.tsv"
S=""; [ -f $D/speaker_fix.tsv ] && S="--speaker-fix $D/speaker_fix.tsv"
.venv/bin/python -I work/dlc/mine.py trag $D/trag --units $F --freq $F --levels 95 98 --floor 2 --dialect tragic --attic $A \
  --balance --one-speaker $I $E $T $L $K $O $S ${P:+--prefer $P} $([ -f $D/released.txt ] && echo --keep $D/released.txt) 2>&1 \
  | grep -v "^core items" | sed -n '1,3p;/units left out/p;/^author/p'
awk -F'\t' 'NR>1{c[$11]++} END{for(k in c) printf "level %s: %d cards  ", k, c[k]; print ""}' $D/trag.cards.tsv
