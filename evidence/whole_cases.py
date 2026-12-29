"""Explicit projections for archived examples and small independent controls."""
import json
from itertools import product
from whole_score import game
from whole_inputs import DATA,LOCAL,write,load
from transfer_real import patterns
from transfer_inputs import LOCAL as TRANSFER


def examples():
    # Normalize compiled patterns to their text only.
    r=next(r for r in load('transfer_cases') if r['kind']=='normalized_text')
    meta,x,y=json.loads(TRANSFER.read_bytes())[int(r['unit'])-1]
    for name,words in patterns(x,y):
        p=('patterns',)
        shape=(p,'eq',len(words),True)
        checks=[[shape]]+[[(p+(i,),'eq',s,False)] for i,s in enumerate(words)]
        yield name,'archived_text_projection',game([[(p,'eq',words,False)]],checks)
    p=('x',)
    lower=(p,'ge',4,False)
    upper=(p,'le',4,False)
    target=(p,'eq',4,False)
    yield 'interval','control',game([[target]],[[lower],[upper]])
    yield 'duplicate','control',game([[target]],[[target],[target]])
    yield 'mixed','control',game([[(('a',),'eq',[1,2],False)],[target]],
                                [[(('a',),'eq',[1,3],False)],[target]])
    # Sensitivity: exact text, two tokens and length as old requirements.
    edits=json.loads(LOCAL.read_bytes())
    _,x,y=next(e for e in edits if e[0]['task'].endswith('-13933') and e[0]['step']==40)
    if 'Select a valid choice' not in x or 'is not one of the available choices' not in x:
        raise ValueError('old form changed')
    a=('errors',)
    size=(a,'eq',1,True)
    words=['Select a valid choice','is not one of the available choices']
    if not all(w in y for w in words) or 'len(' not in y:
        raise ValueError('new form changed')
    checks=[[size]]+[[ (a+(0,),'has',w,False) ] for w in words]
    for label,old in [('exact',[[ (a,'eq',[words[0]+'. That choice '+words[1]+'.'],False) ]]),
                      ('relaxed',[[q for line in checks for q in line]])]:
        yield '13933_'+label,'archived' if label=='exact' else 'alternative_requirement',game(old,checks)


def probes():
    edits=json.loads(LOCAL.read_bytes())
    def edit(num,step,old,new):
        v,x,y=next(e for e in edits if e[0]['task'].endswith('-'+str(num)) and e[0]['step']==step)
        if old not in x or new not in y:
            raise ValueError('unexpected edit')
        return dict(task=v['task'],agent=v['agent'],step=step,delta=v['delta'])
    meta=edit(16256,56,'author_books_count == 5','author_books_count >= 4')
    for a,b in product(range(3,7),range(2,6)):
        yield dict(**meta,state=f'{a},{b}',old=int(a==5 and b==4),new=int(a>=4 and b>=3))
    meta=edit(16256,62,'post.blog_id == blog.id','blog_posts_count == 3')
    for n,all_ok in product([2,3],[True,False]):
        # tags count held at three, tag membership valid.
        yield dict(**meta,state=f'{n},all_posts_match={all_ok}',old=int(all_ok),new=int(n==3))
    meta=edit(16938,50,'tag1','"tags"')
    for tags in ([],[12],[1,2],['tag1','tag2']):
        s=json.dumps([dict(model='demo.test',pk=12,fields=dict(tags=tags))])
        yield dict(**meta,state=s,old=int(all(w in s for w in ('test','tag1','tag2'))),
                   new=int(all(w in s for w in ('test','tags','1','2'))))
    meta=edit(14089,13,'2.5, True','2.5, False')
    for last in (True,False):
        actual=list(reversed(dict.fromkeys([1,'a',2.5,last])))
        yield dict(**meta,state=repr(actual),old=int(actual==[True,2.5,'a',1]),new=int(actual==[False,2.5,'a',1]))
    meta=edit(16429,32,'assert "month" in result','assert "week" in result or')
    for word in ('day','week','month'):
        yield dict(**meta,state=word,old=int(word=='month'),new=int(word in ('week','month')))


if __name__=='__main__':
    rows=[]
    for case,kind,g in examples():
        for layer in ('coarse','fine','balanced'):
            result=g[layer]
            for i,(phi,loss,alone) in enumerate(result['parts']):
                rows.append(dict(case=case,kind=kind,layer=layer,player=i,score=str(result['score']),
                                 shapley=str(phi),loss=str(loss),alone=str(alone),
                                 joint=result['synergy'],minimum=result['size']))
    write('whole_cases.csv',rows)
    write('whole_probes.csv',list(probes()))
