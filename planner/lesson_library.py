"""Subject Planner: one class's term at a glance, held periods, and library lessons for one period."""
import json,hashlib
from datetime import date,timedelta
from contextlib import closing
from planner import Planner
import library_store as libs

def term_slots(p,code,term):
 t=next((t for t in p.seed['terms'] if t['number']==term),None)
 if t is None:raise ValueError('Choose a term from 1 to 4.')
 draft=p.data['lesson_sequences'].get(f'{code}-T{term}',{})
 held=draft.get('held_slots')
 end=date.fromisoformat(t['end']);buffer=end-timedelta(days=end.weekday());day=date.fromisoformat(t['start']);items=[]
 # On the first day of the school year, periods before the first break are for settling learners in.
 settling=p.seed['terms'][0]['start'];weekday=date.fromisoformat(settling).weekday()
 first_break=next((b['start'] for b in p.bells(weekday) if b['activity']),'00:00') if weekday<5 else '00:00'
 while day<=end:
  key=day.isoformat()
  if not p.non_teaching(key):
   for item in p.lesson_on(key):
    if item.get('code')==code:
     minute=lambda s:int(s[:2])*60+int(s[3:])
     items.append(dict(id=item['id'],date=key,start=item['start'],end=item['end'],minutes=minute(item['end'])-minute(item['start']),plan=item.get('plan'),buffer=day>=buffer,held=(item['id'] in held if held is not None else key==settling and item['start']<first_break),assessments=item.get('assessment_tasks',[])))
  day+=timedelta(days=1)
 return items

def compatible(p,code,ids=None):
 allowed={lib['id'] for lib in libs.libraries_for(p,code)}
 if ids is None:return bool(allowed)
 return all(k in libs.LESSONS and libs.LESSONS[k][0]['id'] in allowed for k in ids)

def taught_codes(p):
 """Classes and subjects the teacher teaches that are on the timetable."""
 import grids,school
 extra={c for c,*_ in (*school.OWN,*school.ADDONS)}  # homework, club time, library, music, assembly
 codes=[k for k,s in p.subjects.items() if s.get('teaches') and grids.kind(s)=='subject' and s.get('selected') is not False
        and not {k,s.get('short_code'),s.get('template')}&extra and p.on_timetable(k)]
 return sorted(codes,key=lambda k:(p.subjects[k]['group'],p.subjects[k]['name']))

def placed_in(p,code,library,term,plan,titles):
 """The library topic and sub-topic a saved plan without a library link belongs to: a library lesson of the same name,
 else the library topic that goes with the plan's ATP topic. Empty when nothing fits."""
 if not library:return '',''
 found=titles.get(' '.join(str(plan.get('title','')).casefold().split()))
 if found:return found
 topic=p.data['topics'].get(plan.get('topic',''))
 if not topic:return '',''
 modules=[m for m in library['modules'] if m['term']==term]
 for m in modules:
  if topic.get('library_module')==m['id']:return m['id'],''
 words=_words(topic.get('title'));best,score=None,0
 for m in modules:
  main=_words(m.get('title'));shared=len(words&main)
  if not shared or shared/len(main)<.5 and shared/len(words)<.5:continue
  if shared>score:best,score=m['id'],shared
 return best or '',''

def overview(store,code='',term=1):
 """One class's periods for a term: what is taught, planned, empty or held, and how the library fits."""
 import lesson_fill
 p=store.snapshot();codes=taught_codes(p)
 if code not in codes:code=codes[0] if codes else ''
 if term not in (1,2,3,4):raise ValueError('Choose a term from 1 to 4.')
 info=next(t for t in p.seed['terms'] if t['number']==term)
 result=dict(subjects=[dict(code=k,name=p.subjects[k]['name'],group=p.subjects[k]['group']) for k in codes],code=code,term=term,
             start=info['start'],end=info['end'],today=date.today().isoformat(),periods=[],library=None)
 if not code:return result
 library=lesson_fill.library_for(p,code)
 order=lesson_fill.sequence(p,code,term,library) if library else []
 number={k:n+1 for n,k in enumerate(order)}
 first=date.fromisoformat(info['start']);first-=timedelta(days=first.weekday())
 from library_browser import _empty,effective
 titles={};known={}
 if library:
  known={m['id']:{x['id'] for x in m['sections']} for m in library['modules'] if m['term']==term}
  inside={m['id'] for m in library['modules'] if m['term']==term}
  titles={' '.join(effective(p,l['id'])['title'].casefold().split()):(l['module_id'],l['section_id']) for l in library['lessons'] if l['module_id'] in inside}
 for s in term_slots(p,code,term):
  plan=s['plan'] or None;day=date.fromisoformat(s['date'])
  ids=[k for k in (plan or {}).get('library_ids',[]) if k in libs.LESSONS]
  linked=[dict(number=number.get(k),title=libs.LESSONS[k][1]['title']) for k in ids]
  module=(plan or {}).get('library_module') or (libs.LESSONS[ids[0]][1]['module_id'] if ids else '')
  section=(plan or {}).get('library_section') or (libs.LESSONS[ids[0]][1]['section_id'] if ids else '')
  if plan and not _empty(plan) and (module not in known or section and section not in known.get(module,set())):
   module,section=placed_in(p,code,library,term,plan,titles)
  result['periods'].append(dict(id=s['id'],date=s['date'],start=s['start'],end=s['end'],week=(day-first).days//7+1,rotation=p.rotation_for(day),
   held=s['held'],buffer=s['buffer'],assessments=[a['title'] for a in s['assessments']],
   plan=dict(title=plan.get('title',''),status=plan.get('status','Planned'),moved_to=(plan.get('rescheduled_to') or '')[:10],library=linked,
             module=module,section=section,topic=plan.get('topic',''),incomplete=_empty(plan)) if plan else None))
 result['topics']=[dict(id=k,title=t['title']) for k,t in sorted(p.data['topics'].items(),key=lambda x:(str(x[1].get('order',x[1].get('start',''))),x[1]['title'])) if t['code']==code and str(t.get('term'))==str(term)]
 result['modules']=[]
 if library:
  edits=p.data['library_edits']
  result['modules']=[dict(id=m['id'],title=m['title'],sections=[dict(id=x['id'],title=x['title'],lessons=[dict(id=l['id'],number=number.get(l['id']),title=effective(p,l['id'])['title'],edited=l['id'] in edits)
     for l in library['lessons'] if l['section_id']==x['id']]) for x in m['sections']]) for m in library['modules'] if m['term']==term]
  used={k for key,plan in p.data['plans'].items() if key.endswith(':'+code) for k in plan.get('library_ids',[])}
  remaining=[k for k in order if k not in used]
  today=result['today']
  free=sum(1 for x in result['periods'] if x['date']>=today and not x['plan'] and not x['held'] and not x['assessments'] and not x['buffer'])
  result['library']=dict(id=library['id'],title=library['title'],lessons=len(order),remaining=len(remaining),free=free,
                         next=libs.LESSONS[remaining[0]][1]['title'] if remaining else '')
 return result

def library_lessons(store,code,term,library=''):
 """The libraries for a class, for choosing one lesson in the lesson editor."""
 p=store.snapshot();available=libs.libraries_for(p,code)
 chosen=next((l for l in available if l['id']==library),available[0] if available else None)
 return dict(code=code,term=term,library=chosen,libraries=[dict(id=l['id'],title=l['title']) for l in available])

def set_held(store,v):
 code,term,key,held=v.get('code'),v.get('term'),v.get('id'),v.get('held')
 if type(term)!=int or term not in (1,2,3,4) or not isinstance(held,bool):raise ValueError('Choose a period to hold or release.')
 with closing(store.connect()) as c,c:
  c.execute('BEGIN IMMEDIATE');p=Planner(store.seed,store.read(c))
  slots=term_slots(p,code,term)
  if key not in {s['id'] for s in slots}:raise ValueError('This period is no longer on your timetable. Reload the page.')
  name=f'{code}-T{term}';before=p.data['lesson_sequences'].get(name) or dict(id=name,code=code,term=term)
  current=[s['id'] for s in slots if s['held']]
  ids=[k for k in current if k!=key]+([key] if held else [])
  with store.journal(c,'Hold a period' if held else 'Release a held period'):store.put(c,'lesson_sequences',{**before,'held_slots':ids})
 return dict(id=key,held=held)

def fields(template_ids,p=None):
 from library_browser import effective
 return libs.lesson_fields(lambda l:libs.LESSONS[l['id']][0],[effective(p,k) for k in template_ids])

def topic_id(code,library,module_id):
 return 'LIB-'+code+'-'+module_id.removeprefix(library['subject_template']+library['grade']+'-')

_SMALL={'and','the','for','with','from','into','its','their','our','of','in','on','to','a','an','term','topic','unit','module','grade','part'}
def _words(text):
 import re
 return {w for w in re.findall(r'[a-z0-9]+',str(text or '').lower()) if len(w)>2 and w not in _SMALL and not w.isdigit()}

def atp_topic(p,code,term,library,lesson):
 """The saved ATP topic a library lesson belongs to: the topic made from its library topic, one marked with the
 same library topic, or else the ATP topic of that term whose name shares the most words with the library
 topic's (then sub-topic's and lesson's) name. Empty when nothing fits, so the teacher chooses."""
 topics=[(k,t) for k,t in p.data['topics'].items() if t.get('code')==code and str(t.get('term'))==str(term)]
 module=next((m for m in library['modules'] if m['id']==lesson.get('module_id')),{})
 section=next((s for s in module.get('sections',[]) if s['id']==lesson.get('section_id')),{})
 linked=topic_id(code,library,module.get('id',''))
 for k,t in topics:
  if k==linked or (module and t.get('library_module')==module['id']):return k
 main=_words(module.get('title'));detail=_words(section.get('title'))|_words(lesson.get('title'))
 best,score=None,(0,0)
 for k,t in topics:
  title=_words(t.get('title'))
  if not title:continue
  shared=len(title&main)
  # Most of the library topic's name, or most of the ATP topic's name, must appear in the other.
  if not shared or shared/len(main)<.5 and shared/len(title)<.5:continue
  if (shared,len(title&detail))>score:best,score=k,(shared,len(title&detail))
 return best or ''

def prepare(p,v):
 code=v.get('code');term=v.get('term')
 if not compatible(p,code) or type(term)!=int or term not in (1,2,3,4):raise ValueError('Choose a class with a lesson library, and a term.')
 mode=v.get('mode','load');changes=[];warnings=[]
 if mode!='load':raise ValueError('Choose a library lesson for this period.')
 ids=v.get('template_ids')
 if not isinstance(ids,list) or not 1<=len(ids)<=60 or any(not isinstance(k,str) or k not in libs.LESSONS for k in ids) or not compatible(p,code,ids):raise ValueError('Choose library lessons written for this subject and grade.')
 from library_browser import effective
 chosen={k:effective(p,k) for k in ids}
 if any(chosen[k]['term']!=term for k in ids):raise ValueError('Choose lessons belonging to the selected term.')
 if any(chosen[k]['scope']!='core' for k in ids):
  if v.get('allow_conditional') is not True:raise ValueError('Confirm the conditional CAPS content decision before scheduling these lessons.')
  warnings.append('Conditional CAPS content outside the active ATP sequence is included. Confirm its place in your programme.')
 targets=v.get('slots')
 if not isinstance(targets,list) or not targets or len(set(targets))!=len(targets):raise ValueError('Choose distinct destination lessons.')
 if len(targets)!=len(ids):raise ValueError('Choose one period per lesson.')
 actual={s['id']:s for s in term_slots(p,code,term)}
 if any(k not in actual for k in targets):raise ValueError('The destination timetable changed. Refresh the Subject Planner.')
 for target,group in zip(targets,[[i] for i in ids]):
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
  suggested_topic=atp_topic(p,code,term,used[0],chosen[group[0]]) if len(module_ids)==1 else ''
  import lesson_fill
  summary={name:lesson_fill.clip(' / '.join(lesson_fill.weekly(chosen[k])[name] for k in group),limit) for name,_,limit in lesson_fill.WEEKLY_FIELDS}
  draft={'id':target,'topic':suggested_topic if suggested_topic in p.data['topics'] else '','status':'Planned',**fields(group,p),**summary}
  # Validation checks every field limit; an overlong combination is never silently truncated.
  rec,_=p.validate_change('plans',draft)
  rec.update(library_ids=group,library_revision=used[0]['revision'],library_basis=used[0]['id'],
             library_module=chosen[group[0]]['module_id'],library_section=chosen[group[0]]['section_id'])
  changes.append(('plans',target,old,rec))
 return changes,list(dict.fromkeys(warnings))

def receipt(changes,v):return hashlib.sha256(json.dumps([sorted((l['id'],l['revision']) for l in libs.LIBRARIES.values()),v,changes],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def preview(store,v):
 p=store.snapshot();changes,warnings=prepare(p,v)
 return dict(receipt=receipt(changes,v),warnings=warnings,changes=[dict(collection=c,id=k,before=b,after=a) for c,k,b,a in changes],label='Load lesson library')
def apply(store,body):
 v=body.get('request');token=body.get('receipt')
 if not isinstance(v,dict) or not isinstance(token,str):raise ValueError('Preview the lesson changes first.')
 with closing(store.connect()) as c,c:
  c.execute('BEGIN IMMEDIATE');p=Planner(store.seed,store.read(c));changes,warnings=prepare(p,v)
  if receipt(changes,v)!=token:raise ValueError('The timetable or saved plans changed. Preview the selection again.')
  with store.journal(c,'Load a library lesson'):
   for collection,key,before,after in changes:store.put(c,collection,after)
 return dict(applied=len(changes),warnings=warnings)

def set_topic(store,v):
 """Choose the topic and sub-topic of one period. An empty period then keeps them as an incomplete plan."""
 code,term,key=v.get('code'),v.get('term'),v.get('id')
 module,section,topic=v.get('module',''),v.get('section',''),v.get('topic','')
 if type(term)!=int or term not in (1,2,3,4) or not all(isinstance(x,str) for x in (module,section,topic)):raise ValueError('Choose a topic for this period.')
 from library_browser import _empty
 with closing(store.connect()) as c,c:
  c.execute('BEGIN IMMEDIATE');p=Planner(store.seed,store.read(c))
  slot=next((s for s in term_slots(p,code,term) if s['id']==key),None)
  if not slot:raise ValueError('This period is no longer on your timetable. Reload the page.')
  if slot['held']:raise ValueError('This period is held for no teaching. Release it first.')
  before=p.data['plans'].get(key)
  if before and before.get('rescheduled_to'):raise ValueError('This lesson was moved. Open its new period instead.')
  if module:
   library=next((l for l in libs.libraries_for(p,code) if any(m['id']==module for m in l['modules'])),None)
   if not library:raise ValueError('Choose a topic from this class\'s lesson library.')
  if topic and (topic not in p.data['topics'] or p.data['topics'][topic]['code']!=code):raise ValueError('Choose a topic for this subject.')
  with store.journal(c,'Choose a topic for a lesson'):
   if not module and not topic and (not before or _empty(before)):
    if before:c.execute("DELETE FROM records WHERE collection='plans' AND id=?",(key,))
    return dict(id=key,removed=True)
   value={**(before or {}),'id':key,'status':(before or {}).get('status','Planned'),'title':(before or {}).get('title',''),
          'library_module':module,'library_section':section if module else '','topic':topic}
   rec,_=p.validate_change('plans',value)
   if module and not before or (before and _empty(before)):
    t=next((x['title'] for l in libs.libraries_for(p,code) for m in l['modules'] if m['id']==module for x in m['sections'] if x['id']==section),'')
    rec['weekly_topic']=(t or next((m['title'] for l in libs.libraries_for(p,code) for m in l['modules'] if m['id']==module),'') or (p.data['topics'].get(topic) or {}).get('title',''))[:50]
   store.put(c,'plans',rec)
 return dict(id=key)
