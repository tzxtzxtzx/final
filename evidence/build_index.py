"""Publish task keys and available evidence types only."""
from benchmark import load,OUT
import json


def index():
    result={}
    for name,column in [('snapshots','audit'),('check_calls','audit'),('replicate_calls','audit'),
                        ('review15','traces'),('loss_audit','runs'),('real_patches','field'),('scope_field','scope')]:
        for r in load(name):
            row=result.setdefault(r['task'],{})
            row[column]=row.get(column,0)+1
    return dict(sorted(result.items()))


if __name__=='__main__':
    (OUT/'index-data.js').write_text('const taskIndex='+json.dumps(index(),separators=(',',':'))+';\n',encoding='utf8')
