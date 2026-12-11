import re,sys,json
sys.path.insert(0,'/tmp/work')
from wk2 import parse
def lines(t): return [l.strip() for l in t.split('\n') if l.strip()]
def is_upper_line(l):
    letters=re.sub(r'[^A-Za-z]','',l)
    return len(letters)>=3 and letters.isupper()
def dehyph(t): return re.sub(r'(\w)\n(\w{1,3})\b(?=\n|$)',r'\1\2',t)
def heading(text):
    ls=lines(text)
    m=re.match(r'^([A-Z][A-Z0-9 ,&/\-–()]{3,}?)\s*:',ls[0]) if ls else None
    if m and not is_upper_line(ls[0]): return m.group(1).strip()
    out=[]; started=False
    for l in ls[:8]:
        if is_upper_line(l.rstrip(':')): out.append(l); started=True
        elif started: break
    t=' '.join(out).strip(' :')
    t=re.sub(r'\s+',' ',t)
    return t
FORMAL=re.compile(r'^\s*(REVISION\s*)?(FORMAL\s*ASSESS|ASSESSMENT\s*TASK|FORMAL$)',re.I)
def flat(t): return re.sub(r'\s*\n\s*',' ',t).strip()
def para(t):
    # keep bullets on new lines, join wrapped lines
    out=[]
    for l in lines(t):
        if out and not re.match(r'^[•\-–‒o▪➢✓●]\s|^\d+\.|^[A-Z][A-Za-z ]{0,40}:$',l) and not (is_upper_line(l) and not is_upper_line(out[-1])):
            out[-1]+=' '+l
        else: out.append(l)
    return '\n'.join(out)
def build(name):
    terms=parse(name); res={'topics':[],'formal':[]}
    for term,cells in sorted(terms.items()):
        tc=[c for c in cells if c['kind']=='topic']
        conc=[c for c in cells if c['kind']=='concepts']
        short=tc and sum(len(c['text']) for c in tc)/len(tc)<120 and conc
        # merge identical adjacent topic cells
        tc.sort(key=lambda c:(c['w0'],c['w1']))
        merged=[]
        for c in tc:
            h=flat(c['text']).upper()
            if merged and flat(merged[-1]['text']).upper()==h and c['w0']<=merged[-1]['w1']+1:
                merged[-1]['w1']=max(merged[-1]['w1'],c['w1']); continue
            if merged and c['page']==merged[-1]['page'] and (c['w0'],c['w1'])==(merged[-1]['w0'],merged[-1]['w1']) and c.get('label')!=merged[-1].get('label') and h not in flat(merged[-1]['text']).upper():
                merged[-1]['text']+='\n'+c['text']; continue
            if merged and c['w0']==merged[-1]['w0'] and c['w1']==merged[-1]['w1'] and h in flat(merged[-1]['text']).upper(): continue
            merged.append(dict(c))
        tpages=sorted({c['page'] for c in merged})
        grp=lambda p:max([q for q in tpages if q<=p] or [tpages[0] if tpages else p])
        for c in merged:
            text=c['text']
            if FORMAL.match(flat(text)) or re.match(r'^\s*REVISION\b',flat(text),re.I) and len(flat(text))<140:
                res['formal'].append(dict(term=term,w0=c['w0'],w1=c['w1'],text=para(text),page=c['page'],from_topic=True)); 
                if not re.search(r'REVISION',text,re.I): continue
                title='Revision'; body=''
            elif short:
                title=flat(text); body=''
            else:
                title=heading(text) or flat(text)[:80]; body=text
            span=lambda k:[x for x in cells if x['kind']==k and x['w0']<=c['w1'] and x['w1']>=c['w0'] and grp(x['page'])==grp(c['page'])]
            t=dict(term=term,w0=c['w0'],w1=c['w1'],title=title,page=c['page'])
            if short:
                t['concepts']='\n'.join((f"Week {x['w0']}" + (f"–{x['w1']}" if x['w1']!=x['w0'] else '')+': ' if len(span('concepts'))>1 else '')+para(x['text']) for x in sorted(span('concepts'),key=lambda x:(x['w0'],x['page'])))
            else: t['concepts']=para(body)
            for k in ('prereq','resources','informal','skills','hours'):
                v=[para(x['text']) for x in span(k)]
                v=list(dict.fromkeys(v))
                if v: t[k]='\n'.join(v)
            res['topics'].append(t)
        for x in cells:
            if x['kind']=='formal':
                res['formal'].append(dict(term=term,w0=x['w0'],w1=x['w1'],text=para(x['text']),page=x['page']))
    return res
if __name__=='__main__':
    r=build(sys.argv[1])
    for t in r['topics']: print(t['term'],f"w{t['w0']}-{t['w1']}",t['title'][:70],'|',t.get('hours','').replace('\n',' ')[:20],'| c',len(t.get('concepts','')))
    print('FORMAL')
    for f in r['formal']: print(f['term'],f"w{f['w0']}-{f['w1']}",flat(f['text'])[:110])
