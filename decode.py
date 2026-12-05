"""Restore a WNC1 archive with Python 3, GCC C++17 and Wine64 on Linux x86-64."""
import argparse
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from restore import restore

ROOT = Path(__file__).resolve().parent
HEADER = struct.Struct('<4sBI')
MODES = {0,1,5,6,7,8,9,10,11,12,13}

def run(args, cwd):
    subprocess.run(args, cwd=cwd, check=True)

def prepare_aux(aux, mode, tmp, command):
    from columns import partition
    if mode>=8:
        count=1 if mode==8 else 2
        lengths=struct.unpack('<'+'I'*count,aux[:4*count])
        start=4*count;parts=[]
        for length in lengths:
            parts.append(aux[start:start+length]);start+=length
        parts.append(aux[start:])
    else:
        parts=[aux]
    names=('census-side.dur','revision.dur','words.dur')
    for part,name in zip(parts,names):
        (tmp/name).write_bytes(part)
        if mode in (11,13) and name=='census-side.dur':
            cxx=os.environ.get('CXX') or 'g++'
            run([cxx,'-O2','-std=c++17',str(ROOT/'ppmopt.cpp'),'-o','ppmopt'],tmp)
            run(['./ppmopt','d',name,'meta'],tmp)
        else:
            run(command+[name],tmp)
    (tmp/'metadata').write_bytes(partition((tmp/'meta').read_bytes(),True))
    if mode>=10:
        from header_predict import convert
        (tmp/'headers').write_bytes(convert((tmp/'headers').read_bytes(),True))
    if mode>=9:
        from header_split import decode as expand_comments
        expand_comments(tmp/'headers',tmp/'words',tmp/'allheaders')
        (tmp/'allheaders').replace(tmp/'headers')

def decode(archive, output, scratch):
    with tempfile.TemporaryDirectory(dir=scratch) as folder:
        tmp=Path(folder).resolve()
        with archive.open('rb') as source:
            magic,mode,aux_size=HEADER.unpack(source.read(HEADER.size))
            if magic!=b'WNC1' or mode not in MODES or bool(mode>=5)!=bool(aux_size):
                raise ValueError('invalid WNC1 envelope')
            aux=source.read(aux_size)
            if len(aux)!=aux_size: raise ValueError('incomplete WNC1 side stream')
            with (tmp/'payload.dur').open('wb') as main: shutil.copyfileobj(source,main)
        wine=os.environ.get('WPP_WINE') or shutil.which('wine64') or shutil.which('wine')
        command=[wine,str(ROOT/'UnDur.exe')]
        shutil.copyfile(ROOT/'EnWiki.dur',tmp/'dictionary.dur')
        run(command+['dictionary.dur'],tmp)
        if mode>=5:prepare_aux(aux,mode,tmp,command)
        run(command+['payload.dur'],tmp)
        cxx=os.environ.get('CXX') or 'g++'
        current=tmp/'enwik9'
        if mode>=12:
            from wiki import transform as expand_titles
            expand_titles(current,tmp/'titled',True,'title')
            current=tmp/'titled'
        if mode>=8:
            from revision import convert as expand_revision
            expand_revision(current,tmp/'revised',tmp/'headers',True)
            current=tmp/'revised'
        if mode>=5:
            from prepare import convert
            convert(current,tmp/'stubs',True)
            run([cxx,'-w','-O2','-std=c++17','-ffp-contract=off','-DDECODER_ONLY',str(ROOT/'codec.cpp'),'-o','census'],tmp)
            run(['./census','d','stubs','metadata'],tmp)
            current=tmp/'stubs'
        if mode in (1,6) or mode>=7:
            src='native_comments.cpp' if mode>=7 else 'comment.cpp'
            run([cxx,'-O2','-std=c++17',str(ROOT/src),'-o','comment'],tmp)
            run(['./comment','d',str(current),'with-comments'],tmp)
            current=tmp/'with-comments'
        (tmp/'order').write_bytes(b'I')
        restore(current,tmp/'order',output)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--scratch',type=Path)
    a=p.parse_args();decode(a.archive.resolve(),a.output.resolve(),a.scratch)
