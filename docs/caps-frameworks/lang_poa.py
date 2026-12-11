import json,re,sys
sys.path.insert(0,'/tmp/work')
from wk2 import clean
from textclean import degarble
def summary(name):
    d=json.load(open(f'/tmp/dl/cells/{name}.json'))
    out=[]; term=None
    for p in d:
        tm=re.search(r'\(TERM\s*([1-4])\)',p['text']) or re.search(r'TERM\s*([1-4])',p['text'])
        full=json.dumps(p['rows'])
        if tm: term=int(tm.group(1))
        for r in p['rows']:
            for c in r:
                t=clean(c[4])
                m=re.search(r'SUMMARY OF FORMAL ASSESSMENT TASKS.*?TERM\s*([1-4])',t,re.I|re.S)
                if m: term=int(m.group(1))
        cells=[clean(c[4]) for r in p['rows'] for c in r]
        if not any(re.search(r'(SUMMARY OF )?FORMAL ASSESSMENT TASKS?:\s*(HOME|FIRST)|SUMMARY OF FORMAL',c,re.I) for c in cells): continue
        for c in cells:
            if re.match(r'^(FORMAL ASSESSMENT TASK|TASK)\s*\d',c,re.I):
                out.append(dict(term=term,page=p['page'],text=degarble(c)))
    return out
if __name__=='__main__':
    for x in summary(sys.argv[1]): print(x['term'],x['page'],x['text'].replace('\n',' | ')[:250])
