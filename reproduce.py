"""Rebuild or restore this frozen enwik9-only WNC1 candidate."""
import argparse
import array
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
ORIGINAL='159b85351e5f76e60cbe32e04c677847a9ecba3adc79addab6f4c6c7aa3744bc'
OPEN=b'  <page>\n'
CLOSE=b'  </page>\n'
PAGE_ID=re.compile(rb'^    <id>([0-9]+)</id>\n',re.M)

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as r:
        for b in iter(lambda:r.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def order_pages(source,dest):
    seq=array.array('I')
    seq.frombytes(lzma.decompress((HERE/'order.u32le.xz').read_bytes()))
    if sys.byteorder!='little':seq.byteswap()
    data=source.read_bytes();view=memoryview(data)
    first=data.index(OPEN);p=first;page={}
    while data[p:p+len(OPEN)]==OPEN:
        end=data.find(CLOSE,p)
        if end<0:break
        end+=len(CLOSE)
        page[int(PAGE_ID.search(data,p,end)[1])]=(p,end)
        p=end
    if len(seq)!=243425 or len(set(seq))!=len(seq) or set(seq)!=set(page):raise ValueError('frozen page order')
    with dest.open('wb') as out:
        out.write(view[:first])
        for i in seq:
            l,r=page[i];out.write(view[l:r])
        out.write(view[p:])

def encode(source,dest,scratch,mode,expected):
    if sha(source)!=ORIGINAL:raise ValueError('input must be the original enwik9')
    wine=os.environ.get('WPP_WINE') or shutil.which('wine64') or shutil.which('wine')
    if not wine:raise RuntimeError('set WPP_WINE to the Wine64 launcher path')
    cxx=os.environ.get('CXX','g++')
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        work=Path(temp);assets=work/'source'
        zipfile.ZipFile(HERE/'decoder.zip').extractall(assets)
        encoder = HERE / 'DURILCA-encoder.exe'
        if sha(encoder) != '466b114de9473943ec8edb49f470e43cdf856b16080fd536ccaff00d097d52ae':
            raise ValueError('incorrect encoder-only executable')
        shutil.copyfile(encoder, assets/'DURILCA.exe')
        sys.path.insert(0,str(assets))
        import columns,prepare,revision,header_split,header_predict
        def run(args,cwd=work):
            print(' '.join(map(str,args)),flush=True)
            subprocess.run(args,cwd=cwd,check=True)
        def compile(src,out):
            run([cxx,'-w','-O2','-std=c++17','-ffp-contract=off',assets/src,'-o',work/out])
        def dur(path,order,mem,text,stamp):
            os.utime(path,(stamp,stamp))
            if text:os.link(work/'EnWiki.fsd',path.parent/'EnWiki.fsd')
            run([wine,assets/'DURILCA.exe','e',f'-m{mem}',f'-o{order}',f'-t{2 if text else 0}',path.name],path.parent)
            return path.with_name(path.name+'.dur')
        print('Extracting the supplied Durilca dictionary',flush=True)
        shutil.copy(assets/'EnWiki.dur',work/'dictionary.dur')
        run([wine,assets/'DURILCA.exe','d','dictionary.dur'])
        compile('codec.cpp','census');compile('native_comments.cpp','comment')
        order_pages(source,work/'ordered')
        run([work/'comment','e','ordered','stubs']);(work/'ordered').unlink()
        run([work/'census','e','stubs','values'])
        (work/'censusfield').mkdir();field=work/'censusfield/meta'
        field.write_bytes(columns.partition((work/'valuesp').read_bytes()+(work/'values').read_bytes(),False))
        if mode in (10,12):
            first=dur(field,4,400,False,1796449829)
        else:
            compile('ppmopt.cpp','ppmopt');first=work/'fields.ppo'
            run([work/'ppmopt','c',field,first])
        prepare.convert(work/'stubs',work/'revised');(work/'stubs').unlink()
        (work/'main').mkdir()
        revision.convert(work/'revised',work/'main/enwik9',work/'allheaders',False)
        (work/'revised').unlink()
        (work/'wordfield').mkdir(); (work/'headfield').mkdir()
        header_split.encode(work/'allheaders',work/'baseheaders',work/'wordfield/words')
        heads=work/'headfield/headers'
        heads.write_bytes(header_predict.convert((work/'baseheaders').read_bytes(),False))
        second=dur(heads,5,350,False,1796452046)
        third=dur(work/'wordfield/words',41,350,True,1796451690)
        if mode in (12,13):
            from wiki import transform as title_transform
            (work/'main/enwik9').replace(work/'untitled')
            title_transform(work/'untitled',work/'main/enwik9',False,'title')
            (work/'untitled').unlink()
        main=dur(work/'main/enwik9',41,13000,True,1796456520 if mode in (12,13) else 1796451137)
        aux=struct.pack('<II',first.stat().st_size,second.stat().st_size)+first.read_bytes()+second.read_bytes()+third.read_bytes()
        with dest.open('wb') as out, main.open('rb') as src:
            out.write(struct.pack('<4sBI',b'WNC1',mode,len(aux)));out.write(aux);shutil.copyfileobj(src,out)
    actual=sha(dest)
    print('archive SHA-256',actual,flush=True)
    if actual!=expected:raise ValueError('re-encoded archive differs from the frozen SHA-256')

def repack(source,dest,scratch,score):
    if score['mode'] not in (11,13):raise ValueError('repack requires the PPM-Opt variant')
    wine=os.environ.get('WPP_WINE') or shutil.which('wine64') or shutil.which('wine')
    if not wine:raise RuntimeError('set WPP_WINE to the Wine64 launcher path')
    with source.open('rb') as src,tempfile.TemporaryDirectory(dir=scratch) as temp:
        work=Path(temp).resolve(); assets=work/'source'
        fmt,mode,total=struct.unpack('<4sBI',src.read(9))
        if fmt!=b'WNC1' or mode!=score['mode']-1:raise ValueError('expected the pure Durilca WNC1 archive')
        aux=src.read(total); census,header=struct.unpack('<II',aux[:8])
        (work/'census-field.dur').write_bytes(aux[8:8+census])
        z=zipfile.ZipFile(HERE/'decoder.zip');z.extractall(assets)
        subprocess.run([wine,assets/'DURILCA.exe','d','census-field.dur'],cwd=work,check=True)
        subprocess.run([os.environ.get('CXX','g++'),'-O2','-std=c++17',assets/'ppmopt.cpp','-o',work/'ppmopt'],check=True)
        subprocess.run([work/'ppmopt','c','meta','field.ppo'],cwd=work,check=True)
        replacement=(work/'field.ppo').read_bytes()
        side=struct.pack('<II',len(replacement),header)+replacement+aux[8+census:]
        with dest.open('wb') as out:
            out.write(struct.pack('<4sBI',b'WNC1',score['mode'],len(side)));out.write(side);shutil.copyfileobj(src,out)
    if sha(dest)!=score['archive_sha256']:raise ValueError('repacked archive differs from frozen bytes')
    print('repacked archive SHA-256',score['archive_sha256'])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    e=sub.add_parser('encode');e.add_argument('source',type=Path);e.add_argument('output',type=Path);e.add_argument('--scratch',type=Path)
    r=sub.add_parser('repack');r.add_argument('source',type=Path);r.add_argument('output',type=Path);r.add_argument('--scratch',type=Path)
    d=sub.add_parser('decode');d.add_argument('output',type=Path);d.add_argument('--scratch',type=Path)
    sub.add_parser('verify-files')
    a=parser.parse_args()
    score=json.loads((HERE/'score.json').read_text())
    for file,key in [('decoder.zip','decoder'),('archive.wnc','archive')]:
        path=HERE/file
        if path.stat().st_size!=score[key] or sha(path)!=score[key+'_sha256']:
            raise ValueError(f'{file} differs from frozen artifact')
    if a.command=='verify-files':
        print('archive + decoder:',score['total'],'bytes');return
    if a.output.exists():raise FileExistsError(a.output)
    scratch=a.scratch.resolve() if a.scratch else None
    if a.command=='repack':
        repack(a.source.resolve(),a.output.resolve(),scratch,score)
    elif a.command=='encode':
        encode(a.source.resolve(),a.output.resolve(),scratch,score['mode'],score['archive_sha256'])
    else:
        with tempfile.TemporaryDirectory(dir=scratch) as temp:
            assets=Path(temp)/'decoder'
            zipfile.ZipFile(HERE/'decoder.zip').extractall(assets)
            subprocess.run([sys.executable,assets/'decode.py',HERE/'archive.wnc',a.output.resolve(),'--scratch',temp],check=True)
        if sha(a.output)!=ORIGINAL or a.output.stat().st_size!=10**9:raise ValueError('enwik9 restore mismatch')
        print('enwik9 SHA-256',ORIGINAL)

if __name__=='__main__':main()
