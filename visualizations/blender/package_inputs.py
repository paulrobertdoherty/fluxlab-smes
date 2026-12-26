"""Archive the seven non-versioned ResultSets byte-for-byte inside this visualization."""
from pathlib import Path
import gzip,json,hashlib
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[1]
CACHE=BASE/'cache'
def archive_path(path):
    return CACHE/'solves'/(path.name+'.gz')

def read_bytes(path):
    if path.is_file(): return path.read_bytes()
    return gzip.decompress(archive_path(path).read_bytes())

def archive():
    (CACHE/'solves').mkdir(exist_ok=True)
    for entry in json.loads((CACHE/'summary_data.json').read_bytes())['results'].values():
        path=ROOT/entry['file']
        if 'target' not in path.parts: continue
        buf=read_bytes(path)
        assert hashlib.sha256(buf).hexdigest()==entry['sha256']
        dest=archive_path(path)
        dest.write_bytes(gzip.compress(buf,compresslevel=6,mtime=0))
        assert gzip.decompress(dest.read_bytes())==buf
        print(dest.name, dest.stat().st_size)
if __name__=='__main__': archive()
