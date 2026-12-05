"""Reversible local page-name, target-repeat and pipe-label references for MediaWiki."""
import re
from pathlib import Path
import sys

OPEN=b'  <page>\n'
CLOSE=b'  </page>\n'
TITLE=re.compile(rb'<title>([^\n<]*)</title>')
TEXT=b'      <text xml:space="preserve">'
LINK=re.compile(rb'\[\[([^\[\]|\n]{1,240})(\|[^\[\]\n]{0,240})?\]\]')
ALPH=b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-'

def aliases(title):
    base=title.split(b' (',1)[0].split(b', ',1)[0]
    choices=[]
    for s in (title,base):
        for t in (s,s[:1].lower()+s[1:],s.replace(b' ',b'_'),s.lower()):
            if len(t)>=5 and t not in choices and b'~' not in t:choices.append(t)
    return choices

def title_transform(body,title,decode):
    choices=aliases(title)
    if not choices:return body
    if decode:
        def restore(m):
            v=m[1];return b'~' if v==b'~' else choices[ALPH.index(v)]
        return re.sub(rb'~(.)',restore,body,flags=re.S)
    code={t:b'~'+ALPH[i:i+1] for i,t in enumerate(choices)}
    pattern=b'~|(?<![A-Za-z0-9])(?:'+b'|'.join(re.escape(t) for t in sorted(code,key=len,reverse=True))+b')(?![A-Za-z0-9])'
    return re.sub(pattern,lambda m:b'~~' if m[0]==b'~' else code[m[0]],body)

def link_transform(body,decode,cache):
    def edit(m):
        target=m[1];label=m[2];raw=target
        if decode:
            if target.startswith(b'~~'):raw=target[1:]
            elif target.startswith(b'~'):raw=cache[ALPH.index(target[1:])]
        choices=aliases(raw)
        if decode:
            if label and label.startswith(b'|~~'):label=b'|'+label[2:]
            elif label and label.startswith(b'|~'):label=b'|'+choices[ALPH.index(label[2:])]
            target=raw
        else:
            if len(raw)>=5 and raw in cache:target=b'~'+ALPH[cache.index(raw):cache.index(raw)+1]
            elif raw.startswith(b'~'):target=b'~'+raw
            if label:
                l=label[1:]
                if l in choices:label=b'|~'+ALPH[choices.index(l):choices.index(l)+1]
                elif l.startswith(b'~'):label=b'|~'+l
        if raw in cache:cache.remove(raw)
        cache.insert(0,raw)
        if len(cache)>len(ALPH):cache.pop()
        return b'[['+target+(label or b'')+b']]'
    return LINK.sub(edit,body)

def transform(source,dest,decode,setting):
    data=source.read_bytes();cursor=0;p=data.find(OPEN);pages=0;cache=[]
    with dest.open('wb') as out:
        while p>=0:
            e=data.find(CLOSE,p)
            if e<0:break
            e+=len(CLOSE)
            a=data.find(TEXT,p,e);b=data.rfind(b'</text>',p,e);t=TITLE.search(data,p,e)
            if t and a>=0 and b>a:
                a+=len(TEXT);body=data[a:b]
                if decode:
                    if setting in ('title','both'):body=title_transform(body,t[1],True)
                    if setting in ('links','both'):body=link_transform(body,True,cache)
                else:
                    if setting in ('links','both'):body=link_transform(body,False,cache)
                    if setting in ('title','both'):body=title_transform(body,t[1],False)
                out.write(data[cursor:a]);out.write(body);cursor=b;pages+=1
            p=data.find(OPEN,e)
        out.write(data[cursor:])
    print('pages',pages,flush=True)

if __name__=='__main__':
    cmd,setting,src,dest=sys.argv[1:];transform(Path(src),Path(dest),cmd=='d',setting)
