"""Escape the two NEIF census stub symbols for the Durilca XML preprocessor."""
from pathlib import Path
import sys

def convert(source, destination, decode=False):
    # Line by line keeps page boundaries, marker pairs and huge input bounded.
    with Path(source).open('rb') as f, Path(destination).open('wb') as out:
        for data in f:
            if decode:
                # Split at escaped literal marker first. Each intervening span
                # contains only typed marker sequences or ordinary text.
                data = b'~q'.join(part.replace(b'~qa',b'\x01').replace(b'~qb',b'\x02')
                                   for part in data.split(b'~qq'))
            else:
                data = data.replace(b'~q',b'~qq').replace(b'\x01',b'~qa').replace(b'\x02',b'~qb')
            out.write(data)

if __name__ == '__main__': convert(sys.argv[2], sys.argv[3], sys.argv[1]=='d')
