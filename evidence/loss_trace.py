"""Extract observed failure sites and index effects without executing SQL or patches."""
import hashlib
import re
from benchmark import load,write


def index_trace(log):
    match=re.search(r'AssertionError: (\d+) != 0 : \1 queries executed, 0 expected\nCaptured queries were:\n(.*?)\n-{10}',log,re.S)
    if not match:
        raise ValueError('missing query block')
    sql=match[2]
    steps=re.findall(r'^(\d+)\. ',sql,re.M)
    if list(map(int,steps))!=list(range(1,int(match[1])+1)):
        raise ValueError('incomplete query log')
    changes=re.findall(r'^\d+\. (DROP|CREATE) INDEX "([^"]+)"',sql,re.M)
    if len(changes)!=2 or changes[0]!=('DROP','new_pony_test_idx') or changes[1][0]!='CREATE':
        raise ValueError('unexpected index sequence')
    return dict(queries=len(steps),removed=changes[0][1],created=changes[1][1],
                same_name=int(changes[1][1]==changes[0][1]))


def main():
    from real_inputs import DATA,local
    from loss_fetch import jobs
    from decay_trace import trace
    results=[]
    for r in load('decay_queue'):
        if r['signature']!='zero_query':
            continue
        raw=(DATA/'decay'/(r['agent']+'.txt')).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==r['log_sha256']
        text=raw.decode(errors='replace').replace('\r','')
        assert trace(text)[0]=='zero_query'
        effect=index_trace(text)
        assert effect['queries']==int(r['queries'])
        results.append(dict(agent=r['agent'],patch=r['patch'],**effect,state=r['state']))
    write('loss_index.csv',results)
    urls={(p.parent.name,p.stem):(p,url) for p,url in jobs()}
    sites=[]
    for r in load('loss_candidates'):
        t,a=r['task'],r['agent']
        if (t,a) not in urls:
            continue
        path,url=urls[t,a]
        raw=path.read_bytes()
        patch=local(a,t,'patch.diff').read_bytes()
        assert hashlib.sha256(patch).hexdigest()==r['patch']
        diff=patch.decode().split('diff --git a/'+r['path']+' b/'+r['path']+'\n')[1].split('diff --git ')[0]
        removed={x[1:].strip() for x in diff.splitlines() if x.startswith('-')}
        frames=re.findall(re.escape(r['path'])+r'", line (\d+), in '+r['method']+r'\n\s*([^\n]+)',raw.decode(errors='replace').replace('\r',''))
        if len(frames)!=1:
            raise ValueError((t,a,frames))
        line,statement=frames[0]
        sites.append(dict(**r,line=line,statement=statement,exact_removed_line=int(statement.strip() in removed),
                          log_sha256=hashlib.sha256(raw).hexdigest(),url=url))
    write('loss_sites.csv',sites)


if __name__=='__main__':
    main()
