import json,re,sys
sys.path.insert(0,'/home/user/wks-teacher-planner/planner')
import school
d=json.load(open('out/frameworks_raw.json')); L={x['file']:x for x in json.load(open('atp_links.json'))}
import assemble
NAMES={'BK':'Life Skills: Beginning Knowledge','PSW':'Life Skills: Personal and Social Well-being','CA':'Life Skills: Creative Arts','PE':'Life Skills: Physical Education'}
PHASE=lambda g:'FP' if g<=3 else 'IP' if g<=6 else 'SP'
units=[]
for key,u in sorted(d.items(),key=lambda kv:(int(kv[0].split('-')[0]),['ENG','FAL','MAT','LS','NST','NS','SS','TEC','EMS','LO','CA'].index(kv[1]['key']))):
    g=int(u['grade']); codes={}
    for c in u['codes']:
        name=(NAMES.get(c) if u['key']=='LS' else None) or u['subject']
        codes[f'G{g}-{c}']=name
    sources=[]
    for f in u['docs']:
        x=L[f]; sources.append({'title':assemble.doctitle(g,u['subject'],f).replace('DBE ','')+('' if 'Term' not in x['title'] else ' ('+re.search(r'Term \d',x['title']).group()+')'),'url':x['url']})
    tasks=[]
    for t in u['tasks']:
        t=dict(t)
        if not t.get('marks'):
            odd=re.search(r'\((\d{3}) marks\)',t.get('content',''))
            t['notes']=(f'Marks to confirm: the ATP prints {odd.group(1)} marks for this task.' if odd and int(odd.group(1))>100
                        else 'Marks to confirm: the ATP gives no total for this task.')
        tasks.append(t)
    tasks.sort(key=lambda t:t['term'])
    units.append({'id':f'{g}-{u["key"]}','grade':g,'phase':PHASE(g),'key':u['key'],'subject':u['subject'],'codes':codes,'sources':sources,'topics':u['topics'],'tasks':tasks})
out={'title':'CAPS starter frameworks, Grades 1 to 9','compiled':'2026-12-09','units':units}
json.dump(out,open('/home/user/wks-teacher-planner/planner/frameworks/caps.json','w'),ensure_ascii=False,separators=(',',':'))
print(len(units), sum(len(u['topics']) for u in units))
print(units[10]['sources'])
