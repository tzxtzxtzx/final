"""Replicate version attribution with the fixed original extractor."""
from replicate_fetch import excluded, IDS
from validate_holdout import main
from benchmark import load
from replicate_integrity import ROOT,files
from hashlib import sha256


def verified(t):
    checks={r['artifact']:r for r in load('replicate_integrity') if r['task']==t}
    for name,(path,url) in zip(('trace','patch'),files(t),strict=True):
        clean=ROOT/t/path.name
        if clean.exists():
            path=clean
        if checks[name]['status']!='ok' or sha256(path.read_bytes()).hexdigest()!=checks[name]['sha256']:
            raise ValueError('Input digest mismatch: '+t)
        yield path,url

if __name__=='__main__':
    rows=load('replicate_ids')
    ids=[r['task'] for r in rows]
    assert len(set(ids))==len(ids)==60 and not excluded().intersection(ids)
    assert all(IDS[int(r['rank'])-1]==r['task'] for r in rows)
    main({'replication':ids},'replicate',verified)
