"""Check an exported human review locally. No raw text or identifiers in the report."""
import argparse
import json
from pathlib import Path
from audit import DATA, digest


def summary(state, data, version):
    if state.get('version') != version:
        raise ValueError('Review version mismatch. Use its original page.')
    if not str(state.get('who') or '').strip():
        raise ValueError('Fill in a reviewer alias locally.')
    answers = state['answers']
    rows, issues = [], []
    for run in data['runs']:
        ident = run['id']
        if not state['verdicts'].get(ident,'').strip():
            raise ValueError(ident+' missing trajectory conclusion')
        diff, uncertain, errors = [], [], []
        for n,(label,flag) in enumerate(run['checks'],1):
            key = f'{ident}-{n}'
            a = answers.get(key,{})
            kind, error = a.get('label'), a.get('error')
            if (kind not in {'read','search','edit','test','submit','aux','other','?'}
                    or error not in {'0','1','?'} or not a.get('time')):
                raise ValueError(key+' incomplete')
            if '?' in (kind,error):
                if not a.get('note','').strip():
                    raise ValueError(key+' explain the uncertainty')
                uncertain.append(n)
            if kind not in (label,'?'):
                diff.append(n)
            if error not in (flag,'?'):
                errors.append(n)
        rows.append(dict(audit_id=ident,steps=len(run['checks']),label_differences=diff,
                         error_differences=errors,uncertain=uncertain))
    for case in data['cases']:
        key = case['id']+'-1'
        a = answers.get(key,{})
        if a.get('label') not in {'ok','issue','?'} or not a.get('time'):
            raise ValueError(key+' incomplete')
        if a['label']!='ok':
            if not a.get('note','').strip():
                raise ValueError(key+' explain the issue')
            issues.append(case['id'])
    return dict(runs=rows,case_count=len(data['cases']),cases_to_review=issues)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('export',type=Path)
    parser.add_argument('--page',type=Path,default=DATA/'audit'/'开始复核.html',
                        help='original offline page for an older review export')
    args = parser.parse_args()
    page = args.page.read_text(encoding='utf8')
    content = page.split('<script id="data" type="application/json">',1)[1].split('</script>',1)[0]
    result = summary(json.loads(args.export.read_bytes()),json.loads(content),digest(content.encode())[:16])
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
