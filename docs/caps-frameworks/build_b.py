import json,re,sys
sys.path.insert(0,'/tmp/work')
from wk2 import clean
from build_a import para, flat
COLS=[('listening_speaking','listening'),('reading_viewing','reading'),('writing_presenting','writing'),('language_structures','language')]
def build(name):
    d=json.load(open(f'/tmp/dl/cells/{name}.json'))
    cyc=[]; formal=[]; cur=None; term=None; header=None; fcur=None
    try: txt=open(f'/tmp/dl/atp/{name}.txt').read().split('\f')
    except OSError: txt=[]
    for p in d:
        tx=txt[p['page']-1] if p['page']-1<len(txt) else ''
        tm=re.search(r'\(TERM\s*([1-4])\)',tx) or re.search(r'\(TERM\s*([1-4])\)',p['text'],re.I) or re.search(r'\bTERM\s*([1-4])\b',p['text'])
        if re.search(r'\(TERM\s*([1-4])\)',tx):
            nt=int(tm.group(1))
            if term is None or nt>term: term=nt; cur=None
        for row in sorted(p['rows'],key=lambda r:min(c[1] for c in r)):
            cells=[(c[0],c[2],clean(c[4])) for c in sorted(row) if clean(c[4])]
            hk={}
            for x0,x1,t in cells:
                for k,lab in COLS:
                    if t.lower().startswith(lab): hk[k]=(x0,x1)
            if len(hk)>=3:
                header=hk; 
                if tm: 
                    nt=int(tm.group(1))
                    if term is None or nt>term: term=nt; cur=None
                continue
            tc=[c for c in cells if re.fullmatch(r'TERM\s*[1-4]',c[2],re.I)]
            if tc: 
                nt=int(tc[0][2][-1])
                if term is None or nt>term: term=nt; cur=None
                continue
            if not header or term is None or not cells: continue
            first=min(v[0] for v in header.values())
            wk=[c for c in cells if c[1]<=first+8 and re.fullmatch(r'\d{1,2}\s*[-–&]\s*\d{1,2}|\d{1,2}',c[2])]
            body=[c for c in cells if c not in wk and c[1]>first-2]
            joined=' '.join(c[2] for c in cells if not (c[1]<=first+8 and len(c[2])<4))
            # formal task / full-width rows
            if re.search(r'FORMAL ASSESSMENT TASK|^\s*TASK\s*\d|FORMAL ASSESSMENT:|TERM\s*\d\s*(CONTROLLED|TEST|EXAM)|CONTROLLED TEST|EXAMINATION',joined,re.I) and len(body)<=2:
                fcur=dict(term=term,text=joined,page=p['page'],after=cur['weeks'] if cur else ''); formal.append(fcur); continue
            if len(body)==1 and fcur and not wk and body[0][1]-body[0][0]>300:
                fcur['text']+='\n'+joined; continue
            if len(body)==1 and body[0][1]-body[0][0]>400 and not wk:
                # full-width note
                if cur: cur.setdefault('notes',[]).append(joined)
                continue
            fcur=None
            if wk:
                cur=dict(term=term,weeks=re.sub(r'\s','',wk[0][2]).replace('&','-'),page=p['page'])
                cyc.append(cur)
            if not cur: continue
            for x0,x1,t in body:
                best=max(header.items(),key=lambda kv:min(kv[1][1],x1)-max(kv[1][0],x0))
                if min(best[1][1],x1)-max(best[1][0],x0)<=0: continue
                cur[best[0]]=(cur.get(best[0],'')+'\n'+t).strip()
    for c in cyc:
        for k,_ in COLS:
            if k in c: c[k]=para(c[k])
    return cyc,formal
if __name__=='__main__':
    c,f=build(sys.argv[1])
    for x in c: print(x['term'],x['weeks'],'|',flat(x.get('reading_viewing',''))[:50],'|',flat(x.get('writing_presenting',''))[:40],'|',[len(x.get(k,'')) for k,_ in COLS])
    for x in f: print('F',x['term'],x['after'],flat(x['text'])[:140])
