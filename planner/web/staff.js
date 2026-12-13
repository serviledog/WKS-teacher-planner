// First-run setup and workspace tools for the local staff edition.
function grades(){return options([['','Choose grade'],'R',...Array.from({length:12},(_,i)=>String(i+1))],'')}
function restoreTools(){
return '<section class="panel welcome-card"><p class="eyebrow">Workspace backup</p><h2>Restore a planner</h2><p>Select a WKS backup from this computer. You can review the years and record counts before restoring.</p><label class="field">Backup file<input class="input" type="file" id="staff-backup" accept=".json"></label><div id="restore-review" aria-live="polite"></div></section>'}
const setupSteps=['About you','Your first class','Look','Colours','Ready'];
function setupStepper(n){return '<ol class="setup-steps" aria-label="Setup steps">'+setupSteps.map((x,i)=>'<li'+(i===n?' aria-current="step"':i<n?' class="done"':'')+'><span>'+(i+1)+'</span>'+x+'</li>').join('')+'</ol>'}
function welcome(){
 document.body.classList.add('welcome-mode');app.removeAttribute('aria-busy');
 const sw=['#1d2b5c','#2e7d32','#ad1457','#1f5fa8','#2e7d32','#6a3d9a','#00838f','#ad1457'];
 const look=[['school','School timetable','Soft subject colours with a coloured edge and navy headings, like the printed school timetable.'],['flat','Flat','Solid subject colours.']].map(([k,n,note])=>'<button type="button" class="look-card" data-setup-look="'+k+'" aria-pressed="'+(lookName()===k)+'"><span class="look-preview is-'+k+'">'+sw.map(c=>'<i data-colour="'+c+'"></i>').join('')+'</span><strong>'+n+'</strong><small>'+note+'</small></button>').join('');
 const presets=Object.entries(themePresets).slice(0,8).map(([name,p])=>{const c=p.light;return '<button type="button" class="theme-card" data-setup-palette="'+safe(name)+'" aria-pressed="'+(currentPreset()===name)+'"><span class="theme-preview" data-bg="'+c.canvas+'"><i data-bg="'+c.sidebar+'"></i><em data-bg="'+c.paper+'" data-fg="'+c.ink+'"><b data-bg="'+c.accent+'"></b>Aa</em></span><strong>'+safe(name)+'</strong><small>'+safe(themeNotes[name])+'</small></button>'}).join('');
 const modes=[['system','Follow this computer'],['light','Light'],['dark','Dark']].map(([k,n])=>'<label class="setup-radio"><input type="radio" name="mode" value="'+k+'"'+((theme.mode||'system')===k?' checked':'')+'> '+n+'</label>').join('');
 const step=(n,body,last)=>'<fieldset class="setup-page" data-setup-step="'+n+'"'+(n?' hidden':'')+'><legend>'+setupSteps[n]+'</legend>'+body+'<div class="actions setup-nav">'+(n?'<button type="button" class="button" data-setup-go="'+(n-1)+'">Back</button>':'')+(last?'<button class="button primary">Create workspace</button>':'<button type="button" class="button primary" data-setup-go="'+(n+1)+'">Next</button>')+'</div></fieldset>';
 app.innerHTML='<div class="welcome-wrap"><header class="welcome-brand"><img src="'+(schoolInfo?.badge?'/school-badge?v='+encodeURIComponent(schoolInfo.badge):'/app-icon.svg')+'" alt=""><div>'+safe(schoolInfo?.school||'Staff Planner')+'<small>Staff planning</small></div></header><div class="welcome-lead"><p class="eyebrow">Staff workspace</p><h1>Welcome to your planner</h1><p>Set up your teaching week or bring your existing plans with you. Your workspace stays on this computer.</p></div><div class="welcome-grid"><form id="first-run" class="panel welcome-card" novalidate><p class="eyebrow">New workspace</p><h2>Set up your planner</h2><div id="setup-stepper">'+setupStepper(0)+'</div>'+
  step(0,'<div class="setup-school-file"><label>School pack or school timetable file (optional)<input class="input" type="file" id="setup-school-file" accept=".zip,.json,application/zip,application/json"></label><p class="hint">If your school gave you a school pack (a .zip file) or the school timetable file, choose it here. You then pick your name, and your classes, subjects and timetables are filled in for you. With a school pack you choose which of its files to add after setup.</p><div id="setup-educator"></div></div><label>Your name<input name="teacher" class="input" required maxlength="100" placeholder="Name to show on printed plans"></label><label>School name<input name="school" class="input" required maxlength="100" value="'+safe(schoolInfo?.school||'Wartburg Kirchdorf School')+'"></label><p class="hint">You can add the school badge later in Settings → School name and badge.</p><label>School year<select name="year" class="input">'+options(['2026','2027'],activeYear)+'</select></label>')+
  step(1,'<div id="setup-from-school" hidden></div><p class="hint setup-own-class">Add the first class you teach now, or skip this and add classes later.</p><div class="field-pair setup-own-class"><label>Grade<select class="input" name="grade">'+grades()+'</select></label><label>Class letter<input name="letter" class="input" maxlength="3" placeholder="A"></label></div>')+
  step(2,'<p class="hint">How lessons appear in My Week, the Daily Planner and the Timetable. You can change this later in Settings → Theme, and print in either design.</p><div class="look-cards">'+look+'</div>')+
  step(3,'<fieldset class="choice-list"><legend>Appearance</legend>'+modes+'</fieldset><p class="hint">Choose a colour scheme for the planner. Subject colours are chosen separately.</p><div class="theme-cards setup-palettes">'+presets+'</div>')+
  step(4,'<div id="setup-summary"></div><p class="hint">Next, the Quick start page shows you what to set up first.</p><p id="setup-error" role="alert"></p>',true)+
  '</form>'+restoreTools()+'</div><a href="/User-guide.pdf" target="_blank" rel="noopener">Read the user guide</a></div>'}
function setupShow(n){const f=document.querySelector('#first-run');if(!f)return;
 if(n>0&&!f.elements.teacher.value.trim()){setupShow(0);f.elements.teacher.focus();notify('Enter your name first.');return}
 for(const page of f.querySelectorAll('[data-setup-step]'))page.hidden=Number(page.dataset.setupStep)!==n;
 f.querySelector('#setup-stepper').innerHTML=setupStepper(n);
 const me=setupEducator();
 const fromSchool=f.querySelector('#setup-from-school');fromSchool.hidden=!me;for(const el of f.querySelectorAll('.setup-own-class'))el.hidden=!!me;
 if(me)fromSchool.innerHTML='<p>From the school timetable ('+safe(setupSchool.title||'')+'):</p><ul class="setup-review"><li><strong>Classes:</strong> '+safe(me.classes.join(', ')||'none in Grades 1 to 9')+'</li>'+(me.register_class?'<li><strong>Register class:</strong> '+safe(me.register_class)+'</li>':'')+'</ul><p class="hint">Your subjects are ticked, each subject\'s educator is named, and the class timetables and your own timetable are filled in. You can change any of it afterwards. Grades 10 to 12 are not included.</p>';
 if(n===4){const group=me?'':f.elements.grade.value?f.elements.grade.value+(f.elements.letter.value||'').trim().toUpperCase():'';
  f.querySelector('#setup-summary').innerHTML='<ul class="setup-review"><li><strong>Name:</strong> '+safe(f.elements.teacher.value.trim())+'</li><li><strong>School:</strong> '+safe(f.elements.school.value.trim())+'</li><li><strong>School year:</strong> '+safe(f.elements.year.value)+'</li><li><strong>'+(me?'Classes':'First class')+':</strong> '+(me?safe(me.classes.join(', ')||'None')+' (from the school timetable)':group?safe('Grade '+group):'Add later')+'</li><li><strong>Look:</strong> '+(lookName()==='school'?'School timetable':'Flat')+'</li><li><strong>Colours:</strong> '+safe(currentPreset()||'Your own')+', '+({system:'following this computer',light:'light',dark:'dark'}[theme.mode||'system'])+'</li></ul>'}
 f.querySelector('[data-setup-step="'+n+'"] input, [data-setup-step="'+n+'"] select, [data-setup-step="'+n+'"] button')?.focus()}
app.addEventListener('click',e=>{const go=e.target.closest('[data-setup-go]');if(go){setupShow(Number(go.dataset.setupGo));return}
 const lookCard=e.target.closest('[data-setup-look]');if(lookCard){theme={...theme,look:lookCard.dataset.setupLook};storeTheme();for(const c of document.querySelectorAll('[data-setup-look]'))c.setAttribute('aria-pressed',String(c===lookCard));return}
 const pal=e.target.closest('[data-setup-palette]');if(pal){theme={...theme,...completePalette(themePresets[pal.dataset.setupPalette])};storeTheme();for(const c of document.querySelectorAll('[data-setup-palette]'))c.setAttribute('aria-pressed',String(c===pal))}});
app.addEventListener('change',e=>{if(e.target.name==='mode'&&e.target.closest('#first-run')){theme={...theme,mode:e.target.value};storeTheme()}});
app.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.closest('#first-run')&&e.target.matches('input')){const page=e.target.closest('[data-setup-step]');if(page&&page.dataset.setupStep!=='4'){e.preventDefault();setupShow(Number(page.dataset.setupStep)+1)}}});
/* The school timetable file chosen at setup, and the educator picked from it. */
let setupSchool=null,setupPack=null;
function setupEducator(){const f=document.querySelector('#first-run');const code=f?.elements.educator?.value;return code&&setupSchool?setupSchool.summary.find(e=>e.code===code):null}
function schoolSummary(doc){const supported=n=>/^[1-9][A-Z]*$/.test(n);
 return doc.educators.filter(e=>typeof e?.code==='string'&&typeof e?.name==='string').map(e=>{const classes=new Set();
  for(const week of ['A','B'])for(const day of e[week]||[])for(const cell of day||[])for(const item of cell||[])for(const c of item?.classes||[])if(supported(c)&&doc.classes?.[c]&&schoolSubjects.has(item.subject))classes.add(c);
  if(supported(e.register_class||''))classes.add(e.register_class);
  return {code:e.code,name:e.name,register_class:supported(e.register_class||'')?e.register_class:'',classes:[...classes].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}))}}).sort((a,b)=>a.name.split(' ').at(-1).localeCompare(b.name.split(' ').at(-1)))}
const schoolSubjects=new Set(['Eng','Afr','Zul','Mat','NST','NS','SS','TEC','EMS','LO','CART','PSW','BK','PE','C&R']);
app.addEventListener('change',async e=>{if(e.target.id==='setup-school-file'){const box=document.querySelector('#setup-educator');setupSchool=null;box.innerHTML='';
 setupPack=null;
 try{const file=e.target.files[0];let doc;
  if(/\.zip$/i.test(file?.name||'')){const opened=await readPackFile(file);setupPack=opened.id;if(opened.school)e.target.form.elements.school.value=opened.school;
   if(!opened.timetable){box.innerHTML='<p class="hint">The school pack has no school timetable file. Set up your name and class here; you choose the pack’s files after setup.</p>';return}doc=opened.timetable}
  else doc=await readSchoolFile(file);
  setupSchool={...doc,summary:schoolSummary(doc)};
  box.innerHTML='<label>Choose your name<select name="educator" class="input"><option value="">I am not on this list</option>'+setupSchool.summary.map(x=>'<option value="'+safe(x.code)+'">'+safe(x.name)+'</option>').join('')+'</select></label>'}
 catch(err){box.innerHTML='<p class="form-error" role="alert">'+safe(err.message)+'</p>'}return}
 if(e.target.name==='educator'&&e.target.closest('#first-run')){const me=setupEducator();if(me)e.target.form.elements.teacher.value=me.name}});
let restoreDoc;
app.addEventListener('change',async e=>{if(e.target.id!=='staff-backup')return;const area=document.querySelector('#restore-review');restoreDoc=null;
try{const f=e.target.files[0];if(!f)return;if(f.size>45e6)throw Error('The backup exceeds 45 MB.');const doc=JSON.parse(await f.text());const res=await api('/api/change/check-workspace',{backup:doc});restoreDoc=doc;
area.innerHTML='<h3>Review backup</h3><ul>'+res.summary.map(x=>'<li>'+safe(x)+'</li>').join('')+'</ul><form id="restore-staff"><label>Your name<input name="teacher" class="input" required maxlength="100" value="'+safe(doc.teacher||'')+'"></label><p>Restore both school years. If you already have a workspace, a recovery copy will be kept in its local data folder.</p><button class="button primary">Restore both years</button></form>'
}catch(err){area.textContent=err.message}});
app.addEventListener('submit',async e=>{const f=e.target;if(!['first-run','restore-staff'].includes(f.id))return;e.preventDefault();const form=Object.fromEntries(new FormData(f));const submit=f.querySelector('button');submit.disabled=true;
try{if(f.id==='first-run'){if(!form.teacher.trim()){setupShow(0);throw Error('Enter your name.')}const me=setupEducator();const group=me?'':form.grade+(form.letter||'').trim().toUpperCase();if((form.subject||form.code)&&!group)throw Error('Add a class for this subject, or leave the optional section empty.');await fetchResult('/api/change/onboard?year='+form.year,{...form,group});
if(me){try{const {summary,...file}=setupSchool;await fetchResult('/api/change/school-timetable?year='+form.year,{file});await fetchResult('/api/change/school-setup?year='+form.year,{educator:me.code})}catch(err){openWorkspace(form.year,setupPack?'settings/pack':'settings/educators');return}}
if(setupPack){sessionStorage.setItem('staff-pack',JSON.stringify({id:setupPack,educator:me?.code||''}));openWorkspace(form.year,'settings/pack');return}
openWorkspace(form.year,me?'timetable':'start')}
else{if(!confirm('Restore the reviewed backup for both years?'))return;await api('/api/change/restore-workspace',{backup:restoreDoc,teacher:form.teacher});openWorkspace(activeYear,'week')}}
catch(err){const box=document.querySelector('#setup-error');if(box)box.textContent=err.message;notify(err.message)}finally{submit.disabled=false}});
async function fetchResult(url,body){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const result=await r.json();if(!r.ok)throw Error(result.error);return result}
function backupPage(){return title('Backups','A backup holds both school years: classes and learners, plans, timetables and the change history.')+'<div class="welcome-grid"><section class="panel welcome-card"><p class="eyebrow">Both school years</p><h2>Save a local backup</h2><p>This file contains learner and parent details. Store it in a private folder. Browser appearance preferences are saved separately on this device.</p><a class="button primary" download href="/exports/workspace">Download backup</a></section>'+restoreTools()+'</div>'}
function setupLinks(){return '<div class="setup-links no-print">'+[['start','Quick start','What to set up first, step by step'],['learners','Classes','Set up class registers'],['settings/activities','Subjects and classes','Choose phases, subjects and colours'],['timetable','Timetable','Assign recurring lessons'],['data','Excel workbooks','Bring in existing plans'],['settings/backup','Backups','Save or restore both years']].map(([url,name,info])=>'<a href="#'+url+'"><strong>'+name+'</strong><small>'+info+'</small></a>').join('')+'</div>'}
function cycleSummary(){const row=(rot,i)=>state.patterns[rot].teacher[i].filter(x=>x.kind==='lesson').map(x=>safe(displayCode(x.code))+' '+safe(x.group)).join(' · ')||'No lessons';
showEditor({heading:'Your A/B cycle',subtitle:'Week '+week.rotation+' · '+weekLabel(),collection:'',body:'<p>Your timetable alternates between Week A and Week B every Monday.'+(week.overridden?' You changed this week under Settings → School weeks.':' Change a week under Settings → School weeks.')+'</p><div class="sheet-scroll"><table><thead><tr><th>Day</th><th>Week A</th><th>Week B</th></tr></thead><tbody>'+schoolDays.map((d,i)=>'<tr><th>'+d+'</th><td>'+row('A',i)+'</td><td>'+row('B',i)+'</td></tr>').join('')+'</tbody></table></div>'})}
const shades=['#285f99','#467237','#925036','#735098','#136d69','#8c486a','#795a25'];
function subjectColour(k){const a=state.subjects.find(x=>x.code===k);return /^#[0-9a-f]{6}$/i.test(a?.colour)?a.colour:shades[[...k].reduce((n,c)=>31*n+c.charCodeAt(0)>>>0,0)%shades.length]}
function swatchPicker(current,code){
 const used={};for(const a of state.subjects)if(a.code!==code&&a.colour)(used[a.colour.toLowerCase()]??=[]).push(displayCode(a.code));
 const swatch=c=>'<button type="button" class="swatch" data-pick="'+c+'" data-colour="'+c+'" aria-pressed="'+(c.toLowerCase()===current.toLowerCase())+'" aria-label="Colour '+c+(used[c]?', used by '+safe(used[c].join(', ')):'')+'" title="'+(used[c]?'Used by '+safe(used[c].join(', ')):c)+'">'+(used[c]?'•':'')+'</button>';
 return '<fieldset class="swatch-picker"><legend>Colour</legend><input type="hidden" name="colour" value="'+safe(current)+'">'
  +'<button type="button" class="button swatch-auto" data-pick="" aria-pressed="'+!current+'">Choose automatically</button>'
  +Object.entries(state.colour_sets||{}).map(([name,list])=>'<div class="swatch-row"><span>'+name+'</span>'+list.map(swatch).join('')+'</div>').join('')
  +'<label class="swatch-custom">Fine-tune <input type="color" data-pick-custom value="'+(current||'#1f5fa8')+'"></label><p class="hint">A dot marks a colour another subject already uses.</p></fieldset>'}
function pickColour(box,colour){box.querySelector('[name=colour]').value=colour;for(const b of box.querySelectorAll('[data-pick]'))b.setAttribute('aria-pressed',String(b.dataset.pick.toLowerCase()===colour.toLowerCase()));if(colour)box.querySelector('[data-pick-custom]').value=colour}
document.addEventListener('click',e=>{const b=e.target.closest('[data-pick]');if(b)pickColour(b.closest('.swatch-picker'),b.dataset.pick)});
document.addEventListener('input',e=>{if(e.target.matches('[data-pick-custom]'))pickColour(e.target.closest('.swatch-picker'),e.target.value)});
function lessonColourSets(){if(!state?.colour_sets)return '';
 return panel('Lesson colour sets','<div class="colour-sets">'+Object.entries(state.colour_sets).map(([name,list])=>'<div class="colour-set"><strong>'+name+'</strong><span>'+list.map(c=>'<i data-bg="'+c+'"></i>').join('')+'</span><button type="button" class="button" data-colour-set="'+name+'">Use for my subjects</button></div>').join('')+'</div><p class="hint">These colour your lessons in '+state.year+'. Change any single subject afterwards under Subjects and classes.</p>','settings')}
/* The page's security policy blocks style attributes, so colours are applied after each redraw. */
new MutationObserver(()=>{for(const el of document.querySelectorAll('[data-colour],[data-bg]')){
 if(el.dataset.colour){el.style.setProperty('--swatch',el.dataset.colour);el.style.setProperty('--swatch-ink',inkFor(el.dataset.colour))}
 if(el.dataset.bg)el.style.backgroundColor=el.dataset.bg;if(el.dataset.fg)el.style.color=el.dataset.fg}}).observe(document.body,{childList:true,subtree:true});
function displayCode(k){return state.subjects.find(x=>x.code===k)?.short_code||k}
function colourToggle(key){return '<label class="colour-switch no-print"><input type="checkbox" data-subject-colours="'+key+'" '+(useColours(key)?'checked':'')+'> Subject colours</label>'}
function useColours(k){const v=localStorage.getItem('staff-colours-'+k);return v===null?k!=='class':v==='1'}
document.addEventListener('change',e=>{const k=e.target.dataset.subjectColours;if(k){localStorage.setItem('staff-colours-'+k,e.target.checked?'1':'0');draw()}});
function inkFor(hex){const rgb=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722>.18?'#101820':'#fff'}
function tint(el,code,key){if(!el||!code)return;el.classList.toggle('subject-coloured',useColours(key));let c=subjectColour(code);el.style.setProperty('--swatch',c);el.style.setProperty('--swatch-ink',inkFor(c))}
function paintSubjects(root=app){for(const el of root.querySelectorAll('[data-swatch]'))tint(el,el.dataset.swatch,el.dataset.surface||'planner');
for(const b of root.querySelectorAll('.lesson-card[data-action="lesson"],.daily-lesson [data-action="lesson"]')){const code=b.dataset.value.split(':').pop();tint(b.closest('.daily-lesson')?.querySelector('.daily-lesson-head')||b,code,'daily')}}
let schoolInfo,subjectDraft;
function visibleActivity(a){return a.selected===false?false:a.phase?state.teaching_choices.phases.includes(a.phase):!state.teaching_choices.hidden_custom?.includes(a.code)}
function myActivities(){return state.subjects.filter(visibleActivity)}
const phaseNames={FP:'Foundation',IP:'Intermediate',SP:'Senior',FET:'FET'};
function classPhase(name){const grade=String(name).match(/^(?:grade\s*)?(R|1[0-2]|[1-9])(?=\D|$)/i)?.[1];return !grade?'':grade.toUpperCase()==='R'||+grade<=3?'FP':+grade<=6?'IP':+grade<=9?'SP':'FET'}
function draftSelection(){
 if(!subjectDraft){const phases=new Set(state.teaching_choices.phases),groups={},sets=new Map();
  for(const a of state.subjects)if(a.phase){const key=a.phase+'|'+a.catalogue_group;if(!sets.has(key))sets.set(key,new Set());if(a.selected!==false)sets.get(key).add(a.template)}
  for(const p of Object.keys(phaseNames)){groups[p]=Object.keys(classes).find(n=>classPhase(n)===p)||''}
  subjectDraft={phases,groups,sets,hidden:new Set(state.teaching_choices.hidden_custom||[]),revision:state.teaching_choices.revision||0}}
 return subjectDraft}
function scopeFor(p){const d=draftSelection();return d.groups[p]||schoolInfo.phases[p].split(' ·')[0]}
const schoolLanguageLabels = new Map([
 ['ENG-HL','English HL'], ['AFR-FAL','Afrikaans FAL'], ['ZUL-FAL','isiZulu FAL']
]);
function phaseSubjectLists(subjects,phase,selected){
 const byCode=new Map(subjects.map(a=>[a.code,a]));
 const schoolLanguages=[...schoolLanguageLabels.keys()].map(code=>byCode.get(code)).filter(Boolean);
 const section=name=>subjects.filter(a=>a.section===name&&!schoolLanguageLabels.has(a.code)).sort((a,b)=>a.name.localeCompare(b.name));
 const lists=[
   ['School languages',schoolLanguages,true],
   ['Subjects',section('Subjects'),true],
   ['Other languages',section('Languages'),false],
   ['School activities and teaching periods',section('School activities and teaching periods'),false]
 ];
 return lists.filter(([,items])=>items.length).map(([heading,items,open])=>{
   const count=items.filter(a=>selected.has(a.code)).length;
   const hint=heading==='School languages'?'<p class="hint">HL means Home Language. FAL means First Additional Language. Select each language you teach.</p>':'';
   const choices=items.map(a=>{
     const label=schoolLanguageLabels.get(a.code)||a.name;
     return '<label data-search-name="'+safe([label,a.name,a.code].join(' '))+'"><input type="checkbox" data-template="'+safe(a.code)+'" data-phase="'+safe(phase)+'" '+(selected.has(a.code)?'checked':'')+'>'+safe(label)+'</label>';
   }).join('');
   return '<details'+(open?' open':'')+'><summary>'+safe(heading)+' ('+count+' selected)</summary>'+hint+'<div class="subjects-grid">'+choices+'</div></details>';
 }).join('');
}
function subjectsPanel(p){const d=draftSelection(),phaseGroup=schoolInfo.phases[p].split(' ·')[0],key=p+'|'+scopeFor(p),selected=d.sets.get(key)||new Set();d.sets.set(key,selected);
 const groups=[...new Set([...Object.keys(classes).filter(n=>!classPhase(n)||classPhase(n)===p),...state.subjects.filter(a=>a.phase===p&&a.catalogue_group!==phaseGroup).map(a=>a.catalogue_group)])].sort();
 const subjects=schoolInfo.library.filter(a=>a.phases.includes(p));
 return '<section class="panel subject-panel"><div class="panel-title"><h2>'+safe(schoolInfo.phases[p])+'</h2></div><div class="panel-body"><label>Choose subjects for <select class="input compact" data-scope="'+p+'">'+options([['','Whole phase'],...groups],d.groups[p])+'</select></label><p class="hint">Choose a class to plan its lessons separately.</p><label>Find a subject<input class="input" type="search" data-search-subjects placeholder="Search by name or code"></label>'+phaseSubjectLists(subjects,p,selected)+'</div></section>'}
function customChoices(d){const custom=state.subjects.filter(x=>!x.phase);return custom.length?'<details class="panel welcome-card"><summary>Existing and custom activities ('+custom.length+')</summary><p>Choose which of your imported subjects, clubs and duties to offer when planning.</p><div class="subjects-grid">'+custom.map(x=>'<label><input type="checkbox" data-custom-code="'+safe(x.code)+'" '+(d.hidden.has(x.code)?'':'checked')+'>'+safe(x.name+' · '+x.group)+'</label>').join('')+'</div></details>':''}
function teachingPage(){const d=draftSelection();return title('My teaching subjects','Choose the phases and subjects you teach in '+state.year+'. You can change these at any time.')+'<form id="choose-subjects">'+customChoices(d)+'<section class="panel welcome-card"><p class="eyebrow">Teaching phases</p><div class="phase-choices">'+Object.entries(schoolInfo.phases).map(([k,v])=>'<label><input type="checkbox" data-choose-phase="'+k+'" '+(d.phases.has(k)?'checked':'')+'>'+safe(v)+'</label>').join('')+'</div></section><div id="phase-subjects">'+[...d.phases].map(subjectsPanel).join('')+'</div><div class="catalogue-actions"><button class="button primary">Save teaching subjects</button><a class="button" href="#settings/activities">Cancel</a><span role="status" id="choice-status"></span></div><p class="hint">Removing a selection hides it from new activity choices. Existing lessons, assessments and timetable slots are kept.</p></form>'}
app.addEventListener('change',e=>{const el=e.target;let p;if(el.dataset.customCode){const set=draftSelection().hidden;el.checked?set.delete(el.dataset.customCode):set.add(el.dataset.customCode);return}if(p=el.dataset.choosePhase){const d=draftSelection();el.checked?d.phases.add(p):d.phases.delete(p);app.querySelector('#phase-subjects').innerHTML=[...d.phases].map(subjectsPanel).join('')}
 else if(p=el.dataset.scope){draftSelection().groups[p]=el.value;el.closest('.subject-panel').outerHTML=subjectsPanel(p)}
 else if(el.dataset.template){const d=draftSelection(),s=d.sets.get(el.dataset.phase+'|'+scopeFor(el.dataset.phase));el.checked?s.add(el.dataset.template):s.delete(el.dataset.template);
 const box=el.closest('details');box.querySelector('summary').textContent=box.querySelector('summary').textContent.replace(/\(\d+ selected\)/,'('+box.querySelectorAll('input:checked').length+' selected)')}});
app.addEventListener('submit',async e=>{if(e.target.id!=='choose-subjects')return;e.preventDefault();const d=draftSelection(),f=e.target;const assignments=[];
for(const [scope,keys] of d.sets){const i=scope.indexOf('|'),phase=scope.slice(0,i),group=scope.slice(i+1);if(d.phases.has(phase))assignments.push({phase,group,subjects:[...keys]})}
f.querySelector('button').disabled=true;try{await api('/api/change/teaching-choices',{phases:[...d.phases],hidden_custom:[...d.hidden],assignments,revision:d.revision});state=await api('/api/state');subjectDraft=null;location.hash='settings/activities';notify('Teaching subjects saved.')}catch(err){f.querySelector('#choice-status').textContent=err.message;f.querySelector('button').disabled=false}});
app.addEventListener('click',async e=>{if(e.target.id==='install-staff'){const b=e.target;b.disabled=true;try{await api('/api/change/install-launcher',{});b.textContent='Added to applications';notify('Open WKS Staff Planner from your applications menu.')}catch(err){b.disabled=false;notify(err.message)}}});
function prerequisites(){return panel('Choose your teaching subjects','<p>Choose your phases and subjects to start planning. You can also add a custom subject or school activity.</p><p><a class="button primary" href="#settings/catalogue">Choose subjects</a> <a class="button" href="#settings/activities">Manage activities</a></p>')}

function openWorkspace(year,page){history.replaceState(null,'','?year='+year+'#'+page);location.reload()}

function copyClassDialog(){const grade=group.match(/^(?:Grade\s*)?(R|\d{1,2})\s*([A-Z]{1,3})/i);const next=grade?(grade[1].toUpperCase()==='R'?'1':String(Number(grade[1])+1)):'';showEditor({heading:'Copy class to 2027',collection:'copy-class-year',body:'<p>Copy '+classes[group].length+' learner profiles from '+safe(group)+' into a new 2027 class. The 2026 register stays unchanged.</p>'+formPair(field('New grade','grade',next,{choices:['R',...Array.from({length:12},(_,i)=>String(i+1))]}),field('Class letter','letter',grade?.[2]||'',{required:true,limit:3})),submit:'Copy class'})}
async function copyClassYear(f){const name=f.elements.grade.value+f.elements.letter.value.trim().toUpperCase(),box=f.querySelector('.form-error');try{if(!/^(R|[1-9]|1[0-2])[A-Z]{1,3}$/.test(name))throw Error('Enter the new class letter.');const target=await (await fetch('/api/register?year=2027')).json();if(Object.hasOwn(target.classes,name))throw Error('This class already exists in 2027. Choose another class.');await fetchResult('/api/change/register?year=2027',{name,original:name,previous:null,rows:classes[group]});dialog.close();notify('Copied to '+name+' in 2027.')}catch(e){box.hidden=false;box.textContent=e.message}}

app.addEventListener('input',e=>{
 if(!e.target.hasAttribute('data-search-subjects'))return;
 const panel=e.target.closest('.subject-panel'),terms=e.target.value.toLocaleLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
 let total=0;
 for(const group of panel.querySelectorAll('details')){
   let count=0;
   for(const label of group.querySelectorAll('[data-search-name]')){
     const names=label.dataset.searchName.toLocaleLowerCase();
     label.hidden=!terms.every(term=>names.includes(term));
     if(!label.hidden)count++;
   }
   total+=count;
   group.hidden=!count;
   if(terms.length){
     if(!('beforeSearch' in group.dataset))group.dataset.beforeSearch=String(group.open);
     if(count)group.open=true;
   }else if('beforeSearch' in group.dataset){
     group.open=group.dataset.beforeSearch==='true';
     delete group.dataset.beforeSearch;
   }
 }
 let status=panel.querySelector('.search-status');
 if(!status){status=document.createElement('small');status.className='search-status';status.setAttribute('role','status');e.target.parentNode.after(status)}
 status.textContent=terms.length?(total?total+' matching subject'+(total===1?'':'s'):'No matching subjects. Try another name or code.'):'';
});

// Settings → Data management: backups, the information on this computer by grade and subject, and starting again.
let dataTree=null,dataChanges=null;
function dataSize(n){return n>1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB'}
function dataWhen(t){return new Date(t*1000).toLocaleString('en-ZA',{dateStyle:'medium',timeStyle:'short'})}
function treeBox(kind,attrs,label,off){return `<input type="checkbox" class="dm-${kind}" ${attrs}${off?' disabled':''} aria-label="${safe(label)}">`}
function treeNode(n){const off=!n.count&&!n.available;
 return `<div class="dm-node" data-key="${safe(n.key)}" data-count="${n.count}" data-builtin="${n.builtin?1:0}" data-start="${n.count&&!n.hidden?1:0}">`+
  (n.builtin?treeBox('tick',(n.count&&!n.hidden?'checked':''),'Show '+n.label,off):'<span class="dm-gap"></span>')+
  `<span class="dm-label">${safe(n.label)}</span><small>${n.count?n.count+' saved'+(n.hidden?' (hidden)':''):n.available?n.available+' available to add':'None'}</small>`+
  treeBox('cross','','Delete '+n.label,!n.count)+'</div>'}
function dataTreeHtml(t){
 return t.grades.map(g=>`<details class="dm-group"><summary><span class="dm-label">Grade ${safe(g.grade)}</span>${treeBox('tick','','Show all of Grade '+g.grade)}${treeBox('cross','','Delete all of Grade '+g.grade)}</summary>`+
  g.subjects.map(sub=>`<details class="dm-subject"><summary><span class="dm-label">${safe(sub.name)}</span>${treeBox('tick','','Show all of '+sub.name)}${treeBox('cross','','Delete all of '+sub.name)}</summary>${sub.nodes.map(treeNode).join('')}</details>`).join('')+'</details>').join('')+
  `<details class="dm-group"><summary><span class="dm-label">Other information</span></summary>${t.general.map(x=>`<div class="dm-node" data-key="${x.key}" data-count="${x.count}" data-builtin="0" data-permanent="${x.permanent?1:0}"><span class="dm-gap"></span><span class="dm-label">${safe(x.label)}</span><small>${x.count} saved</small>${treeBox('cross','','Delete '+x.label,!x.count)}</div>`).join('')}</details>`}
function backupRows(d){const kinds={auto:'Automatic',update:'Update',import:'Import',manual:'Manual'};
 return d.backups.map(b=>`<div class="lib-row"><div><strong>${safe(b.name)}</strong><small><span class="dm-kind dm-${b.kind}">${kinds[b.kind]}</span> ${dataWhen(b.made)} · ${dataSize(b.size)}${b.what?' · '+safe(b.what):''}</small></div><span class="actions"><button class="button" data-data="restore-backup" data-name="${safe(b.name)}">Go back to this copy</button><button class="button" data-data="delete-backup" data-name="${safe(b.name)}">Delete</button></span></div>`).join('')||'<p class="hint">None yet.</p>'}
function dataPage(d,t){
 const keep=options([[0,'Off'],...[3,5,10,20,40].map(n=>[n,'Last '+n])],String(d.auto.keep)),days=options([[0,'No time limit'],...[7,14,30,90,365].map(n=>[n,n+' days'])],String(d.auto.days));
 return title('Data management','Backups, and the information on this computer, by grade and subject.')+
 `<section class="panel panel-body data-card"><h2>Backups</h2><p>A backup holds both school years: classes and learners, plans, timetables and the change history. It contains learner and parent details, so keep it in a private folder.</p><div class="actions"><a class="button primary" download href="/exports/workspace">Save a local backup</a><button class="button" data-data="backup-now">Save a copy in the planner folder</button></div>
 <h3>Automatic backups</h3><p>The planner saves a copy in its own folder each time it closes.</p><form id="backup-settings" class="data-filters"><label>Keep<select class="input" name="keep">${keep}</select></label><label>Delete after<select class="input" name="days">${days}</select></label></form>
 <h3>Copies on this computer</h3>${backupRows(d)}<h3>Restore from a file</h3>${restoreTools()}</section>`+
 `<section class="panel panel-body data-card"><h2>Information</h2><p>Tick <span class="dm-key dm-green">✔</span> to show information, and to add it from the CAPS starter data if you have none. Untick it to hide it; it comes back when you tick it again. Mark the red <span class="dm-key dm-red">✖</span> to delete what you saved. The starter data stays available to add again, and a backup is saved before anything is deleted. A box on a grade or subject sets everything inside it.</p><div id="dm-tree">${dataTreeHtml(t)}</div><div class="actions"><button class="button primary" data-data="dm-review">Review changes</button></div><div id="dm-review" aria-live="polite"></div></section>`+
 `<section class="panel panel-body data-card"><h2>Where it is saved</h2><p><code id="data-path">${safe(d.folder)}</code></p><div class="actions"><button class="button primary" data-data="open">Open folder</button><button class="button" data-data="copy">Copy path</button></div><p class="hint">Close the planner (Close planner, at the bottom of the sidebar) before moving or deleting files in this folder.</p></section>`+
 `<section class="panel panel-body data-card"><h2>Excel copies of your planning</h2><p>The folder <strong>Planner files (Excel)</strong> holds your ATPs, Programme of Assessment, school calendar, timetable, subjects, daily notes, lesson plans (one workbook per week) and lesson libraries as Excel workbooks. They update by themselves a few seconds after each change.</p><p>To change something from Excel, copy a workbook elsewhere, edit the copy and bring it back with <a href="#data">Import/Export</a>, which shows a review first. Learner registers are not included.</p><div class="actions"><button class="button primary" data-data="open-excel">Open Excel folder</button></div><p class="hint">${d.excel?.updated?'Last updated '+dataWhen(d.excel.updated)+'.':'Being prepared…'}${d.excel?.skipped?.length?' Not updated because they are open in another program: '+safe(d.excel.skipped.join(', '))+'.':''}</p></section>`+
 `<section class="panel panel-body data-card"><h2>Start again</h2><p>Remove your profile, timetable, planning, learners and history for <strong>both years</strong>. The planner returns to the first-run screen.</p><form id="data-reset"><label class="data-check"><input type="checkbox" name="keep_backup" checked> Save a backup first</label><label class="data-check"><input type="checkbox" name="backups"> Also delete the backup files listed above</label><label class="data-check"><input type="checkbox" name="libraries"> Also remove imported lesson libraries</label><label>Type DELETE to confirm<input class="input" name="confirm" autocomplete="off"></label><button class="button">Remove everything</button></form></section>`}
async function loadDataPage(){const request=sequence,[d,t]=await Promise.all([api('/api/data'),api('/api/data-tree')]);if(request!==sequence)return;dataTree=t;showSettings('data',dataPage(d,t));dmRefresh()}
// A box on a grade or subject sets the boxes inside it; those boxes then show all, some or none of what is inside.
function dmRefresh(){
 const set=(mine,kids)=>{const on=kids.filter(x=>x.checked).length;mine.disabled=!kids.length;mine.checked=!!kids.length&&on===kids.length;mine.indeterminate=on>0&&on<kids.length};
 for(const sub of document.querySelectorAll('#dm-tree .dm-subject'))for(const k of ['dm-tick','dm-cross'])set(sub.querySelector(':scope>summary .'+k),[...sub.querySelectorAll('.dm-node .'+k+':not(:disabled)')]);
 for(const grade of document.querySelectorAll('#dm-tree .dm-group'))for(const k of ['dm-tick','dm-cross']){const mine=grade.querySelector(':scope>summary .'+k);if(mine)set(mine,[...grade.querySelectorAll('.dm-subject>summary .'+k+':not(:disabled)')])}}
function dmSync(box){const holder=box.closest('details'),kind=box.classList.contains('dm-tick')?'dm-tick':'dm-cross';
 if(box.closest('summary'))holder.querySelectorAll('.dm-node .'+kind+':not(:disabled)').forEach(x=>{x.checked=box.checked});dmRefresh()}
app.addEventListener('change',e=>{if(e.target.closest('#dm-tree')&&e.target.matches('input')){dmSync(e.target);document.querySelector('#dm-review').innerHTML=''}
 if(e.target.closest('#backup-settings'))(async()=>{try{const f=new FormData(e.target.form);await api('/api/change/backup-settings',{keep:Number(f.get('keep')),days:Number(f.get('days'))});await loadDataPage();notify('Automatic backups updated.')}catch(error){notify(error.message)}})()});
function dmChanges(){const out={add:[],show:[],hide:[],delete:[],lines:[],permanent:false};
 for(const n of document.querySelectorAll('#dm-tree .dm-node')){const key=n.dataset.key,cross=n.querySelector('.dm-cross'),tick=n.querySelector('.dm-tick'),count=Number(n.dataset.count),name=n.querySelector('.dm-label').textContent,where=(n.closest('.dm-subject')?.querySelector('summary .dm-label')?.textContent||'');
  if(cross?.checked&&!cross.disabled){out.delete.push(key);out.lines.push('Delete '+name.toLowerCase()+(where?' · '+where:'')+' ('+count+')');if(n.dataset.permanent==='1')out.permanent=true;continue}
  if(!tick||tick.disabled)continue;const start=n.dataset.start==='1';
  if(tick.checked&&!start){(count?out.show:out.add).push(key);out.lines.push((count?'Show ':'Add from CAPS data: ')+name+' · '+where)}
  if(!tick.checked&&start){out.hide.push(key);out.lines.push('Hide '+name+' · '+where)}}
 return out}
app.addEventListener('submit',async e=>{const form=e.target;if(form.id!=='data-reset')return;e.preventDefault();try{
 const f=new FormData(form);if(f.get('confirm')!=='DELETE')throw Error('Type DELETE to confirm.');
 if(!confirm('Remove all planner information for both years?'))return;
 const result=await api('/api/change/data-reset',{confirm:'DELETE',keep_backup:f.has('keep_backup'),backups:f.has('backups'),libraries:f.has('libraries')});
 try{localStorage.clear()}catch{}
 if(result.backup)alert('A backup was saved in the planner folder:\n'+result.backup);
 location.href='/';
}catch(error){notify(error.message)}});
app.addEventListener('click',async e=>{const b=e.target.closest('[data-data]');if(!b)return;const action=b.dataset.data;try{
 if(action==='open'){await api('/api/change/open-folder',{});notify('Folder opened.')}
 if(action==='open-excel'){await api('/api/change/open-folder',{excel:true});notify('Folder opened.')}
 if(action==='copy'){await navigator.clipboard.writeText(document.querySelector('#data-path').textContent);notify('Path copied.')}
 if(action==='backup-now'){const text=prompt('What is this copy for? (optional)','');if(text===null)return;await api('/api/change/backup-now',{note:text});await loadDataPage();notify('Copy saved.')}
 if(action==='restore-backup'){const check=await api('/api/change/check-workspace',{saved:b.dataset.name}),diff=await api('/api/change/backup-compare',{name:b.dataset.name});if(!confirm('Go back to '+b.dataset.name+'?\n\nThis copy holds:\n'+check.summary.join('\n')+'\n\nCompared with now:\n'+diff.lines.join('\n')+'\n\nBoth school years are replaced by this copy. A copy of your planner as it is now is saved first.'))return;b.disabled=true;await api('/api/change/restore-workspace',{saved:b.dataset.name,teacher:state.teacher});location.reload()}
 if(action==='delete-backup'){if(!confirm('Permanently delete '+b.dataset.name+'?'))return;await api('/api/change/data-delete-backup',{name:b.dataset.name});await loadDataPage();notify('Backup deleted.')}
 if(action==='dm-review'){const c=dmChanges(),box=document.querySelector('#dm-review');
  box.innerHTML=c.lines.length?`<h3>This will</h3><ul>${c.lines.map(x=>'<li>'+safe(x)+'</li>').join('')}</ul>${c.delete.length?'<p class="sp-notice">A backup is saved first, so deleted information can be brought back from Copies on this computer.'+(c.permanent?' Registers and history cannot be undone with Undo.':'')+'</p>':''}<button type="button" class="button primary" data-data="dm-apply">Apply</button>`:'<p>No changes selected.</p>';dataChanges=c}
 if(action==='dm-apply'){const c=dataChanges||dmChanges();b.disabled=true;await api('/api/change/data-manage',{add:c.add,show:c.show,hide:c.hide,delete:c.delete});state=await api('/api/state');classes=Object.assign(Object.create(null),(await api('/api/register')).classes);group='';await loadDataPage();notify('Done.')}
}catch(error){b.disabled=false;notify(error.message)}});

