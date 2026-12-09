import re,sys
sys.path.insert(0,'/tmp/work')
from wk2 import parse
from build_a import para, flat, is_upper_line
def wlabel(a,b): return f"Week {a}" if a==b else f"Weeks {a}–{b}"
def build(name,maxweek=None):
    terms=parse(name); topics=[]; formal=[]
    for term,cells in sorted(terms.items()):
        lo=min(c['w0'] for c in cells); hi=max(c['w1'] for c in cells)
        cur=None; area=None
        for c in cells:
            full=(c['w1']-c['w0']+1)>=0.75*(hi-lo+1) and c['w0']<=lo+1
            txt=c['text']
            if c['kind'] in ('formal',) or re.match(r'^\s*(SBA|FORMAL ASSESSMENT|FAT\b|Formal Assessment Task)',txt,re.I):
                formal.append(dict(term=term,w0=c['w0'],w1=c['w1'],text=para(txt),page=c['page'])); continue
            if c['kind'] in ('informal','resources','prereq'):
                if cur: cur.setdefault(c['kind'],[]).append((c['w0'],c['w1'],para(txt)))
                continue
            if full and len(flat(txt))<220:
                ls=[l for l in txt.split('\n') if l.strip()]
                if is_upper_line(ls[0]) and len(ls)<=3 and len(flat(txt))<60 and not re.search(r'minimum|time',txt,re.I):
                    area=flat(txt).title(); 
                    if c['kind']=='topic' or re.search(r'NUMBERS|PATTERNS|SPACE|MEASUREMENT|DATA',txt):
                        # content area: next full rows are topics
                        pass
                    cur=None
                    # treat as topic title also (FP languages)
                    cur=dict(term=term,title=flat(txt).split('(')[0].strip().title(),area=area,detail=flat(txt),cells=[],page=c['page'])
                    topics.append(cur); continue
                cur=dict(term=term,title=flat(txt)[:140],area=area,cells=[],page=c['page'])
                if topics and topics[-1] is not cur and topics[-1]['term']==term and not topics[-1]['cells'] and topics[-1].get('area')==area and topics[-1]['title'].upper()==area.upper() if area else False:
                    topics.pop()
                topics.append(cur); continue
            if cur is None:
                cur=dict(term=term,title=area or 'Term content',area=area,cells=[],page=c['page']); topics.append(cur)
            cur['cells'].append((c['w0'],c['w1'],para(txt)))
    for t in topics:
        ws=[(a,b) for a,b,_ in t['cells']]
        if ws: t['w0']=min(a for a,b in ws); t['w1']=max(b for a,b in ws)
        seen=[]; out=[]
        for a,b,x in sorted(t['cells'],key=lambda z:z[0]):
            out.append(f"{wlabel(a,b)}: {x}")
        t['concepts']='\n'.join(out)
        for k in ('informal','resources','prereq'):
            if k in t: t[k]='\n'.join(dict.fromkeys(f"{wlabel(a,b)}: {x}" for a,b,x in t[k]))
    topics=[t for t in topics if t['cells'] or t.get('detail')]
    return topics,formal
if __name__=='__main__':
    t,f=build(sys.argv[1])
    for x in t: print(x['term'],x.get('area'),'|',x['title'][:70],'|',x.get('w0'),x.get('w1'),len(x['concepts']))
    for x in f: print('F',x['term'],x['w0'],x['w1'],flat(x['text'])[:120])
