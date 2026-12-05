"""Factor MediaWiki revision headers into PPM columns. Article text and titles stay verbatim."""
import argparse
import calendar
import collections
import datetime as dt
import io
import mmap
from pathlib import Path
import re
import struct
import sys

START = b'  <page>\n'
END = b'  </page>\n'
IDLINE = b'    <id>'
HEAD = re.compile(rb'    <id>([1-9][0-9]*)</id>\n    <revision>\n      <id>([1-9][0-9]*)</id>\n'
                  rb'      <timestamp>([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})Z</timestamp>\n'
                  rb'      <contributor>(.*?)</contributor>\n(      <minor />\n)?(?:      <comment>(.*?)</comment>\n)?\Z',re.S)
DUMMY = (b'    <id>1</id>\n    <revision>\n      <id>1</id>\n'
         b'      <timestamp>2000-01-01T00:00:00Z</timestamp>\n'
         b'      <contributor>\n        <ip>0.0.0.0</ip>\n      </contributor>\n')

def zig(x): return -2*x-1 if x<0 else 2*x
def unzig(x): return -(x//2)-1 if x%2 else x//2

def delta_encode(nums):
    prev=0;f=bytearray()
    for v in nums:
        n=zig(v-prev);prev=v
        while n>=128: f.append(128+n%128);n//=128
        f.append(n)
    return f

def delta_decode(data):
    prev=0;v=shift=0;out=[]
    for c in data:
        v|=(c&127)<<shift
        if c>=128: shift+=7
        else:
            prev+=unzig(v);out.append(prev);v=shift=0
    if shift: raise ValueError('unfinished value')
    return out

def str_list(vals): return b''.join(v+b'\0' for v in vals)
def unpack_list(data): return data[:-1].split(b'\0') if data else []
def concat(fields):
    return struct.pack('<'+str(len(fields))+'I',*[len(f) for f in fields])+b''.join(fields)
def parse(data,n):
    f=io.BytesIO(data);sizes=struct.unpack('<'+str(n)+'I',f.read(4*n))
    out=[f.read(s) for s in sizes]
    if f.read(1) or any(len(v)!=s for v,s in zip(out,sizes)):raise ValueError('revision columns')
    return out

def serialize(rows,mask):
    order=sorted(range(len(rows)),key=lambda i:(rows[i][1],i))
    ranks=[0]*len(order)
    for j,i in enumerate(order):ranks[i]=j
    authors=sorted(set(r[3] for r in rows))
    aid={a:i for i,a in enumerate(authors)}
    ids=[aid[r[3]] for r in rows]
    by_author=sorted(range(len(rows)), key=lambda i:(ids[i],rows[i][1],i))
    comments=[rows[i][5] for i in by_author if rows[i][5] is not None]
    flags=bytes((r[4]+2*(r[5] is not None)) for r in rows)
    return concat([mask,delta_encode(r[0] for r in rows),delta_encode(ranks),
                   delta_encode(rows[i][1] for i in order),delta_encode(rows[i][2] for i in order),
                   str_list(authors),delta_encode(ids),flags,str_list(comments)])

def deserialize(data):
    mask,page,ranks,rev,times,authors,auth_index,flags,comments=parse(data,9)
    pages=delta_decode(page); ranks=delta_decode(ranks); allrev=delta_decode(rev); times=delta_decode(times)
    names=unpack_list(authors); ai=delta_decode(auth_index)
    values=list(zip(pages,(allrev[k] for k in ranks),(times[k] for k in ranks),ai,flags))
    by_author=sorted(range(len(values)),key=lambda i:(ai[i],values[i][1],i))
    c=iter(unpack_list(comments))
    per=[None]*len(values)
    for i in by_author:
        if flags[i]&2: per[i]=next(c)
    if next(c,None) is not None:raise ValueError('comment count')
    return mask,[(p,r,t,names[u],f&1,q) for (p,r,t,u,f),q in zip(values,per)]

def write_header(row):
    pid,rid,ts,author,minor,comment=row
    stamp=dt.datetime.fromtimestamp(ts,dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S').encode()
    return (b'    <id>'+str(pid).encode()+b'</id>\n    <revision>\n      <id>'+str(rid).encode()+
            b'</id>\n      <timestamp>'+stamp+b'Z</timestamp>\n      <contributor>'+author+
            b'</contributor>\n'+(b'      <minor />\n' if minor else b'')+
            (b'      <comment>'+comment+b'</comment>\n' if comment is not None else b''))

def convert(src,dest,extra,decompress):
    if decompress: mask,rows=deserialize(extra.read_bytes()); rows=iter(rows)
    else: mask=bytearray(); rows=[]
    count=selected=0
    with src.open('rb') as f,dest.open('wb') as out,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as raw:
        start=raw.find(START); cursor=0
        while start>=0:
            end=raw.find(END,start+len(START))
            if end<0:break
            end+=len(END)
            a=raw.find(IDLINE,start,end);b=raw.find(b'      <text ',a,end) if a>=0 else -1
            current=raw[a:b] if b>=a>=0 else b''
            if decompress:
                if mask[count]:
                    if current!=DUMMY:raise ValueError('revision placeholder')
                    out.write(raw[cursor:a]);out.write(write_header(next(rows)));cursor=b;selected+=1
            else:
                m=HEAD.fullmatch(current)
                if m:
                    pid,rid,stamp,auth,minor,c=m.groups()
                    ts=calendar.timegm(dt.datetime.fromisoformat(stamp.decode()).timetuple())
                    row=(int(pid),int(rid),ts,auth,bool(minor),c)
                    if write_header(row)!=current:raise ValueError('noncanonical revision')
                    rows.append(row);out.write(raw[cursor:a]);out.write(DUMMY);cursor=b;selected+=1
                mask.append(bool(m))
            count+=1
            start=end if raw[end:end+len(START)]==START else -1
        out.write(raw[cursor:])
    if decompress:
        if count!=len(mask) or next(rows,None) is not None:raise ValueError('record count')
    else:
        extra.write_bytes(serialize(rows,mask))
    print(f'pages={count} processed={selected}',flush=True)

if __name__=='__main__':convert(*map(Path,sys.argv[2:]),sys.argv[1]=='d')
