"""Dump every note's Cloze card from a built apkg: hidden text, visible word, hint, item.
usage: python3 work/hints/dump.py APKG OUT.tsv"""
import html
import os
import re
import sqlite3
import sys
import tempfile
import zipfile

z = zipfile.ZipFile(sys.argv[1])
d = tempfile.mkdtemp()
name = [n for n in z.namelist() if n.startswith('collection')][0]
z.extract(name, d)
c = sqlite3.connect(os.path.join(d, name))
strip = lambda s: html.unescape(re.sub(r'<[^>]+>', '', s))  # noqa: E731
with open(sys.argv[2], 'w', encoding='utf-8') as fo:
    fo.write('order\tgreek\tcloze\thidden\tanswerword\thint\tnew\n')
    for (flds,) in c.execute('select flds from notes'):
        f = flds.split('\x1f')
        order, greek, new, cloze, ans, hint = f[0], f[1], f[4], f[6], f[7], f[8]
        if not cloze:
            continue
        hid = re.findall(r'<span class="new">(.*?)</span>', ans)
        # the answer word: the token containing the hidden span
        m = re.search(r'([^\s«»“”.,;·!?]*)<span class="new">(.*?)</span>([^\s«»“”.,;·!?]*)', ans)
        word = strip(m.group(0)) if m else ''
        fo.write('\t'.join([order, strip(greek), strip(cloze), ' '.join(strip(h) for h in hid), word,
                            strip(hint.replace('<br>', ' | ')), strip(new.replace('<br>', ' / '))]) + '\n')
