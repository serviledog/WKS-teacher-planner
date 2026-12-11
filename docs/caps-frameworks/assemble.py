import json,re,sys,collections
sys.path.insert(0,'/tmp/work')
import build_a,build_b,build_c,build_d
from wk2 import parse
from build_a import flat, para
from textclean import degarble, wordy
import textclean
LINKS={o['file']:o['url'] for o in json.load(open('/tmp/work/atp_links.json'))}
NAMES={'ENG':'English Home Language','FAL':'English First Additional Language','MAT':'Mathematics','NST':'Natural Sciences and Technology','NS':'Natural Sciences','SS':'Social Sciences','TEC':'Technology','EMS':'Economic and Management Sciences','LO':'Life Orientation','CA':'Creative Arts','PE':'Physical Education','PSW':'Personal and Social Well-being','BK':'Beginning Knowledge'}
def edition(f): return '2026 ATP' if '2026' in f else '2023/24 ATP (retained for 2026, Circular S19 of 2025)'
def doctitle(g,subj,f,term=None):
    t=f"DBE {'2026' if '2026' in f else '2023/24'} Annual Teaching Plan: {subj}, Grade {g}"
    return t+(f", Term {term}" if term else '')
def cut(t,n):
    t=(t or '').strip()
    if len(t)<=n: return t
    return t[:n-40].rsplit(' ',1)[0]+' … (continues in the ATP)'
def pages(ps):
    ps=sorted(set(ps)); 
    return (f"p. {ps[0]}" if len(ps)==1 else f"pp. {ps[0]}–{ps[-1]}") if ps else ''
def wk(a,b): return '' if a is None else (f"Week {a}" if a==b else f"Weeks {a}–{b}")
def tidy_title(t):
    t=re.sub(r'\s+',' ',t).strip(' :;,-–')
    if re.fullmatch(r'REVISI(ON)?',t,re.I): t='Revision'
    if t.isupper() and len(t)>3: t=t.title().replace(' And ',' and ').replace(' Of ',' of ').replace(' The ',' the ').replace(' In ',' in ').replace(' To ',' to ').replace(' For ',' for ').replace('2d','2D').replace('3d','3D').replace('2-D','2D').replace('3-D','3D')
    return t[:140]
UNITS=collections.OrderedDict()   # key (grade, subject_key) -> dict
def unit(g,key,subject,codes,docs):
    u=UNITS.setdefault((g,key),dict(grade=g,key=key,subject=subject,codes=codes,docs=[],topics=[],tasks=[],notes=[]))
    for d in docs:
        if d not in u['docs']: u['docs'].append(d)
    return u
def add_topic(u,code,term,title,f,subj,**kw):
    rec=dict(code=f"G{u['grade']}-{code}",term=term,title=tidy_title(title) or 'Term content')
    for k,v in kw.items():
        if v: rec[k]=v
    rec.setdefault('source_document',doctitle(u['grade'],subj,f))
    rec.setdefault('source_edition',edition(f))
    u['topics'].append(rec)
def add_task(u,code,term,title,kind,f,subj,**kw):
    rec=dict(code=f"G{u['grade']}-{code}",term=term,title=re.sub(r'\s+',' ',title).strip()[:140],kind=kind)
    for k,v in kw.items():
        if v not in (None,''): rec[k]=v
    rec.setdefault('source',doctitle(u['grade'],subj,f)+(f", {kw['page']}" if kw.get('page') else ''))
    rec.pop('page',None)
    u['tasks'].append(rec)
MARKS=re.compile(r'(\d{1,3})\s*marks|marks\s*:?\s*(\d{1,3})',re.I)
def marks_of(t):
    m=MARKS.search(t or '')
    return (m.group(1) or m.group(2)) if m else ''
def kind_of(t):
    T=t.upper()
    for p,k in [('PAT','Practical assessment task'),('EXAMINATION|EXAM\\b','Examination'),('CONTROLLED TEST','Controlled test'),('PROJECT','Project'),('INVESTIGATION','Investigation'),('ASSIGNMENT','Assignment'),('CASE STUDY','Case study'),('DATA RESPONSE','Data response'),('PRACTICAL','Practical task'),('PERFORMANCE','Practical task'),('ORAL','Oral'),('WRITING|ESSAY','Writing task'),('RESPONSE TO','Test'),('TEST','Test'),('WRITTEN TASK','Written task')]:
        if re.search(p,T): return k
    return 'Formal assessment task'

def page_titles(f):
    d=json.load(open(f'/tmp/dl/cells/{f}.json'))
    return {p['page']:p['text'][:300].upper() for p in d}
SKIP_TITLES=re.compile(r'^(SCHOOL CLOSURE|ADMINISTRATION OF|Mathematics time allocation|Suggested group teaching|TOTAL SCORE|\d+\.|•)',re.I)
def nkey(t):
    from unicodedata import normalize
    return ' '.join(re.findall(r'[^\W_]+', normalize('NFKC', t[:140]).casefold()))
def uniq_titles(u):
    for t in u['topics']+u['tasks']:
        t['title']=re.sub(r'([A-Z])- ([A-Z])',r'\1\2',t['title'])
        t['title']=re.sub(r'\b[A-Z]{5,}\b',lambda m:m.group().capitalize(),t['title'])
        t['title']=t['title'][:1].upper()+t['title'][1:]
    for group in (u['topics'],u['tasks']):
        seen=set()
        for t in group:
            base=t['title']; n=1
            while (t['code'],t['term'],nkey(t['title'])) in seen:
                n+=1
                extra=f" ({t.get('pacing')})" if n==2 and t.get('pacing') and t.get('pacing') not in base else f" (part {n})"
                t['title']=(base[:140-len(extra)]+extra)
            seen.add((t['code'],t['term'],nkey(t['title'])))
def fam_a(g,key,subject,code,f,strand_fn=None,code_fn=None):
    u=unit(g,key,subject,[code],[f])
    r=build_a.build(f); titles=page_titles(f)
    for t in r['topics']:
        if SKIP_TITLES.match(t['title']): continue
        if len(re.findall(r'\b[A-Za-z]\b',t['title']))>=4 or any(len(w)>=10 and w.lower() not in textclean.VOCAB for w in re.findall(r'[A-Za-z]+',t['title'])): continue
        c=code_fn(titles.get(t['page'],'')) if code_fn else code
        if c not in u['codes']: u['codes'].append(c)
        hrs=(t.get('hours') or '').split('\n')[0]
        if hrs and re.fullmatch(r'[\d,.]+',hrs): hrs+=' hours'
        add_topic(u,c,t['term'],t['title'],f,subject,pacing=wk(t['w0'],t['w1']),duration=hrs[:80],
                  strand=strand_fn(titles.get(t['page'],'')) if strand_fn else '',
                  concepts=cut(degarble(t.get('concepts','')),3000),skills=cut(degarble(t.get('skills','')),3000),
                  prerequisites=cut(degarble(t.get('prereq','')),3000),resources=cut(degarble(t.get('resources','')),3000),
                  informal=cut(degarble(t.get('informal','')),3000),source_pages=pages([t['page']]))
    return u,r

def tasks_from_cells(u,code,f,subject,formal,titles=None,code_fn=None,strand_fn=None):
    seen=set()
    for x in formal:
        t=degarble(x['text']).strip()
        ft=flat(t)
        if not ft or ft in seen: continue
        if re.match(r'^(Revision|REVISION( AND CONSOLIDATION| ON TERM| OF TERM)?|Formal assessment|FORMAL)\s*$',ft,re.I): continue
        if re.match(r'^(Content covered|\*\*|Cognitive|LO|MO|HO|completed|DEPENDING ON THE CONTEXT|\(The focus|include |or small|covered in|consolidation of|design principles|Enough to serve|skills/concepts|relief elements|Equal weighting|Supporting learners|Observational|Introduce project|Time for explaining|Submission of project)',ft,re.I): continue
        if len(ft)<12 and not marks_of(ft): continue
        seen.add(ft)
        c=code_fn(titles.get(x['page'],'')) if code_fn else code
        k=kind_of(ft)
        name=re.sub(r'^(REVISION\s*)?(FORMAL\s*ASSESSM?\s*E?NT\s*TASKS?|FORMAL ASSESSMENT|ASSESSMENT TASK)\s*:?\s*','',ft,flags=re.I)
        title=name.split(' • ')[0].split(' Marks')[0].split(' marks')[0]
        title=re.sub(r'\s*\d+\s*$','',title)[:70].strip(' :') or k
        strand=strand_fn(titles.get(x['page'],'')) if strand_fn else ''
        if strand: title=f"{strand}: {title}"
        add_task(u,c,x['term'],title,k,f,subject,marks=marks_of(ft),content=cut(t,3000),
                 suggested_window=f"Term {x['term']}, {wk(x['w0'],x['w1']).lower()} of the ATP",page=pages([x['page']]))

def T(u,code,term,title,kind,f,subject,marks='',content='',window='',page=''):
    add_task(u,code,term,title,kind,f,subject,marks=str(marks) if marks else '',content=content,suggested_window=window,page=page)

def poa_ss(u,g,f):
    S='Social Sciences'
    m={4:(25,25),5:(30,30),6:(40,40),7:(50,50),8:(50,75),9:(50,75)}[g]
    sb='Source-based questions and paragraph writing'
    spec={4:[(1,'Geography','Test',sb),(1,'History','Project','Local history'),(2,'Geography','Controlled test','Places where people live and map skills'),(2,'History','Test','Local history; Learning from leaders'),(3,'Geography','Test',sb),(3,'History','Test','Transport through time'),(4,'Geography','Controlled test','Food and farming in South Africa; Water in South Africa'),(4,'History','Controlled test','Term 3: Transport through time; Term 4: Communication through time')],
          5:[(1,'Geography','Test',sb),(1,'History','Test',sb),(2,'Geography','Controlled test','Term 1 content 10 marks, Term 2 content 20 marks'),(2,'History','Controlled test','Term 1 content 10 marks, Term 2 content 20 marks'),(3,'Geography','Project','Observing and recording weather'),(3,'History','Test',sb),(4,'Geography','Controlled test','Term 3 content 10 marks, Term 4 content 20 marks'),(4,'History','Controlled test','Term 3 content 10 marks, Term 4 content 20 marks')],
          6:[(1,'Geography','Test','Map skills'),(1,'History','Test',sb),(2,'Geography','Controlled test','Term 1 content 15 marks, Term 2 content 25 marks'),(2,'History','Controlled test','Term 1 content 15 marks, Term 2 content 25 marks'),(3,'Geography','Test',sb),(3,'History','Project','Democracy and citizenship (introduce at the start of the topic)'),(4,'Geography','Controlled test','Term 3 content 15 marks, Term 4 content 25 marks'),(4,'History','Controlled test','Term 3 content 15 marks, Term 4 content 25 marks')],
          7:[(1,'Geography','Project','Local maps'),(1,'History','Test',sb),(2,'Geography','Controlled test','Term 1 content 15 marks, Term 2 content 35 marks: map skills, source-based and paragraph writing'),(2,'History','Controlled test','Term 1 content 15 marks (source-based), Term 2 content 35 marks (source-based and paragraph writing); no essay'),(3,'Geography','Test','Data handling, case study and paragraph writing'),(3,'History','Test','Source-based questions, paragraph writing and essay writing'),(4,'Geography','Examination','End-of-year examination: Term 3 content 15 marks, Term 4 content 35 marks'),(4,'History','Examination','End-of-year examination: Term 3 content 15 marks, Term 4 content 35 marks (source-based questions and essay writing)')],
          8:[(1,'Geography','Test','Map skills'),(1,'History','Test',sb),(2,'Geography','Controlled test','Term 1 content 35 marks, Term 2 content 40 marks; source-based, paragraph and essay writing'),(2,'History','Controlled test','Term 1 content 35 marks, Term 2 content 40 marks; source-based questions, paragraph and essay writing'),(3,'Geography','Project','Introduce early in the term, monitor, submit in weeks 8–11'),(3,'History','Test','Source-based questions, paragraph and essay writing'),(4,'Geography','Examination','End-of-year examination: Term 3 content 35 marks, Term 4 content 40 marks'),(4,'History','Examination','End-of-year examination: Term 3 content 35 marks, Term 4 content 40 marks')],
          9:[(1,'Geography','Test','Map skills'),(1,'History','Test','World War II: the causes and outbreak; source-based questions and paragraph writing (8 marks)'),(2,'Geography','Controlled test','Term 1 content 35 marks, Term 2 content 40 marks'),(2,'History','Controlled test','Source-based questions, paragraph writing (8 marks), essay writing (20 marks); Term 1 content 35 marks, Term 2 content 40 marks'),(3,'Geography','Test','Term 3 content'),(3,'History','Project',''),(4,'Geography','Examination','End-of-year examination: Term 3 content 35 marks, Term 4 content 40 marks'),(4,'History','Examination','End-of-year examination: Term 3 35 marks (source-based, paragraph 8, essay 20), Term 4 40 marks')]}[g]
    for term,strand,kind,content in spec:
        mk=m[0] if kind in ('Test','Project') else m[1]
        T(u,'SS',term,f'{strand}: {kind.lower() if kind!="Examination" else "end-of-year examination"}'.replace(': controlled test',': controlled test'),kind,f,S,mk,content,f'Term {term}')
def poa_lo(u,g,f):
    S='Life Orientation'
    for term,kind,title in [(1,'Written task','Written task'),(2,'Controlled test','Controlled test (Terms 1 and 2 content)'),(3,'Project','Project'),(4,'Examination','End-of-year examination (Terms 3 and 4 content)')]:
        T(u,'LO',term,title,kind,f,S,70,'',f'Term {term}')
        T(u,'LO',term,'Physical Education task (PET)','Practical task',f,S,30,'Participation and movement performance in the term\'s Physical Education activities.',f'Term {term}')
def poa_ls(u,g,f):
    S='Life Skills'
    for term,kind,title in [(1,'Written task','Written task'),(2,'Controlled test','Controlled test (Terms 1 and 2 content)'),(3,'Project','Project'),(4,'Controlled test','Controlled test (Terms 3 and 4 content)')]:
        T(u,'PSW',term,title,kind,f,S,30,'Personal and Social Well-being content of the term.',f'Term {term}')
        T(u,'PE',term,'Physical Education task','Practical task',f,S,30,'',f'Term {term}')
    for term,art in [(1,'Performing Arts'),(2,'Visual Arts'),(3,'Performing Arts'),(4,'Visual Arts')]:
        T(u,'CA',term,f'{art}: formal practical assessment','Practical task',f,S,40,'Assessed with a rubric.',f'Term {term}')
def poa_tec(u,g,f):
    S='Technology'
    pat={7:[(1,'Investigate (week 4/5) 15 marks; Design (week 7) 20 marks; Make (weeks 8/9) 35 marks'),(3,'Investigate (week 4/5) 15 marks; Design (week 6/7) 20 marks; Make (weeks 8/9) 35 marks')],
         8:[(1,'Investigate (week 4) 15 marks; Design (week 6) 25 marks; Make (week 7) 35 marks'),(3,'Investigate (week 4) 15 marks; Design (week 4/6) 25 marks; Make (week 7/8) 35 marks')],
         9:[(1,'Investigate (week 4) 15 marks; Design (week 5/6) 20 marks; Make (week 7/8) 35 marks'),(3,'Investigate (week 1) 15 marks; Design (week 3/8) 20 marks; Make (week 9) 35 marks')]}[g]
    for i,(term,c) in enumerate(pat,1):
        T(u,'TEC',term,f'PAT {i}: Practical assessment task','Practical assessment task',f,S,70,c+'. Total as given in the ATP: 70 marks.',f'Term {term}')
    ex=30 if g==7 else 40
    if g==9: T(u,'TEC',2,'Test','Test',f,S,'','Formal assessment: test (the ATP places it in week 6).','Term 2, week 6')
    T(u,'TEC',2,'Mid-year examination','Examination',f,S,ex,'',f'Term 2, end of term')
    T(u,'TEC',4,'End-of-year examination','Examination',f,S,ex,'',f'Term 4')
def poa_ems(u,g,f):
    S='Economic and Management Sciences'; cl='Cognitive levels for all tasks: lower order 30%, middle order 50%, higher order 20%.'
    spec={7:[(1,'Assignment, case study or poster','Assignment',50,'History of money; needs and wants','Week 6'),(1,'March controlled test','Controlled test',50,'Goods and services; inequality and poverty. 60 minutes.','Week 10'),(2,'Mid-year controlled test','Controlled test',100,'Term 1 work 30%, Term 2 work 70%. 90 minutes.','Week 12'),(3,'Project','Project',50,'Term 3 work: starting a business and Entrepreneur\'s Day','Weeks 9–10'),(4,'Year-end examination','Examination',100,'All work from Terms 3 and 4. 90 minutes.','Weeks 7–8')],
          8:[(1,'Data response','Data response',50,'Government; national budget. 60 minutes.','Week 7'),(1,'March controlled test','Controlled test',50,'Standard of living; accounting concepts; source documents. 60 minutes.','Week 10'),(2,'Mid-year controlled test','Controlled test',100,'Financial literacy 50%, entrepreneurship 25%, the economy 25%. 90 minutes.','Weeks 9–10'),(3,'Project or case study','Project',50,'Entrepreneurship: forms of ownership. 60 minutes.','Weeks 8–9'),(4,'Year-end controlled test (two papers)','Examination',100,'Financial literacy 50%, entrepreneurship 25%, the economy 25%.','Weeks 7–8')],
          9:[(1,'Assignment','Assignment',50,'Economic systems; circular flow. 60 minutes.','Week 3'),(1,'March controlled test','Controlled test',50,'Accounting concepts; cash journals; general ledger; trial balance. 60 minutes.','Week 11'),(2,'Mid-year controlled test (Paper 1 and Paper 2)','Controlled test',100,'Paper 1: 50 marks, Paper 2: 50 marks, 60 minutes each. Financial literacy 50%, entrepreneurship 25%, the economy 25%.','Weeks 9–10'),(3,'Individual project','Project',50,'Entrepreneurship: business plan. 60 minutes.','Weeks 6–9'),(4,'Final year-end examination','Examination',150,'Paper 1: 70 marks, Paper 2: 80 marks, 60 minutes each.','Weeks 7–8')]}[g]
    for term,title,kind,mk,content,w in spec:
        T(u,'EMS',term,title,kind,f,S,mk,(content+' '+cl).strip(),f'Term {term}, {w.lower()}' if w.lower().startswith('week') else w)

def poa_ca_sp(u,g,f,art):
    S='Creative Arts'
    rows={'Dance':[(1,'Dance: performance','Practical task','',''),(2,'Dance: performance and written assessment','Test','',''),(3,'Dance: performance (improvisation and composition)','Practical task',25,'Composition of a movement sequence based on a stimulus; assessed with a rubric.'),(4,'Dance: practical and written examination','Examination','','Individual or group performance (improvisation and composition) and a written paper.')],
          'Drama':[(1,'Drama: performance','Practical task',25,'Assessed with a rubric (weeks 9–11).'),(2,'Drama: written and practical assessment','Test','','Weeks 9–11.'),(3,'Drama: performance','Practical task',25,'Assessed with a rubric (weeks 9–11).'),(4,'Drama: written and practical examination','Examination','','')],
          'Music':[(1,'Music: '+('practical performance' if g==7 else 'listening activity'),'Practical task',25,'Assessed with a rubric.' if g==7 else ''),(2,'Music: practical performance and written test','Test',(50 if g==9 else ''),'Mid-year: practical performance (individual or group) and a written test on music literacy.'),(3,'Music: '+('practical performance' if g in (7,9) else 'listening activity'),'Practical task',(25 if g==8 else ''),''),(4,'Music: practical performance and written question paper','Examination','','End-of-year: practical performance (individual or group) and a written question paper on music literacy.')],
          'Visual Arts':[(1,'Visual Arts: 2D or 3D artwork','Practical task',25,'Assessed with a rubric. Depending on materials and space, teach and formally assess the 2D or the 3D work.'),(2,'Visual Arts: practical artwork and written test','Test',50,'Practical 2D artwork 25 marks and written test 25 marks (equal weighting between practical and theory).'),(3,'Visual Arts: 2D or 3D artwork','Practical task',25,'Assessed with a rubric.'),(4,'Visual Arts: practical artwork and theory examination','Examination','','Practical artwork 25 marks assessed with a rubric; equal weighting between practical and theory examination.')]}[art]
    for term,title,kind,mk,content in rows:
        T(u,'CA',term,title,kind,f,S,mk,content,f'Term {term}')

def poa_maths(u,g,f,r):
    S='Mathematics'
    for x in r['formal']:
        if not x.get('from_topic'): continue
        t=flat(x['text']).upper()
        t=re.sub(r'\s+',' ',re.sub(r'(?<=[A-Z])\s(?=[A-Z]{1,3}\b)','',t))
        if 'ASSIGN' in t: kind,title='Assignment','Assignment'
        elif 'EXAMINATION' in t: kind,title='Examination','End-of-year examination (Paper 1 and Paper 2)'
        elif 'INVESTIGATION' in t: kind,title='Investigation','Investigation'
        elif 'PROJECT' in t: kind,title='Project','Project'
        elif 'TEST' in t:
            kind='Test'
            title={1:'Test: Term 1 topics',2:'Test: Terms 1 and 2 topics',3:'Test: Term 3 topics',4:'End-of-year test'}[x['term']]
        else: continue
        if any(z['title']==title and z['term']==x['term'] for z in u['tasks']): continue
        T(u,'MAT',x['term'],title,kind,f,S,'',cut(degarble(x['text']),3000),f"Term {x['term']}, {wk(x['w0'],x['w1']).lower()}",pages([x['page']]))

def maths_missing_tests(u,f):
    """Add a term test the table parser missed, when the ATP's own pages for that term name one."""
    pgs=open(f'/tmp/dl/atp/{f}.txt').read().split('\f'); term=0; seen={}
    for i,pg in enumerate(pgs,1):
        m=re.search(r'\(TERM\s*([1-4])\)',pg)
        if m: term=int(m.group(1))
        if term and 'FORMAL' in pg and re.search(r'\bTEST\b',pg):
            seen.setdefault(term,i)
    other={}
    for i,pg in enumerate(pgs,1):
        m=re.search(r'\(TERM\s*([1-4])\)',pg)
        if m: term=int(m.group(1))
        L=pg.split('\n')
        for j,l in enumerate(L):
            for kind,rx in (('Investigation',r'\bINVESTIGA(?!TE)'),('Project',r'\bPROJECT\b')):
                if re.search(rx,l) and any('TASK' in x for x in L[max(0,j-6):j+1]) or (kind=='Project' and re.search(r'The project must',l)):
                    other.setdefault((term,kind),i)
    for (term,kind),p in sorted(other.items()):
        if any(t['term']==term and t['kind']==kind for t in u['tasks']): continue
        T(u,'MAT',term,kind,kind,f,'Mathematics','',f'Formal assessment task: {kind.lower()}. See the ATP for the topic it covers.',f'Term {term}',pages([p]))
    have={t['term'] for t in u['tasks'] if t['kind'] in ('Test','Examination','Controlled test')}
    for term,p in sorted(seen.items()):
        if term in have: continue
        title={1:'Test: Term 1 topics',2:'Test: Terms 1 and 2 topics',3:'Test: Term 3 topics',4:'End-of-year test'}[term]
        T(u,'MAT',term,title,'Test',f,'Mathematics','','Formal assessment task: test ('+{1:'Term 1 topics',2:'all Term 1 and 2 topics',3:'Term 3 topics',4:'Term 1–4 topics'}[term]+'), written at the end of the term after revision.',f'Term {term}, end of term',pages([p]))
    u['tasks'].sort(key=lambda t:t['term'])

def ns_tasks(u,g,code,f,subject):
    txt=open(f'/tmp/dl/atp/{f}.txt').read().split('\n')
    term=0
    for i,l in enumerate(txt):
        if l.strip().startswith('SBA (FORMAL ASSESSMENT)'):
            term+=1
            near=[x.strip() for x in txt[max(0,i-3):i+4] if x.strip().startswith('•') or 'SBA (FORMAL' in x]
            items=[re.sub(r'^•\s*','',x.replace('SBA (FORMAL ASSESSMENT)','').strip()) for x in near]
            items=[x for x in items if x]
            for it in items:
                k=kind_of(it); title=it[0].upper()+it[1:]
                if k=='Test' and term in (2,4):
                    title={2:'Mid-year controlled test' if g<=9 else 'Test',4:('End-of-year examination' if g>=7 else 'End-of-year controlled test')}[term]
                    k='Examination' if (term==4 and g>=7) else 'Controlled test'
                T(u,code,min(term,4),title,k,f,subject,'',f'The ATP lists "{it}" as formal assessment for this term.' + (' Circular S33 of 2022: Grades 4–9 write mid-year controlled tests; Grades 7–9 write full end-of-year examinations, Grades 4–6 controlled tests.' if title!=it[0].upper()+it[1:] else ''),f'Term {min(term,4)}')

def fam_lang(g,key,code,f):
    subject=NAMES[code]
    u=unit(g,key,subject,[code],[f])
    cyc,formal=build_b.build(f)
    def short(line,n=68):
        line=re.sub(r'\s+AND\b.*$','',line).strip(' :–-')
        if len(line)<=n: return line
        return line[:n].rsplit(' ',1)[0].rstrip(',;:/ ')+'…'
    for c in cyc:
        rv=degarble(c.get('reading_viewing','')); wp=degarble(c.get('writing_presenting',''))
        r1=short(rv.split('\n')[0]) if rv else ''
        w1=short(re.sub(r'^(Long/ ?short |Long |Short )?transactional texts?\s*(e\.g\.,?)?\s*','',wp.split('\n')[0],flags=re.I)) if wp else ''
        first='; '.join(x for x in (r1,w1) if x)
        title=f"Weeks {c['weeks'].replace('-','–')}: {first}"[:140]
        notes='\n'.join(degarble(n) for n in c.get('notes',[]))
        add_topic(u,code,c['term'],title,f,subject,pacing=f"Weeks {c['weeks'].replace('-','–')}",duration='Two-week cycle',
                  listening_speaking=cut(degarble(c.get('listening_speaking','')),3000),reading_viewing=cut(rv,3000),
                  writing_presenting=cut(degarble(c.get('writing_presenting','')),3000),language_structures=cut(degarble(c.get('language_structures','')),3000),
                  detail=cut(notes,3000),source_pages=pages([c['page']]))
    tasks={}
    for x in formal:
        t=degarble(x['text']); ft=flat(t)
        m=re.search(r'(?:FORMAL ASSESSMENT )?TASK\s*(\d+)',ft,re.I)
        if not m or 'CAPS:' in ft: continue
        n=int(m.group(1))
        prev=tasks.get(n)
        if prev and len(flat(prev['text']))>=len(ft) and prev['term']>=x['term']: continue
        if prev and prev['term']<x['term'] and len(flat(prev['text']))>len(ft): x=dict(x,text=prev['text']+'\n'+t)
        else: x=dict(x,text=t)
        tasks[n]=x
    import lang_poa
    for x in lang_poa.summary(f):
        m=re.search(r'TASK\s*(\d+)',x['text'],re.I); n=int(m.group(1))
        if n not in tasks and x['term']:
            tasks[n]=dict(x,w0=None,after='')
        elif n in tasks and len(flat(x['text']))>len(flat(tasks[n]['text'])) and tasks[n]['term']==x['term']:
            tasks[n]['text']=x['text']
        elif n in tasks and re.search(r'=\s*\d+\s*marks',flat(x['text']),re.I) and not re.search(r'=\s*\d+\s*marks',flat(tasks[n]['text']),re.I):
            tasks[n]['text']=x['text']+'\n'+re.sub(r'^.*\n?','',tasks[n]['text'],count=1)
    import layout_task
    for n,x in list(tasks.items()):
        lp,lt=layout_task.task_text(f,n)
        if len(flat(lt))>len(flat(x['text']))+10:
            keep=re.search(r'=\s*\d+\s*marks',flat(x['text']),re.I) and not re.search(r'=\s*\d+\s*marks',flat(lt),re.I)
            tasks[n]=dict(x,text=(x['text']+'\n'+re.sub(r'^.*\n?','',lt,count=1)) if keep else lt)
    for n,x in sorted(tasks.items()):
        ft=flat(x['text'])
        ft=re.sub(r'\(Paper \d\)\s*','',ft,flags=re.I)
        head=re.split(r'\s*(?:[•▪]|\(|Three \(|Stage \d|Task started|This task|Commence|Teachers start|Written before)',re.sub(r'^.*?TASK\s*\d+\s*[:\-–]?\s*','',ft,flags=re.I).lstrip('•▪ '))[0].strip(' :–-')
        head=head.title().replace(' To ',' to ').replace(' Of ',' of ').replace(' The ',' the ') if head.isupper() else head
        tot=re.search(r'Total\s*marks?\s*\(?(\d+)',ft,re.I)
        mk=tot.group(1) if tot else marks_of(re.sub(r'^.*?TASK\s*\d+','',ft,flags=re.I))
        if re.search(r'oral presentation',ft,re.I) and n==7: head='Oral presentation of the project'
        k=kind_of(head) if head else 'Formal assessment task'
        if k=='Formal assessment task': k=kind_of(re.sub(r'Written before.*','',ft))
        if re.search(r'END-OF-(THE-)?YEAR EXAM|PAPER [12]',head+' '+flat(x['text'])[:200],re.I) and k in ('Test','Formal assessment task','Project'): k='Examination'
        if re.search(r'CONTROLLED TEST',head,re.I): k='Controlled test'
        st=[int(a) for a in re.findall(r'Stage \d.*?\((\d+)\s*marks\)',ft,re.I)]
        if not mk:
            m3=re.search(r'\((\d{2,3})\s*marks?\)','\n'.join(x['text'].split('\n')[:3]),re.I)
            if m3: mk=m3.group(1)
        if not mk:
            m2=re.search(r'\((\d{2,3})\s*$',ft) or re.search(r'TASK\s*\d+[^()]*\((\d{2,3})',ft,re.I)
            mk=m2.group(1) if m2 else ''
        if head.startswith('Oral presentation'): k='Oral'
        if len(st)>=2 and not tot: mk=str(sum(st[:2]))
        eq=re.search(r'=\s*(\d{2,3})\s*marks',ft,re.I)
        if eq: mk=eq.group(1)
        if mk and int(mk)>100 and k=='Writing task': mk=''  # the ATP prints an impossible total (e.g. 120 for 2 short texts)
        title=f"Task {n}: {head}"[:140] if head else f"Task {n}"
        T(u,code,x['term'],title,k,f,subject,mk,cut(x['text'],3000),f"Term {x['term']}, weeks {str(x.get('after') or '').replace('-','–')}".rstrip(', weeks '),pages([x['page']]))
    return u

SKILL=re.compile(r'^(LISTENING\s*(AND|&)\s*SPEAKING|PHONICS|PHONEMIC AWARENESS|READING|SHARED READING|GROUP GUIDED READING|HANDWRITING|WRITING|CREATIVE WRITING|INDEPENDENT/?\s*PAIRED READING|PAIRED READING|LANGUAGE)',re.I)
def fam_fp_lang(g,code,files):
    subject=NAMES[code]
    u=unit(g,code,subject,[code],files)
    for f in files:
        terms=parse(f)
        for term,cells in sorted(terms.items()):
            cur=None; theme=''
            for c in cells:
                txt=degarble(c['text']).strip()
                if not txt: continue
                lab=(c.get('label') or '').lower()
                first=txt.split('\n')[0].strip()
                if 'theme' in lab: theme=flat(txt)[:140]; continue
                if c['kind']=='topic' or (SKILL.match(first) and c['w1']-c['w0']>=5):
                    m=SKILL.match(first)
                    title=(m.group(0) if m else first).strip('•▪ ').title().replace('And','and')
                    if not m:
                        lo=first.lower()
                        title='Reading' if ('predict' in lo or 'read' in lo) else 'Listening and Speaking (vocabulary and sight words)' if ('vocabulary' in lo or 'sight' in lo) else title[:80]
                    cur=dict(title=title,cells=[],res=[],inf=[],page=c['page'],pages={c['page']},detail=flat(txt)[:300] if len(flat(txt))>len(title)+3 else '')
                    u.setdefault('_fp',[]).append((term,f,cur)); continue
                if not cur: continue
                cur['pages'].add(c['page'])
                if c['kind']=='resources': cur['res'].append((c['w0'],c['w1'],para(txt)))
                elif c['kind']=='informal' or 'assessment for learning' in lab: cur['inf'].append((c['w0'],c['w1'],para(txt)))
                elif c['kind'] in ('concepts','other:') or 'core' in lab or c['kind'].startswith('other'):
                    if 'core' in lab or c['kind']=='concepts': cur['cells'].append((c['w0'],c['w1'],para(txt)))
    merged={}
    for term,f,cur in u.pop('_fp',[]):
        key=(term,cur['title'])
        m=merged.setdefault(key,dict(term=term,f=f,title=cur['title'],cells=[],res=[],inf=[],pages=set(),detail=cur['detail']))
        for k in ('cells','res','inf'): m[k]+=cur[k]
        m['pages']|=cur['pages']
    for (term,title),m in merged.items():
        if not m['cells']: continue
        fmt=lambda L:'\n'.join(dict.fromkeys(f"{wk(a,b)}: {x}" for a,b,x in sorted(L,key=lambda z:z[0])))
        w0=min(a for a,b,x in m['cells']); w1=max(b for a,b,x in m['cells'])
        add_topic(u,code,term,title,m['f'],subject,pacing=wk(w0,w1),caps=m['detail'][:240],concepts=cut(fmt(m['cells']),3000),
                  resources=cut(fmt(m['res']),3000),informal=cut(fmt(m['inf']),3000),source_pages=pages(m['pages']),
                  source_document=doctitle(g,subject,m['f'],term))
    return u

def fam_fp_maths(g,f):
    subject='Mathematics'; u=unit(g,'MAT',subject,['MAT'],[f])
    topics,formal=build_d.build(f)
    for t in topics:
        if SKIP_TITLES.match(t['title']) or re.search(r'time allocation|group teaching|^[–\-]\s',t['title'],re.I): continue
        if len(t['title'])>100: t['title']=t['title'][:100].rsplit(' ',1)[0]
        add_topic(u,'MAT',t['term'],t['title'],f,subject,pacing=wk(t.get('w0'),t.get('w1')),strand=(t.get('area') or '')[:140],
                  concepts=cut(degarble(t['concepts']),3000),resources=cut(degarble(t.get('resources','')),3000),
                  informal=cut(degarble(t.get('informal','')),3000),prerequisites=cut(degarble(t.get('prereq','')),3000),source_pages=pages([t['page']]))
    fp_tasks(u,'MAT',f,subject,formal)
    return u
def fp_tasks(u,code,f,subject,formal,term_only=None):
    by=collections.defaultdict(list)
    for x in formal:
        t=degarble(x['text']).strip()
        if not t or re.match(r'^(Formal assessment must be fair|• Teach and assess|Mathematics time)',t): continue
        by[x['term']].append((x['w0'],x['w1'],t,x['page']))
    for term,xs in sorted(by.items()):
        if term_only and term!=term_only: continue
        body='\n'.join(dict.fromkeys(f"{wk(a,b)}: {flat(t)}" for a,b,t,p in sorted(xs,key=lambda z:z[0])))
        T(u,code,term,f'Formal assessment task (FAT): Term {term}','Formal assessment task',f,subject,'',cut(body,3000)+'\nFoundation Phase: 100% school-based assessment (Circular S33 of 2022).',f'Term {term}',pages([p for *_,p in xs]))
def fam_fp_ls(g,f):
    subject='Life Skills'; u=unit(g,'LS',subject,['BK','PSW','CA','PE'],[f])
    terms=parse(f)
    for term,cells in sorted(terms.items()):
        best={}
        for c in cells:
            lab=(c.get('label') or '').upper().replace('\n',' ')
            if not lab.startswith('CAPS TOPIC') or c['w0']!=c['w1']: continue
            t=flat(degarble(c['text']))
            if not t or len(t)>60 or not re.sub(r'[^A-Za-z]','',t).isupper() or re.search(r'THEMES|COVERAGE|TERM \d',t) or not wordy(t): continue
            best.setdefault(c['w0'],[]).append((t.strip(' /'),c['page']))
        runs=[]
        for w in sorted(best):
            cnt=collections.Counter(x for x,_ in best[w])
            t=max(cnt,key=lambda x:(cnt[x],len(x)))
            longer=[x for x in cnt if x.upper().startswith(t.upper()) and len(x)>len(t)]
            if longer: t=max(longer,key=len)
            p=next(pp for x,pp in best[w] if x==t)
            if runs and runs[-1][0].rstrip('/ ').upper()==t.rstrip('/ ').upper() and runs[-1][2]==w-1: runs[-1][2]=w; runs[-1][3].add(p)
            else: runs.append([t,w,w,{p}])
        for t,a,b,ps in runs:
            add_topic(u,'BK',term,t,f,subject,pacing=wk(a,b),strand='Beginning Knowledge and Personal and Social Well-being',
                      detail='Theme from the Life Skills ATP. Beginning Knowledge and Personal and Social Well-being are taught through these themes; the weekly content, skills and resources are in the ATP.',source_pages=pages(ps))
        tp=sorted({c['page'] for c in cells})
        for code,name in [('PSW','Personal and Social Well-being'),('CA','Creative Arts'),('PE','Physical Education')]:
            add_topic(u,code,term,f'{name}: Term {term} programme',f,subject,strand=name,
                      detail=f'The {name} activities for Term {term} are set out week by week in the DBE Life Skills ATP ({pages(tp)}). '+('PSW is integrated with the Beginning Knowledge themes listed for this term.' if code=='PSW' else 'Add your own lesson activities here.'),source_pages=pages(tp))
    _,formal=build_d.build(f)
    fp_tasks(u,'BK',f,subject,formal)
    return u
def fam_ls_ip(g,f):
    subject='Life Skills'
    u,r=fam_a(g,'LS',subject,'PSW',f,code_fn=lambda t:'CA' if 'CREATIVE ARTS' in t else 'PSW',strand_fn=lambda t:'Creative Arts' if 'CREATIVE ARTS' in t else 'Personal and Social Well-being')
    for term,cells in sorted(parse(f).items()):
        pe=[c for c in cells if c['kind'].startswith('other:PHYSICAL')]
        if pe:
            add_topic(u,'PE',term,f'Physical Education: Term {term}',f,subject,strand='Physical Education',pacing=wk(min(c['w0'] for c in pe),max(c['w1'] for c in pe)),
                      concepts=cut('\n'.join(dict.fromkeys(para(degarble(c['text'])) for c in pe)),3000),source_pages=pages([c['page'] for c in pe]))
    for c in ('PE',):
        if c not in u['codes']: u['codes'].append(c)
    poa_ls(u,g,f)
    return u

GAPS=[]
def build_all():
    UNITS.clear()
    # Foundation Phase
    fp_hl={1:[f'G1_English_HL_Term_{t}_' for t in range(1,5)],2:['G2_English_HL_Term_1_','G2_English_HL_Term_2_','G2_English_HL_Term_4_'],3:[f'G3_Grade_3_English_HL_Term_{t}_Teaching_Plan' for t in range(1,5)]}
    fp_fal={1:[f'G1_English_FAL_Term_{t}_' for t in range(1,5)],2:[f'G2_English_FAL_Term_{t}_' for t in range(1,5)]}
    for g in (1,2,3):
        fam_fp_lang(g,'ENG',fp_hl[g])
        if g in fp_fal: fam_fp_lang(g,'FAL',fp_fal[g])
        fam_fp_maths(g,{1:'G1_Mathematics',2:'G2_Mathematics',3:'G3_Mathematics'}[g])
        fam_fp_ls(g,{1:'G1_Life_Skills_English_',2:'G2_Life_Skills_English_',3:'G3_Grade_3_Life_Skills_English_'}[g])
    for g in (1,2,3):
        for code in ('ENG','FAL'):
            u=UNITS.get((g,code))
            if u:
                for f in u['docs']:
                    _,formal=build_d.build(f)
                    fp_tasks(u,code,f,NAMES[code],formal,term_only=int(re.search(r'Term_(\d)',f).group(1)))
    # Intermediate and Senior Phase
    for g in range(4,10):
        fam_lang(g,'ENG','ENG',f'G{g}_English_HL'); fam_lang(g,'FAL','FAL',f'G{g}_English_FAL')
        mf={4:'G4_Mathematics_2026_',5:'G5_Mathematics_2026_',6:'G6_Mathematics',7:'G7_Mathematics',8:'G8_Mathematics_2026_',9:'G9_Mathematics_2026_'}[g]
        u,r=fam_a(g,'MAT','Mathematics','MAT',mf); poa_maths(u,g,mf,r); maths_missing_tests(u,mf)
        ssf=f'G{g}_Social_Sciences'
        u,r=fam_a(g,'SS','Social Sciences','SS',ssf,strand_fn=lambda t:'Geography' if 'GEOGRAPHY' in t else 'History' if 'HISTORY' in t else ''); poa_ss(u,g,ssf)
        if g<=6:
            nf={4:'G4_Natural_Science_and_Technology_2026_',5:'G5_Natural_Sciences_and_Technology_2026_',6:'G6_Natural_Sciences_and_Technology_2026_'}[g]
            fam_ns(g,'NST',nf); fam_ls_ip(g,f'G{g}_Life_Skills')
        else:
            fam_ns(g,'NS',f'G{g}_Natural_Science_2026_')
            u,r=fam_a(g,'TEC','Technology','TEC',f'G{g}_Technology'); poa_tec(u,g,f'G{g}_Technology')
            ef={7:'G7_Economics_Management_Science',8:'G8_Economic_Management_Science',9:'G9_Economic_Management_Science'}[g]
            u,r=fam_a(g,'EMS','Economic and Management Sciences','EMS',ef); poa_ems(u,g,ef)
            lf={7:'G7_Life_Orientation',8:'G8_Life_Orientation',9:'G9_Life_orientation'}[g]
            u,r=fam_a(g,'LO','Life Orientation','LO',lf); poa_lo(u,g,lf)
            for art,fn in [('Dance','Dance'),('Drama','Drama'),('Music','Music'),('Visual Arts','Visual_Arts')]:
                f=f'G{g}_Creative_Arts_{fn}'
                u,r=fam_a(g,'CA','Creative Arts','CA',f,strand_fn=lambda t,a=art:a)
                poa_ca_sp(u,g,f,art)
    for u in UNITS.values(): uniq_titles(u)
    return UNITS
def fam_ns(g,code,f):
    subject=NAMES[code]; u=unit(g,code,subject,[code],[f])
    for t in build_c.build(f):
        if t['title'].startswith('SBA'): continue
        add_topic(u,code,t['term'],t['title'],f,subject,duration=t.get('duration','') or '',strand=t.get('strand',''),caps=t['title'][:240],
                  concepts=cut(degarble(t.get('concepts','')),3000),resources=cut(degarble(t.get('resources','')),3000),
                  informal=cut(degarble(t.get('informal','')),3000),source_pages=pages(t['pages']))
    ns_tasks(u,g,code,f,subject)
