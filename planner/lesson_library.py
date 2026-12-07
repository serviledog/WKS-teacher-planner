"""Source-linked lesson templates and transactional subject-planning operations."""
import json,hashlib
from datetime import date,timedelta
from contextlib import closing
from planner import Planner,TOPIC_FIELDS
import library_store as libs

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

def compatible(p,code,ids=None):
 allowed={lib['id'] for lib in libs.libraries_for(p,code)}
 if ids is None:return bool(allowed)
 return all(k in libs.LESSONS and libs.LESSONS[k][0]['id'] in allowed for k in ids)

def state(store,code='',term=1,library=''):
 p=store.snapshot();codes=libs.codes_with_libraries(p)
 choices=[dict(code=k,name=p.subjects[k]['name'],group=p.subjects[k]['group']) for k in codes]
 if code not in codes:code=codes[0] if codes else ''
 available=libs.libraries_for(p,code) if code else []
 chosen=next((l for l in available if l['id']==library),available[0] if available else None)
 draft=p.data['lesson_sequences'].get(f'{code}-T{term}')
 named={k:dict(title=libs.LESSONS[k][1]['title'],estimated_minutes=libs.LESSONS[k][1]['estimated_minutes']) for k in (draft or {}).get('template_ids',[]) if k in libs.LESSONS}
 return dict(library=chosen,libraries=[dict(id=l['id'],title=l['title']) for l in available],subjects=choices,code=code,term=term,slots=term_slots(p,code,term) if code else [],draft=draft,sequence_lessons=named,year=p.year)

def fields(template_ids):
 return libs.lesson_fields(lambda l:libs.LESSONS[l['id']][0],[libs.LESSONS[k][1] for k in template_ids])

def topic_id(code,library,module_id):
 return 'LIB-'+code+'-'+module_id.removeprefix(library['subject_template']+library['grade']+'-')

def topic(code,module_id):
 library,m=libs.MODULES[module_id];ls=[l for l in library['lessons'] if l['module_id']==module_id]
 d=library.get('topic_defaults') or {}
 source=next((s for s in library['sources'] if str(s.get('role','')).startswith('active')),library['sources'][0] if library['sources'] else {})
 minutes=[l['estimated_minutes'] for l in ls];total=sum(minutes)
 size=f'{len(ls)} × {minutes[0]} min' if len(set(minutes))==1 else f'{len(ls)} lessons, {total} min'
 weeks=m.get('atp_indicative_weeks')
 note=d.get('source_note') or f'Source year: {library.get("source_year") or "not stated"}. {library.get("year_approval") or ""}'
 values=dict(title=m['title'][:140],pacing=(f'ATP indication {weeks} weeks; ' if weeks else '')+'draft '+size,
  duration=f'{total} minutes (teacher allocation)',concepts='\n'.join(dict.fromkeys(x for l in ls for x in l['content_points'])),
  skills=d.get('skills',''),prerequisites=d.get('prerequisites',''),objectives='\n'.join(l['title'] for l in ls),
  resources=d.get('resources') or '\n'.join(s['title'] for s in library['sources']),
  formal=d.get('formal','Draft placeholders only. Confirm the school POA, scope and marks.'),
  detail=str(m.get('allocation_note',''))+'\n'+note+'\nCAPS physical PDF pages '+str(m.get('caps_pdf_pages',[])),
  source_document=str(source.get('title','')),source_edition=str(d.get('source_edition') or library.get('source_year') or ''),source_pages=str(m['term']))
 limits={name:limit for name,_,limit in TOPIC_FIELDS}
 values={k:v[:limits.get(k,140)] for k,v in values.items()}
 return dict(id=topic_id(code,library,module_id),code=code,term=m['term'],source=d.get('source','library'),library_module=module_id,library_revision=library['revision'],**values)

def prepare(p,v):
 code=v.get('code');term=v.get('term')
 if not compatible(p,code) or type(term)!=int or term not in (1,2,3,4):raise ValueError('Choose a class with a lesson library, and a term.')
 mode=v.get('mode','load');changes=[];warnings=[]
 if mode=='topics':
  available=libs.libraries_for(p,code)
  library=next((l for l in available if l['id']==v.get('library')),None) if v.get('library') else available[0]
  if library is None:raise ValueError('Choose a lesson library for this class.')
  for m in library['modules']:
   if m['term']!=term or m['scope']!='core':continue
   rec=topic(code,m['id']);old=p.data['topics'].get(rec['id'])
   if old!=rec:changes.append(('topics',rec['id'],old,rec))
  return changes,warnings
 ids=v.get('template_ids')
 if not isinstance(ids,list) or not 1<=len(ids)<=60 or any(not isinstance(k,str) or k not in libs.LESSONS for k in ids) or not compatible(p,code,ids):raise ValueError('Choose library lessons written for this subject and grade.')
 chosen={k:libs.LESSONS[k][1] for k in ids}
 if any(chosen[k]['term']!=term for k in ids):raise ValueError('Choose lessons belonging to the selected term.')
 if any(chosen[k]['scope']!='core' for k in ids):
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
  mins=sum(chosen[k]['estimated_minutes'] for k in group)
  if mins>slot['minutes']:
   if v.get('allow_overrun') is not True:raise ValueError(f'The selected material needs {mins} minutes and the period has {slot["minutes"]}. Split it across periods or confirm that you will edit the timing.')
   warnings.append(f'{target}: {mins} minutes of draft material in a {slot["minutes"]}-minute period; edit before teaching.')
  module_ids={chosen[k]['module_id'] for k in group};used=[libs.LESSONS[k][0] for k in group]
  suggested_topic=topic_id(code,used[0],next(iter(module_ids))) if len(module_ids)==1 else ''
  import lesson_fill
  summary={name:lesson_fill.clip(' / '.join(lesson_fill.weekly(chosen[k])[name] for k in group),limit) for name,_,limit in lesson_fill.WEEKLY_FIELDS}
  draft={'id':target,'topic':suggested_topic if suggested_topic in p.data['topics'] else '','status':'Planned',**fields(group),**summary}
  # Validation checks every field limit; an overlong combination is never silently truncated.
  rec,_=p.validate_change('plans',draft)
  rec.update(library_ids=group,library_revision=used[0]['revision'],library_basis=used[0]['id'])
  if combine:rec['merged']=True
  changes.append(('plans',target,old,rec))
 return changes,list(dict.fromkeys(warnings))

def receipt(changes,v):return hashlib.sha256(json.dumps([sorted((l['id'],l['revision']) for l in libs.LIBRARIES.values()),v,changes],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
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
  if not compatible(p,code) or type(term)!=int or term not in (1,2,3,4) or not isinstance(ids,list) or len(ids)>100 or any(not isinstance(k,str) for k in ids):raise ValueError('Check the selected subject, term and lesson sequence.')
  key=f'{code}-T{term}';before=p.data['lesson_sequences'].get(key)
  # Entries already saved stay editable even if their library was later replaced or removed.
  new=[k for k in ids if k not in (before or {}).get('template_ids',[])]
  if not compatible(p,code,new) or any(libs.LESSONS[k][1]['term']!=term for k in new):raise ValueError('Add lessons written for this subject, grade and term.')
  if before!=v.get('expected'):raise ValueError('This sequence changed in another window. Reload before editing.')
  held=v.get('held_slots',[s['id'] for s in term_slots(p,code,term) if s['held']])
  allowed={s['id'] for s in term_slots(p,code,term)}
  if not isinstance(held,list) or len(held)>100 or any(not isinstance(k,str) or k not in allowed for k in held):raise ValueError('Choose held periods from this subject timetable.')
  record=dict(id=key,code=code,term=term,template_ids=ids,held_slots=held,libraries={libs.LESSONS[k][0]['id']:libs.LESSONS[k][0]['revision'] for k in ids if k in libs.LESSONS})
  with store.journal(c,'Edit subject lesson sequence'):store.put(c,'lesson_sequences',record)
 return record
