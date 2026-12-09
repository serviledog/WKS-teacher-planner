import json,re,sys
sys.path.insert(0,'/tmp/work')
from wk2 import clean
from build_a import para
STRANDS=[('life and living',1),('matter and materials',2),('energy and change',3),('planet earth and beyond',4)]
COLS=[('duration','duration'),('caps','caps topic'),('concepts','core concept'),('resources','resources'),('informal','informal')]
def build(name):
    d=json.load(open(f'/tmp/dl/cells/{name}.json'))
    topics=[]; cur=None; term=None; header=None; strand=None
    for p in d:
        if term is None: term=1
        for row in sorted(p['rows'],key=lambda r:min(c[1] for c in r)):
            cells=[(c[0],c[2],clean(c[4])) for c in sorted(row)]
            hk={}
            for x0,x1,t in cells:
                for k,lab in COLS:
                    if t.lower().startswith(lab): hk[k]=(x0,x1)
            if len(hk)>=3: header=hk; continue
            if not header or term is None: continue
            vals={}
            for x0,x1,t in cells:
                if not t: continue
                best=max(header.items(),key=lambda kv:min(kv[1][1],x1)-max(kv[1][0],x0))
                if min(best[1][1],x1)-max(best[1][0],x0)<=0: continue
                vals[best[0]]=(vals.get(best[0],'')+'\n'+t).strip()
            if not vals: continue
            joined=' '.join(vals.values())
            if 'SBA' in joined or (cur and cur.get('sba_open') and not vals.get('caps')):
                txt=re.sub(r'SBA\s*\(FORMAL ASSESSMENT\)','',joined).strip()
                if cur: 
                    cur['formal']=(cur.get('formal','')+'\n'+txt).strip(); cur['sba_open']=True
                continue
            if cur and cur.get('sba_open'):
                cur.pop('sba_open'); term+=1
            strand=STRANDS[min(term,4)-1][0].title().replace('And','and')
            if vals.get('caps') or (vals.get('concepts','').lower().startswith('remediation') ):
                title=vals.get('caps') or 'Remediation, revision and consolidation'
                if cur and cur['term']==term and title==cur['title']: pass
                else:
                    cur=dict(term=term,title=re.sub(r'\s+',' ',title),strand=strand,page=p['page'],pages=[p['page']])
                    topics.append(cur)
                    if title.startswith('Remediation'): vals.pop('concepts',None)
            if not cur: continue
            for k,v in vals.items():
                if k=='caps': continue
                if k=='duration':
                    cur['duration']=v.split('\n')[0]; continue
                cur[k]=(cur.get(k,'')+'\n'+v).strip()
            if p['page'] not in cur['pages']: cur['pages'].append(p['page'])
    for t in topics:
        t.pop('sba_open',None)
        for k in ('concepts','resources','informal'):
            if k in t: t[k]=para(t[k])
    return topics
if __name__=='__main__':
    for t in build(sys.argv[1]): print(t['term'],t['strand'],repr(t.get('formal','')[:60]),'|',t['title'][:60],'|',t.get('duration'),'| c',len(t.get('concepts','')),'r',len(t.get('resources','')),'i',len(t.get('informal','')),t['pages'])
