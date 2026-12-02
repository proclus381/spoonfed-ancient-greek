#!/bin/sh
# re-mine the Plato pack (the 36 works of the Thrasyllan canon, two levels, idioms, review exclusions)
cd "$(dirname "$0")/../../.." || exit 1
X=corpus/glaux_pl/xml
F=$(ls $X/0059-0[0-3][0-9].xml | grep -v -e 0059-037 -e 0059-039)
P=""
for f in work/dlc/pl/review_level1.tsv work/dlc/pl/review_level2.tsv; do [ -f "$f" ] && P="$P $f"; done
.venv/bin/python -I work/dlc/mine.py pl work/dlc/pl/pl --units $F --freq $F --levels 95 98 --floor 2 \
  --idioms work/dlc/pl/idioms.tsv --exclude work/dlc/pl/exclude.tsv ${P:+--prefer $P} \
  $([ -f work/dlc/pl/released.txt ] && echo --keep work/dlc/pl/released.txt) 2>&1 | grep -v "^core items" | sed -n '1,3p;/units left out/p'
awk -F'\t' 'NR>1{c[$11]++} END{for(k in c) printf "level %s: %d cards  ", k, c[k]; print ""}' work/dlc/pl/pl.cards.tsv
