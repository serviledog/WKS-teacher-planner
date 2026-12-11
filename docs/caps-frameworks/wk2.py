import json,re,sys
WEEK=re.compile(r'^\s*WEEKS?\s*(\d+)?(?:\s*(?:-|–|&|AND|TO)\s*(\d+))?(\s*\(\d+ days?\)|\s+READINESS ASSESSMENT|\s*$)',re.I)
def clean(s): return re.sub(r'[ \t]+',' ',(s or '').replace('','•').replace('','•').replace('','•').replace('','-').replace('','✓')).strip()
KINDS=[('hours',r'HOURS|DURATION|TIME ALLOC'),('topic',r'^CAPS\s*$|CAPS\s*TOPIC|^TOPICS?\b|TOPICS?,? CONCEPTS|^THEME|STRAND'),('prereq',r'PRE-?\s?KNOWLED|PREREQ|PRE-? ?REQUI|PREVIOUS KNOW'),('resources',r'RESOURCE'),('informal',r'INFORMAL'),('formal',r'SBA|FORMAL|SCHOOL BASED'),('skills',r'^SKILLS'),('concepts',r'CONTENT|CONCEPT|CORE|KNOWLEDGE')]
def label_kind(l):
    L=re.sub(r'\s+',' ',l.upper())
    for k,p in KINDS:
        if re.search(p,L): return k
    return None
def wk_num(text,cols):
    # header text like 'WEEK 8' or 'WEEK' (number lost) -> fill by sequence
    m=WEEK.match(text)
    return m
def parse(name):
    d=json.load(open(f'/tmp/dl/cells/{name}.json'))
    out={}; term=None; header=None; carry=None; rawlabel=''
    for p in d:
        tm=re.search(r'\(TERM\s*([1-4])\)',p['text'],re.I) or re.search(r'\bTERM\s*([1-4])\b',p['text'],re.I)
        page_has_header=False; label=carry
        allc=[c for r in p['rows'] for c in r]
        def nested(c):
            return any(o is not c and o[0]<=c[0]+1 and o[2]>=c[2]-1 and o[1]<=c[1]+1 and o[3]>=c[3]-1 and (o[2]-o[0])*(o[3]-o[1])>(c[2]-c[0])*(c[3]-c[1])+4 and o[4].strip() for o in allc)
        rows=[[c for c in r if not nested(c)] for r in p['rows']]
        if tm and header and not any(len([c for c in r if WEEK.match(clean(c[4])) and len(clean(c[4]))<45])>=3 for r in rows): term=int(tm.group(1))
        for row in sorted([r for r in rows if r],key=lambda r:min(c[1] for c in r)):
            cells=[(c[0],c[2],clean(c[4])) for c in sorted(row)]
            hw=[c for c in cells if c[2] and WEEK.match(c[2]) and len(c[2])<45]
            if len(hw)>=3:
                cols=[]; prev=0
                for c in hw:
                    m=WEEK.match(c[2]); a=int(m.group(1)) if m.group(1) else prev+1; b=int(m.group(2)) if m.group(2) else a
                    cols.append((c[0],c[1],a,b)); prev=b
                header=cols; page_has_header=True; label=None
                t=[c for c in cells if re.match(r'TERM\s*[1-4]\b',c[2],re.I)]
                term=int(tm.group(1)) if tm else (int(re.match(r'TERM\s*([1-4])',t[0][2],re.I).group(1)) if t else term)
                continue
            if not header or term is None: continue
            left=header[0][0]
            for x0,x1,txt in cells:
                if x1<=left+6 and x0<70:
                    if txt:
                        k=label_kind(txt)
                        label=k or ('other:'+txt[:40]); rawlabel=txt
                    continue
                if x1<=left+6 or not txt or not label: continue
                ws=[(a,b) for c0,c1,a,b in header if min(c1,x1)-max(c0,x0)>0.5*min(c1-c0,x1-x0)]
                if not ws: continue
                cell=dict(label=rawlabel if label else '',kind=label,w0=ws[0][0],w1=ws[-1][1],text=txt,page=p['page'],cont=not page_has_header)
                L=out.setdefault(term,[])
                prevs=[c for c in L if c['page']==p['page']-1 and c['kind']==label and c['w0']==cell['w0'] and c['w1']==cell['w1']]
                if cell['cont'] and prevs and not any(c['page']==p['page'] and c['kind']==label and c['w0']==cell['w0'] for c in L):
                    prevs[-1]['text']+='\n'+txt; prevs[-1]['page']=p['page']; prevs[-1]['pages']=prevs[-1].get('pages',[prevs[-1]['page']-1])+[p['page']]
                else: L.append(cell)
        carry=label
    return out
if __name__=='__main__':
    t=parse(sys.argv[1])
    kinds=sys.argv[2].split(',') if len(sys.argv)>2 else ['topic','formal','hours']
    for term,cells in sorted(t.items()):
        print('TERM',term)
        for c in cells:
            if c['kind'] in kinds:
                print(f"  {c['kind']:8} w{c['w0']}-{c['w1']} p{c['page']}{'c' if c['cont'] else ''}: {c['text'][:100]!r}")
