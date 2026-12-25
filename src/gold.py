"""Fetch the four pilot references for offline evaluation only."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from collect import sample
from download import DATA, get
import json
import xml.etree.ElementTree as ET


def gold(task):
    keys=ET.parse(DATA/'tasks.xml').findall('.//{*}Key')
    order=sorted(k.text.split('/')[-1][:-5] for k in keys if k.text.endswith('.json'))
    query=urlencode(dict(dataset='princeton-nlp/SWE-bench_Verified',config='default',
                         split='test',offset=order.index(task),length=1))
    p=get('https://datasets-server.huggingface.co/rows?'+query, DATA/'oracle'/'references'/(task+'.json'))
    row, = json.loads(p.read_bytes())['rows']
    if row['row']['instance_id'] != task or not row['row']['patch']:
        raise ValueError(task)
    print(task,'OK')


if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(gold,sample()[:4]))
