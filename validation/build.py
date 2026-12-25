"""Run offline, rebuild all derived tables and embed only aggregate patch statistics."""
from collections import defaultdict
import json
import subprocess
import sys
from acquire import OUT,read

NAMES={'agentless':'MCTS-Refine-7B','oh_kimi':'OpenHands · Kimi K2','oh_gpt5':'OpenHands · GPT-5',
       'oh_qwen':'OpenHands · Qwen3-Coder 480B','frog':'FrogMini 14B',
       'live_gemini':'Live · Gemini 3 Pro','live_opus':'Live · Opus 4.5','oh_opus':'OpenHands · Opus 4.5'}


def build_view():
    groups=defaultdict(list)
    for r in read(OUT/'scores.csv'):
        groups[r['instance_id']].append([NAMES[r['submission']],int(r['resolved']),float(r['file_jaccard']),
            int(r['hits']),int(r['gold_positions']),float(r['func_recall']) if r['func_recall'] else None])
    data=[dict(t=x['instance_id'],r=x['repo'],v=groups[x['instance_id']]) for x in read(OUT/'task_ranks.csv')]
    assert len(data)==245 and all(len(d['v'])==8 for d in data)
    html=OUT/'view.html'
    before,after=html.read_text(encoding='utf8').split('/*DATA*/')
    text=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    html.write_text(before+'/*DATA*/'+text+'/*END*/'+after.split('/*END*/')[1],encoding='utf8',newline='\n')


if __name__=='__main__':
    for f in ('controls.py','behavior.py','test_validation.py'):
        subprocess.run([sys.executable,str(OUT/f)],check=True)
    build_view()
    print('Rebuilt all validation outputs')
