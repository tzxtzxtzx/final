"""Context gate for duplicate-looking statements from archived edits."""
import ast
import textwrap
from autosmt_sources import population,digest
from transfer_inputs import fragments
from semantic_agents import MODELS,CACHE,predictions
from whole_inputs import load,write


def review():
    pool=population()
    units=load('autosmt_units')
    groups=load('whole_groups')
    out=[]
    for r in load('signal_equiv'):
        if not r['classes'] or r['players']==r['classes']:
            continue
        g=groups[int(r['row'])-1]
        t=g['task']
        if g['source']=='reference':
            v=units[int(g['unit'])-1]
            y=next(w[3] for w in fragments(pool[t])
                   if digest(w[0].encode())==v['file'] and str(w[1])==v['hunk'])
            if g['full_parse']=='0':
                verdict='fragment'
            else:
                body=ast.parse(textwrap.dedent(y)).body
                pairs=[(a,b) for a,b in zip(body,body[1:]) if isinstance(a,ast.Assert)
                       and isinstance(b,ast.Assert) and ast.dump(a.test)==ast.dump(b.test)]
                verdict='adjacent_duplicate' if pairs else 'unknown'
        else:
            m=next(m for m in MODELS if m['id']==g['agent'])
            patches=predictions(CACHE/m['id']/m['artifact'])[t]
            matches=[p for p in patches if p.count("+        self.assertEqual(path, 'django.db.models.Value')")==2]
            if len(matches)!=1:
                raise ValueError('inspect source context')
            between=matches[0].split("+        self.assertEqual(path, 'django.db.models.Value')")[1]
            verdict='separate_functions' if 'def test_deconstruct_output_field' in between else 'unknown'
        out.append(dict(row=r['row'],task=t,unit=g['unit'],agent=g['agent'],verdict=verdict,
                        original_score=g['fine']))
    write('signal_context.csv',out)


if __name__=='__main__':
    review()
