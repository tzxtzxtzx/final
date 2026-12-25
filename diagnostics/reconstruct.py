"""Compare entire reconstructed source texts, including whitespace, at each edit."""
from signals import ROOT, save, read
from corpus import CACHE, file_index, gold, legacy_patch, panel, positions, role
from process import gather
from replay import rebuild
from structural import sections


def main():
    population = {(r['instance_id'],r['agent']) for r in read(ROOT/'deepening/replay_runs.csv')
                  if r['status']=='ok'}
    index = {(t,f):k for t,f,k,_ in file_index(gold(),panel())}
    rows = []
    for r,seq in gather():
        t,a = r['instance_id'],r['agent']
        if (t,a) not in population:
            continue
        patch = legacy_patch(r)
        paths,added,_ = positions(patch)
        parts = sections(patch)
        files,updates = {},[]
        for f in sorted(paths-added):
            if not f.endswith('.py') or role(t,f)!='source':
                continue
            src = (CACHE/index[t,f]).read_text(encoding='utf-8-sig')
            files[f] = src
            status,snaps = rebuild(src,parts[f],f,[x for x in seq if x['src'] and f in x['files']])
            assert status=='ok'
            updates.extend((s,f,content,check) for s,content,check in snaps)
        # Full text equality, not a bag of characters or AST counts.
        seen = {tuple(files.values()):0}
        for step,f,content,check in sorted(updates):
            files[f]=content
            state = tuple(files.values())
            rows.append(dict(instance_id=t,agent=a,step=step,snapshot=check,returned=int(state in seen),
                             prior_text_step=seen.get(state)))
            seen[state]=step
    assert len(rows)==535
    save('text_states',rows)


if __name__=='__main__':
    main()
