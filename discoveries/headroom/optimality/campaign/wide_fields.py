"""Build and evaluate the outward-rounded table of circular influence coefficients."""
import argparse
import json
from functools import lru_cache
from pathlib import Path
import struct
import subprocess
from common import HERE,WORK
from interval import I,S

# Exact micrometres. The files are caches, each run can rebuild from source.
DIM=(19015000,1750000,340000,1795000)
GRIDS=(32,48,64,96,128)
SRC=HERE/'wide_kernel.cpp'
HEADER=HERE/'circular.hpp'
BIN=WORK/'wide_kernel'


def compile_kernel(src=SRC, binary_path=BIN):
    WORK.mkdir(exist_ok=True,parents=True)
    subprocess.run(['g++','-Wall','-Wextra','-O3','-std=c++20','-ffp-contract=off',
                    '-fno-fast-math',src,'-o',binary_path],check=True)


def binary(k,force=False):
    # Rebuild on changes, including a changed choice of dimensions.
    key='_'.join(map(str,[k,*DIM]))
    file=WORK/f'wide_{key}.bin'
    if not BIN.exists() or BIN.stat().st_mtime_ns<max(SRC.stat().st_mtime_ns,HEADER.stat().st_mtime_ns):
        compile_kernel()
    if force or not file.exists() or file.stat().st_mtime_ns<BIN.stat().st_mtime_ns:
        tmp=file.with_suffix('.partial')
        with tmp.open('wb') as out:
            subprocess.run([BIN],stdout=out,input=(key.replace('_',' ')+'\n').encode(),check=True)
        tmp.replace(file)
    assert file.stat().st_size==(2*k*k+97)*4*8*8
    return file


def read_rows(k):
    return decode(binary(k),2*k*k+97,4)


def decode(file,nrows,nsources):
    with file.open('rb') as f:
        # Convert native binary64 endpoints into integer multiples of 1e-32
        # with another outward rounding, without decimal conversion.
        for _ in range(nrows):
            row=[]
            for _ in range(nsources):
                slot=[]
                for a,b in struct.iter_unpack('<dd',f.read(64)):
                    p,q=a.as_integer_ratio()
                    u,v=b.as_integer_ratio()
                    slot.append(I(p*S//q,-((-u*S)//v)))
                row.append(slot)
            yield row
        assert not f.read(1)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser()
    parser.add_argument('k',type=int,nargs='*',default=GRIDS)
    parser.add_argument('--rebuild',action='store_true')
    opt=parser.parse_args()
    if opt.rebuild:compile_kernel()
    for k in opt.k:
        print(binary(k,opt.rebuild),flush=True)
