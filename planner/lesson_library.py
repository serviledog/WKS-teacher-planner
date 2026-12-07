"""Source-linked lesson templates and transactional subject-planning operations."""
import json,re,hashlib
from pathlib import Path
from datetime import date,timedelta
from contextlib import closing
from planner import Planner
ROOT=Path(__file__).resolve().parent
LIBRARY=json.loads((ROOT/'lesson-library.json').read_text())
TEMPLATES={l['id']:l for l in LIBRARY['lessons']}
MODULES={m['id']:m for m in LIBRARY['modules']}

def compatible(p,code):
 a=p.subjects.get(code,{})
 return bool(a and (a.get('template')=='NST' or 'natural sciences' in a.get('name','').lower() and 'technology' in a.get('name','').lower() or code=='NST6') and re.search(r'(?:^|\b)(?:Grade\s*)?6(?:[A-Za-z]+)?(?:$|\b)',a.get('catalogue_group',a.get('group','')),re.I))
def subject_choices(p):return [dict(code=k,name=a['name'],group=a['group']) for k,a in p.subjects.items() if compatible(p,k)]
def term_slots(p,code,term):
 t=next((t for t in p.seed['terms'] if t['number']==term),None)
 if t is None:raise ValueError('Choose a term from 1 to 4.')
 draft=p.data['lesson_sequences'].get(f'{code}-T{term}',{})
 held=draft.get('held_slots')
 end=date.fromisoformat(t['end']);buffer=end-timedelta(days=end.weekday());day=date.fromisoformat(t['start']);items=[]
 while day<=end:
  key=day.isoformat()
  if not p.non_teaching(key):
   for item in p.lesson_on(key):
    if item.get('code')==code:
     minute=lambda s:int(s[:2])*60+int(s[3:])
     items.append(dict(id=item['id'],date=key,start=item['start'],end=item['end'],minutes=minute(item['end'])-minute(item['start']),plan=item.get('plan'),buffer=day>=buffer,held=(item['id'] in held if held is not None else p.year==2027 and key=='2027-01-13'),assessments=item.get('assessment_tasks',[])))
  day+=timedelta(days=1)
 return items

def state(store,code='',term=1):
 p=store.snapshot();choices=subject_choices(p)
 if code and code not in [a['code'] for a in choices]:raise ValueError('Select a Grade 6 Natural Sciences and Technology class offering.')
 code=code or (choices[0]['code'] if choices else '')
 return dict(library=LIBRARY,subjects=choices,code=code,term=term,slots=term_slots(p,code,term) if code else [],draft=p.data['lesson_sequences'].get(f'{code}-T{term}'),year=p.year)

def fields(template_ids):
 ls=[TEMPLATES[k] for k in template_ids]
 join=lambda key:'\n\n'.join(f'{l["title"]}\n{l[key]}' for l in ls)
 activities='\n\n'.join(l['title']+'\n'+'\n'.join(f'{s["minutes"]} min — {s["title"]}: {s["instructions"]}' for s in l['stages'])+'\nSafety: '+l['safety'] for l in ls)
 resources=[]
 for l in ls:
  resources.append(l['resources'])
  for ref in l['sources'][:-1]:
   src=next(s for s in LIBRARY['sources'] if s['id']==ref['document_id']);resources.append(src['title']+' · PDF pages '+', '.join(map(str,ref['pdf_pages'])))
 return dict(title=' / '.join(l['title'] for l in ls)[:140],objectives='\n\n'.join(l['title']+'\n'+'\n'.join('- '+s for s in l['content_points']) for l in ls),activities=activities,resources='\n'.join(dict.fromkeys(resources)),exercises=join('activities'),assessment=join('assessment'),differentiation='\n\n'.join(l['title']+'\nSupport: '+l['differentiation']['support']+'\nExtension: '+l['differentiation']['extension'] for l in ls),homework=join('homework'))

def topic(code,module_id):
 m=MODULES[module_id];ls=[l for l in LIBRARY['lessons'] if l['module_id']==module_id];atp=next(s for s in LIBRARY['sources'] if s['role'].startswith('active'))
 return dict(id='LIB-'+code+'-'+module_id.removeprefix('NST6-'),code=code,term=m['term'],title=m['title'][:140],pacing=(f'ATP indication {m["atp_indicative_weeks"]} weeks; ' if m['atp_indicative_weeks'] else '')+f'draft {len(ls)} × 60 min',duration=f'{len(ls)*60} minutes (teacher allocation)',concepts='\n'.join(dict.fromkeys(p for l in ls for p in l['content_points']))[:3000],skills='Use source evidence; observe, classify, model, investigate, explain and evaluate as appropriate.',prerequisites='Use the preceding section and the lesson prior-knowledge checks.',objectives='\n'.join(l['title'] for l in ls)[:3000],resources='Platinum Grade 6 NST (2013), chapter references in linked library lessons.',formal='Draft placeholders only. Confirm the school POA, scope and marks; CAPS and active ATP differ.',detail=m['allocation_note']+'\nSource basis: 2026 ATP; 2027 applicability requires confirmation.\nCAPS physical PDF pages '+str(m['caps_pdf_pages']),source_document=atp['title'],source_edition='2026',source_pages=str(m['term']),source='library-nst6',library_module=module_id,library_revision=LIBRARY['revision'])

def prepare(p,v):
 code=v.get('code');term=v.get('term')
 if not compatible(p,code) or type(term)!=int or term not in (1,2,3,4):raise ValueError('Choose a Grade 6 NST class and term.')
 mode=v.get('mode','load');changes=[];warnings=[]
 if mode=='topics':
  for m in LIBRARY['modules']:
   if m['term']!=term or m['scope']!='core':continue
   rec=topic(code,m['id']);old=p.data['topics'].get(rec['id'])
   if old!=rec:changes.append(('topics',rec['id'],old,rec))
  return changes,warnings
 ids=v.get('template_ids')
 if not isinstance(ids,list) or not 1<=len(ids)<=60 or any(not isinstance(k,str) or k not in TEMPLATES for k in ids):raise ValueError('Choose valid library lessons.')
 if any(TEMPLATES[k]['term']!=term for k in ids):raise ValueError('Choose lessons belonging to the selected term.')
 if any(TEMPLATES[k]['scope']!='core' for k in ids):
  if v.get('allow_conditional') is not True:raise ValueError('Confirm the conditional CAPS content decision before scheduling these lessons.')
  warnings.append('Conditional CAPS content outside the active ATP sequence is included. Confirm its place in your programme.')
 targets=v.get('slots')
 if not isinstance(targets,list) or not targets or len(set(targets))!=len(targets):raise ValueError('Choose distinct destination lessons.')
 combine=mode=='combine'
 if mode not in ('load','combine') or len(targets)!=(1 if combine else len(ids)):raise ValueError('Choose one period per lesson, or one period for a combined lesson.')
 actual={s['id']:s for s in term_slots(p,code,term)}
 if any(k not in actual for k in targets):raise ValueError('The destination timetable changed. Refresh the Subject Planner.')
 for target,group in zip(targets,[ids] if combine else [[i] for i in ids]):
  slot=actual[target];old=p.data['plans'].get(target)
  if slot['held']:raise ValueError('A selected period is held for no teaching. Uncheck Hold in the Subject Planner before assigning it.')
  if old and old.get('rescheduled_to'):raise ValueError('A selected period has already been deferred. Open its destination instead.')
  if slot['assessments']:raise ValueError('A selected lesson has a linked assessment. Edit the POA or choose another lesson.')
  if slot['buffer']:
   if v.get('allow_buffer') is not True:raise ValueError('The final week is reserved. Confirm use of the catch-up buffer or choose another period.')
   warnings.append('A final-week catch-up period will be used.')
  if old and v.get('allow_replace') is not True:raise ValueError('A selected period has a saved plan. Review it and explicitly allow replacement, or select empty periods.')
  mins=sum(TEMPLATES[k]['estimated_minutes'] for k in group)
  if mins>slot['minutes']:
   if v.get('allow_overrun') is not True:raise ValueError(f'The selected material needs {mins} minutes and the period has {slot["minutes"]}. Split it across periods or confirm that you will edit the timing.')
   warnings.append(f'{target}: {mins} minutes of draft material in a {slot["minutes"]}-minute period; edit before teaching.')
  module_ids={TEMPLATES[k]['module_id'] for k in group}
  suggested_topic='LIB-'+code+'-'+next(iter(module_ids)).removeprefix('NST6-') if len(module_ids)==1 else ''
  draft={'id':target,'topic':suggested_topic if suggested_topic in p.data['topics'] else '','status':'Planned','auto_weekly':'true',**fields(group)}
  # Validation checks every field limit; an overlong combination is never silently truncated.
  rec,_=p.validate_change('plans',draft)
  rec.update(library_ids=group,library_revision=LIBRARY['revision'],library_basis=LIBRARY['id'])
  if combine:rec['merged']=True
  changes.append(('plans',target,old,rec))
 return changes,list(dict.fromkeys(warnings))

def receipt(changes,v):return hashlib.sha256(json.dumps([LIBRARY['id'],LIBRARY['revision'],v,changes],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def preview(store,v):
 p=store.snapshot();changes,warnings=prepare(p,v)
 return dict(receipt=receipt(changes,v),warnings=warnings,changes=[dict(collection=c,id=k,before=b,after=a) for c,k,b,a in changes],label='Add teaching plan topics' if v.get('mode')=='topics' else 'Load lesson library')
def apply(store,body):
 v=body.get('request');token=body.get('receipt')
 if not isinstance(v,dict) or not isinstance(token,str):raise ValueError('Preview the lesson changes first.')
 with closing(store.connect()) as c,c:
  c.execute('BEGIN IMMEDIATE');p=Planner(store.seed,store.read(c));changes,warnings=prepare(p,v)
  if receipt(changes,v)!=token:raise ValueError('The timetable or saved plans changed. Preview the selection again.')
  with store.journal(c,'Add teaching plan topics' if v.get('mode')=='topics' else 'Load lesson library sequence'):
   for collection,key,before,after in changes:store.put(c,collection,after)
 return dict(applied=len(changes),warnings=warnings)
def save_sequence(store,v):
 code=v.get('code');term=v.get('term');ids=v.get('template_ids')
 with closing(store.connect()) as c,c:
  c.execute('BEGIN IMMEDIATE');p=Planner(store.seed,store.read(c))
  if not compatible(p,code) or type(term)!=int or term not in (1,2,3,4) or not isinstance(ids,list) or len(ids)>100 or any(k not in TEMPLATES or TEMPLATES[k]['term']!=term for k in ids):raise ValueError('Check the selected subject, term and lesson sequence.')
  key=f'{code}-T{term}';before=p.data['lesson_sequences'].get(key)
  if before!=v.get('expected'):raise ValueError('This sequence changed in another window. Reload before editing.')
  held=v.get('held_slots',[s['id'] for s in term_slots(p,code,term) if s['held']])
  allowed={s['id'] for s in term_slots(p,code,term)}
  if not isinstance(held,list) or len(held)>100 or any(not isinstance(k,str) or k not in allowed for k in held):raise ValueError('Choose held periods from this subject timetable.')
  record=dict(id=key,code=code,term=term,template_ids=ids,held_slots=held,library_id=LIBRARY['id'],library_revision=LIBRARY['revision'])
  with store.journal(c,'Edit subject lesson sequence'):store.put(c,'lesson_sequences',record)
 return record

def source_path(document_id):
 src=next((s for s in LIBRARY['sources'] if s['id']==document_id),None)
 if not src:raise ValueError('Unknown library source.')
 p=Path(src['original'])
 if not p.is_file():raise ValueError('This source PDF is not available on this computer. Restore its resource-library folder.')
 if hashlib.sha256(p.read_bytes()).hexdigest()!=src['sha256']:raise ValueError('The source PDF differs from the library edition. Restore the original or review a new edition.')
 return p
