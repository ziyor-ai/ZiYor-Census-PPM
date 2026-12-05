"""Separate free-text comments so the same Durilca word dictionary can encode them."""
from pathlib import Path
import sys
from revision import concat,parse

def encode(src,main,words):
    *cols,text=parse(src.read_bytes(),9)
    main.write_bytes(concat(cols))
    words.write_bytes(text.replace(b'~j',b'~jj').replace(b'\n',b'~jn').replace(b'\0',b'\n'))

def decode(main,words,dest):
    cols=parse(main.read_bytes(),8)
    raw=words.read_bytes().replace(b'\n',b'\0')
    text=b'~j'.join(part.replace(b'~jn',b'\n') for part in raw.split(b'~jj'))
    dest.write_bytes(concat(cols+[text]))

if __name__=='__main__':
    (decode if sys.argv[1]=='d' else encode)(*map(Path,sys.argv[2:]))
