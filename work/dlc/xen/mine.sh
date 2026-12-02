#!/bin/sh
# re-mine the Xenophon pack (all 14 works, two levels, idioms, review exclusions)
cd "$(dirname "$0")/../../.." || exit 1
X=corpus/glaux/xml
F="$X/0032-001.xml $X/0032-002.xml $X/0032-003.xml $X/0032-004.xml $X/0032-005.xml $X/0032-006.xml $X/0032-007.xml $X/0032-008.xml $X/0032-009.xml $X/0032-010.xml $X/0032-011.xml $X/0032-012.xml $X/0032-013.xml $X/0032-014.xml"
.venv/bin/python -I work/dlc/mine.py xen work/dlc/xen/xen --units $F --freq $F --levels 95 98 --floor 2 \
  --idioms work/dlc/xen/idioms.tsv --exclude work/dlc/xen/exclude.tsv --prefer work/dlc/xen/review_level1.tsv work/dlc/xen/review_level2.tsv \
  --keep work/dlc/xen/released.txt 2>&1 | grep -v "^core items" | sed -n '1p;/units left out/p'
awk -F'\t' 'NR>1{c[$11]++} END{for(k in c) printf "level %s: %d cards  ", k, c[k]; print ""}' work/dlc/xen/xen.cards.tsv
