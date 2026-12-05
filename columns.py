"""Transpose the fields of an NEIF census block into PPM input streams."""
import io
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

COUNTY = 63
POP_YEAR = 3
HEADER = struct.Struct('<II')

def number(data):
    n = 0
    for c in data:
        n = 100*n + c-128
    return n

def field_order(slots, kind):
    have = set(slots)
    lat = 4 if 4 in have else 12
    lon = 5 if 5 in have else 13
    water = 20 if 20 in have else 21
    geo = ((14, water, 18, 16, 15, 17, 19, 22, 23) if kind == 0 else
           (23, 22, 17, 16, water, 15, 14, 19, 18))
    sequence = [1, 2] + [3]*slots.count(3) + [lat, lon, 6, 7, 8, 9, 10, 11]
    if lat != 12: sequence.append(12)
    if lon != 13: sequence.append(13)
    sequence += [63, *geo, 24, 25, 26, 27, 29, 28, *range(30, 63)]
    used = [f for f in sequence if f in have]
    remaining = Counter(used)
    for f in slots:
        if remaining[f]:
            remaining[f] -= 1
        else:
            used.append(70+f)
    return used

def partition(data, unpack=False):
    # Keys below 1000 describe record structure. Token streams use field labels
    # from the self-described template. The split is reversible without a map
    # of token positions.
    if unpack:
        source = io.BytesIO(data)
        count, = struct.unpack('<I',source.read(4))
        sizes = [HEADER.unpack(source.read(8)) for _ in range(count)]
        cols = {key:io.BytesIO(source.read(size)) for key,size in sizes}
        if source.read(1): raise ValueError("column trailer")
        sink = io.BytesIO()
    else:
        cols = defaultdict(io.BytesIO)
        source = io.BytesIO(data)

    def move(key, n=1, end=None):
        f = cols[key] if unpack else source
        if end is not None:
            start = f.tell()
            stop = (f.getvalue()).find(end, start)
            if stop < 0: raise ValueError("missing field separator")
            n = stop+len(end)-start
        value = f.read(n)
        if len(value) != n: raise EOFError('truncated field')
        (sink if unpack else cols[key]).write(value)
        return value

    move(0, end=b'\x0b\x0b')
    if move(0,4) != b'zcb3': raise ValueError('census signature')
    forms = []
    for kind in range(8):
        positions = []
        for pos in range(number(move(0,2))):
            variants = []
            for var in range(number(move(0,2))):
                fields = []
                for _ in range(number(move(0))):
                    name = number(move(0)); fields.append(name)
                    if name == POP_YEAR: move(0,2)
                variants.append(fields)
            positions.append(variants)
        forms.append(positions)
    move(0,3)
    runs = Counter(move(0, number(move(0,3))))
    for kind, form in enumerate(forms):
        for row in range(runs[128+kind]):
            move(1);move(2)
            instances = 0
            labs = []
            for pos, variants in enumerate(form):
                # All variable length position flags live in the same column.
                col = 10000 + (kind<<10) + pos
                qty = number(move(col))
                if qty == 99:
                    selected = [number(move(col)) for _ in range(number(move(col,2)))]
                elif qty: selected = [qty-1]
                else: continue
                for sel in selected:
                    labs.extend(variants[sel])
                instances += len(selected)
            move(3,(instances+6)//6)
            if kind and COUNTY not in labs:
                labs.append(COUNTY)
            for lab in field_order(labs,kind):
                move(100+lab, end=b'\t')
            if move(4) != b'\x0b': raise ValueError('census record')
    if move(0) != b'\n': raise ValueError('census block trailer')
    if unpack:
        if any(f.read(1) for f in cols.values()): raise ValueError('unused field data')
        return sink.getvalue()
    if source.read(1): raise ValueError('unused block data')
    cols = sorted((k,v.getvalue()) for k,v in cols.items())
    header = struct.pack('<I', len(cols))+b''.join(HEADER.pack(k,len(v)) for k,v in cols)
    return header + b''.join(v for k,v in cols)

if __name__ == '__main__':
    cmd, src, dst = sys.argv[1:]
    Path(dst).write_bytes(partition(Path(src).read_bytes(), cmd=='d'))
