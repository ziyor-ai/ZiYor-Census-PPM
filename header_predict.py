"""Predict revision times by recursive interpolation and factor the contributor dictionary."""
import re
import struct
import sys
from pathlib import Path
from revision import concat,parse,delta_encode,delta_decode,str_list,unpack_list,zig,unzig

IP=re.compile(rb'\n        <ip>([.0-9]+)</ip>\n      ')
USER=re.compile(rb'\n        <username>(.*?)</username>\n        <id>([1-9][0-9]*)</id>\n      ',re.S)

def ip_text(n):
    return b'\n        <ip>'+b'.'.join(str((n>>s)&255).encode() for s in (24,16,8,0))+b'</ip>\n      '

def user_text(id,name):
    return b'\n        <username>'+name+b'</username>\n        <id>'+str(id).encode()+b'</id>\n      '

def dictionary(raw,unpack):
    if unpack:
        ai,ui,un,other=parse(raw,4)
        orig=[ip_text(i) for i in delta_decode(ai)]
        orig.extend(user_text(i,n) for i,n in zip(delta_decode(ui),unpack_list(un)))
        orig.extend(unpack_list(other))
        return str_list(sorted(orig))
    ips=[];users=[];other=[]
    for entry in unpack_list(raw):
        if m:=IP.fullmatch(entry):
            pieces=m[1].split(b'.')
            if len(pieces)==4 and all(s and len(s)<=3 and int(s)<256 for s in pieces):
                n=sum(int(s)<<j for s,j in zip(pieces,(24,16,8,0)))
                if ip_text(n)==entry:
                    ips.append(n);continue
        if m:=USER.fullmatch(entry):
            n=int(m[2])
            if user_text(n,m[1])==entry:
                users.append((n,m[1]));continue
        other.append(entry)
    ips.sort();users.sort()
    return concat([delta_encode(ips),delta_encode(x for x,_ in users),
                   str_list(x for _,x in users),str_list(other)])

def straight(xs,decode):
    if decode:
        return list(map(unzig,read_unsigned(xs)))
    return write_unsigned(map(zig,xs))

def read_unsigned(raw):
    shift=x=0
    for c in raw:
        x|=(c&127)<<shift
        if c<128:
            yield x
            x=shift=0
        else:shift+=7
    if shift:raise ValueError('varint')

def write_unsigned(vs):
    buf=bytearray()
    for n in vs:
        while n>=128: buf.append(128+(n&127));n>>=7
        buf.append(n)
    return buf

def timestamps(ids,raw,unpack):
    n=len(ids)
    if unpack:
        residuals=iter(straight(raw,True))
        times=[0]*n;times[0]=next(residuals);times[-1]=next(residuals)
    else:
        times=delta_decode(raw);residuals=[times[0],times[-1]]
    step=[(0,n-1)]
    while step:
        following=[]
        for lo,hi in step:
            if hi-lo<2:continue
            mid=(lo+hi)//2
            d=ids[hi]-ids[lo]
            predicted=times[lo]+(times[hi]-times[lo])*(ids[mid]-ids[lo])//d if d else times[lo]
            if unpack: times[mid]=predicted+next(residuals)
            else: residuals.append(times[mid]-predicted)
            following.extend([(lo,mid),(mid,hi)])
        step=following
    return delta_encode(times) if unpack else straight(residuals,False)

def convert(data,unpack):
    cols=parse(data,8)
    cols[4]=timestamps(delta_decode(cols[3]),cols[4],unpack)
    cols[5]=dictionary(cols[5],unpack)
    return concat(cols)

if __name__=='__main__':
    cmd,src,dest=sys.argv[1:]
    Path(dest).write_bytes(convert(Path(src).read_bytes(),cmd=='d'))
