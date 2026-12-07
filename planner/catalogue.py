"""School staff subject templates. Only a teacher's chosen offerings become activities."""
import re
import colours
from hashlib import sha256
PHASES={'FP':'Foundation · Grades R–3','IP':'Intermediate · Grades 4–6','SP':'Senior · Grades 7–9','FET':'Further Education and Training · Grades 10–12'}
library={}
def add(code,name,phases,section='Subjects'):
    library[code]=dict(code=code,name=name,phases=phases.split(),section=section)
add('MAT','Mathematics','FP IP SP FET')
add('LSK','Life Skills','FP IP')
add('NST','Natural Sciences and Technology','IP')
add('SS','Social Sciences','IP SP')
add('CA','Creative Arts','SP');add('EMS','Economic and Management Sciences','SP')
add('NS','Natural Sciences','SP');add('TEC','Technology','SP');add('LO','Life Orientation','SP FET')
add('CR','Coding and Robotics','FP IP SP')
for line in """ACC|Accounting
AMP|Agricultural Management Practices
AGS|Agricultural Sciences
AGT|Agricultural Technology
BUS|Business Studies
CIV|Civil Technology
CAT|Computer Applications Technology
CON|Consumer Studies
DAN|Dance Studies
DES|Design
DRA|Dramatic Arts
ECO|Economics
ELT|Electrical Technology
EGD|Engineering Graphics and Design
EQU|Equine Studies
GEO|Geography
HIS|History
HOS|Hospitality Studies
IT|Information Technology
LFS|Life Sciences
MRS|Marine Sciences
MRE|Maritime Economics
ML|Mathematical Literacy
MEC|Mechanical Technology
MUS|Music
NAU|Nautical Science
PS|Physical Sciences
REL|Religion Studies
SES|Sport and Exercise Science
TM|Technical Mathematics
TS|Technical Sciences
TOU|Tourism
VA|Visual Arts""".splitlines():add(*line.split('|'),'FET')
for code,name in zip('AFR ENG NBL XHO ZUL SEP SOT TSN SSW VEN TSO'.split(),'Afrikaans English isiNdebele isiXhosa isiZulu Sepedi Sesotho Setswana siSwati Tshivenda Xitsonga'.split()):
    for level,label,phases in [('HL','Home Language','FP IP SP FET'),('FAL','First Additional Language','FP IP SP FET'),('SAL','Second Additional Language','FET')]:
        add(code+'-'+level,name+' · '+label,phases,'Languages')
add('SASL','South African Sign Language · Home Language','FP IP SP FET','Languages')
for code,name in [('FRE','French'),('MAN','Mandarin')]:add(code+'-SAL',name+' · Second Additional Language','FET','Languages')
for code,name,phases in [('PE','Physical Education','FP IP SP FET'),('LIB','Library','FP IP SP FET'),('CLUB','Club time','FP IP SP FET'),('HW','Homework','FP IP SP FET'),('SSG','Social Sciences · Geography','IP SP'),('SSH','Social Sciences · History','IP SP'),('PSW','Personal and Social Well-being','IP'),('GER','German','FP IP SP FET')]:add(code,name,phases,'School activities and teaching periods')

def apply(store,c,body):
    phases=body.get('phases'); assignments=body.get('assignments')
    if not isinstance(phases,list) or any(p not in PHASES for p in phases) or not isinstance(assignments,list):raise ValueError('Choose valid phases and subjects.')
    current=store.read(c);meta=dict(current['catalogue'].get('local',{'id':'local','phases':[]}))
    if body.get('revision',0)!=meta.get('revision',0):raise ValueError('The subject selections changed. Reload this page before saving.')
    codes=current['activities'];done=set()
    hidden=body.get('hidden_custom',meta.get('hidden_custom',[]))
    if not isinstance(hidden,list) or any(not isinstance(k,str) for k in hidden):raise ValueError('Invalid activity filter.')
    hidden=[k for k in dict.fromkeys(hidden) if k in codes and not codes[k].get('phase')]
    for spec in assignments:
        phase,group,keys=spec.get('phase'),spec.get('group'),spec.get('subjects')
        if phase not in phases or not isinstance(group,str) or len(group)>80 or not isinstance(keys,list) or any(k not in library or phase not in library[k]['phases'] for k in keys):raise ValueError('Check the subject selections.')
        if not group:group=PHASES[phase].split(' ·')[0]
        if (phase,group) in done:raise ValueError('Duplicate class selection.')
        done.add((phase,group))
        existing={a['template']:a for a in codes.values() if a.get('phase')==phase and a.get('catalogue_group')==group}
        for k in existing.keys()|set(keys):
            rec=existing.get(k)
            if rec:
                rec={**rec,'selected':k in keys}
            else:
                template=library[k];internal=(phase+'-'+k)[:12]
                if internal in codes:
                    internal='C'+sha256((phase+'|'+group+'|'+k).encode()).hexdigest()[:11].upper()
                    if internal in codes:raise ValueError('Could not assign a unique activity code.')
                rec=dict(id=internal,code=internal,short_code=k,name=template['name'],phase=phase,template=k,catalogue_group=group,group=group,selected=True,grid='Class',teaches=True,required=None,basis='',colour=colours.pick(a.get('colour') for a in codes.values()))
            codes[rec['id']]=rec;store.put(c,'activities',rec)
    store.put(c,'catalogue',dict(id='local',phases=list(dict.fromkeys(phases)),hidden_custom=hidden,revision=meta.get('revision',0)+1))
