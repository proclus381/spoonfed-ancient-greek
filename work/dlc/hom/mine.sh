#!/bin/sh
# re-mine the Homer pack (Iliad and Odyssey, two levels, the epic form layer, review exclusions)
cd "$(dirname "$0")/../../.." || exit 1
X=corpus/glaux_hom/xml
F="$X/0012-001.xml $X/0012-002.xml"
A=$(for i in 01 02 03 04 05 06 07 08 09 10 11 12 13 14; do echo corpus/glaux/xml/0032-0$i.xml; done)   # Xenophon: Attic forms
P=""
for f in work/dlc/hom/review_level1.tsv work/dlc/hom/review_level2.tsv; do [ -f "$f" ] && P="$P $f"; done
I=""; [ -f work/dlc/hom/idioms.tsv ] && I="--idioms work/dlc/hom/idioms.tsv"
E=""; [ -f work/dlc/hom/exclude.tsv ] && E="--exclude work/dlc/hom/exclude.tsv"
T=""; [ -f work/dlc/hom/attic_forms.tsv ] && T="--attic-forms work/dlc/hom/attic_forms.tsv"
L=""; [ -f work/dlc/hom/lemma_fix.tsv ] && L="--lemma-fix work/dlc/hom/lemma_fix.tsv"
.venv/bin/python -I work/dlc/mine.py hom work/dlc/hom/hom --units $F --freq $F --levels 95 98 --floor 2 --dialect epic --attic $A \
  $I $E $T $L ${P:+--prefer $P} $([ -f work/dlc/hom/released.txt ] && echo --keep work/dlc/hom/released.txt) 2>&1 \
  | grep -v "^core items" | sed -n '1,3p;/units left out/p'
awk -F'\t' 'NR>1{c[$11]++} END{for(k in c) printf "level %s: %d cards  ", k, c[k]; print ""}' work/dlc/hom/hom.cards.tsv
