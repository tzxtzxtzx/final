"""Build a self-contained offline explorer from reviewed fields only."""
import json
from benchmark import load,OUT

if __name__=='__main__':
    data={n:load('real_'+n) for n in ['patches','matched','mutations','tasks','summary','configs','failures']}
    text=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    (OUT/'field-data.js').write_text('const db='+text+';\n',encoding='utf8')
