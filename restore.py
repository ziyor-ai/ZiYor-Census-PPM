"""Restore a byte-exact page permutation. Python standard library only."""
import argparse
import re
import struct
import zlib
from pathlib import Path

OPEN = b'  <page>\n'
CLOSE = b'  </page>\n'
PAGE_ID = re.compile(rb'^    <id>([0-9]{1,20})</id>\n', re.M)


def page_spans(data):
    current = data.find(OPEN)
    spans = []
    while current >= 0:
        end = data.find(CLOSE, current + len(OPEN))
        if end < 0:
            break
        end += len(CLOSE)
        if data.find(OPEN, current + len(OPEN), end) != -1:
            return []
        spans.append((current, end))
        if not data.startswith(OPEN, end):
            break
        current = end
    return spans


def page_id(data, span):
    start, end = span
    revision = data.find(b'    <revision>', start, end)
    match = PAGE_ID.search(data, start, revision if revision >= 0 else end)
    return int(match[1]) if match else None


def write_order(data, spans, order, output):
    with open(output, 'wb') as stream:
        if not spans:
            stream.write(data)
            return
        view = memoryview(data)
        stream.write(view[:spans[0][0]])
        for i in order:
            a, b = spans[i]
            stream.write(view[a:b])
        stream.write(view[spans[-1][1]:])


def restore(source, control, output):
    data = Path(source).read_bytes()
    meta = Path(control).read_bytes()
    if meta == b'N':
        Path(output).write_bytes(data)
        return
    spans = page_spans(data)
    if meta == b'I':
        order = sorted(range(len(spans)), key=lambda i: page_id(data, spans[i]))
    elif meta[:1] == b'P':
        numbers = zlib.decompress(meta[1:])
        perm = [entry[0] for entry in struct.iter_unpack('<I', numbers)]
        if sorted(perm) != list(range(len(spans))):
            raise ValueError('invalid page permutation')
        order = sorted(range(len(perm)), key=perm.__getitem__)
    else:
        raise ValueError('unknown page permutation mode')
    write_order(data, spans, order, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('input', 'control', 'output'):
        parser.add_argument(name)
    args = parser.parse_args()
    restore(args.input, args.control, args.output)
