// First-run setup and workspace tools for the local staff edition.
function grades(){return options([['','Choose grade'],'R',...Array.from({length:12},(_,i)=>String(i+1))],'')}
function restoreTools(){
return '<section class="panel welcome-card"><p class="eyebrow">Workspace backup</p><h2>Restore a planner</h2><p>Select a WKS backup from this computer. You can review the years and record counts before restoring.</p><label class="field">Backup file<input class="input" type="file" id="staff-backup" accept=".json"></label><div id="restore-review" aria-live="polite"></div></section>'}
function welcome(){
 document.body.classList.add('welcome-mode');app.removeAttribute('aria-busy');
 app.innerHTML='<div class="welcome-wrap"><header class="welcome-brand"><img src="/crest.png" alt="School crest"><div>Wartburg Kirchdorf School<small>Staff planning</small></div></header><div class="welcome-lead"><p class="eyebrow">Staff workspace</p><h1>Welcome to your planner</h1><p>Set up your teaching week or bring your existing plans with you. Your workspace stays on this computer.</p></div><div class="welcome-grid"><form id="first-run" class="panel welcome-card"><p class="eyebrow">New workspace</p><h2>Set up your planner</h2><label>Your name<input name="teacher" class="input" required maxlength="100" placeholder="Name to show on printed plans"></label><label>School year<select name="year" class="input">'+options(['2026','2027'],activeYear)+'</select></label><details><summary>Add your first class (optional)</summary><div class="field-pair"><label>Grade<select class="input" name="grade">'+grades()+'</select></label><label>Class letter<input name="letter" class="input" maxlength="3" placeholder="A"></label></div></details><p class="hint">Next, choose the phases and subjects you teach.</p><p id="setup-error" role="alert"></p><button class="button primary">Create workspace</button></form>'+restoreTools()+'</div><a href="/User-guide.pdf" target="_blank" rel="noopener">Read the user guide</a></div>'}
let restoreDoc;
app.addEventListener('change',async e=>{if(e.target.id!=='staff-backup')return;const area=document.querySelector('#restore-review');restoreDoc=null;
try{const f=e.target.files[0];if(!f)return;if(f.size>45e6)throw Error('The backup exceeds 45 MB.');const doc=JSON.parse(await f.text());const res=await api('/api/change/check-workspace',{backup:doc});restoreDoc=doc;
area.innerHTML='<h3>Review backup</h3><ul>'+res.summary.map(x=>'<li>'+safe(x)+'</li>').join('')+'</ul><form id="restore-staff"><label>Your name<input name="teacher" class="input" required maxlength="100" value="'+safe(doc.teacher||'')+'"></label><p>Restore both school years. If you already have a workspace, a recovery copy will be kept in its local data folder.</p><button class="button primary">Restore both years</button></form>'
}catch(err){area.textContent=err.message}});
app.addEventListener('submit',async e=>{const f=e.target;if(!['first-run','restore-staff'].includes(f.id))return;e.preventDefault();const form=Object.fromEntries(new FormData(f));const submit=f.querySelector('button');submit.disabled=true;
try{if(f.id==='first-run'){const group=form.grade+(form.letter||'').trim().toUpperCase();if((form.subject||form.code)&&!group)throw Error('Add a class for this subject, or leave the optional section empty.');await fetchResult('/api/change/onboard?year='+form.year,{...form,group});openWorkspace(form.year,'settings/catalogue')}
else{if(!confirm('Restore the reviewed backup for both years?'))return;await api('/api/change/restore-workspace',{backup:restoreDoc,teacher:form.teacher});openWorkspace(activeYear,'week')}}
catch(err){const box=document.querySelector('#setup-error');if(box)box.textContent=err.message;notify(err.message)}finally{submit.disabled=false}});
async function fetchResult(url,body){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const result=await r.json();if(!r.ok)throw Error(result.error);return result}
function backupPage(){return title('Workspace backups','A complete backup includes both years, class registers, teaching plans and change history.')+'<div class="welcome-grid"><section class="panel welcome-card"><p class="eyebrow">Both school years</p><h2>Save a local backup</h2><p>This file contains learner and parent details. Store it in a private folder. Browser appearance preferences are saved separately on this device.</p><a class="button primary" download href="/exports/workspace">Download workspace backup</a></section>'+restoreTools()+'</div>'}
function setupLinks(){return '<div class="setup-links no-print">'+[['learners','Classes','Set up class registers'],['settings/activities','Subjects and activities','Choose phases, subjects and colours'],['timetable','Timetable','Assign recurring lessons'],['data','Excel workbooks','Bring in existing plans'],['settings/backup','Workspace backups','Save or restore both years']].map(([url,name,info])=>'<a href="#'+url+'"><strong>'+name+'</strong><small>'+info+'</small></a>').join('')+'</div>'}
function cycleSummary(){const row=(rot,i)=>state.patterns[rot].teacher[i].filter(x=>x.kind==='lesson').map(x=>safe(displayCode(x.code))+' '+safe(x.group)).join(' · ')||'No lessons';
showEditor({heading:'Your A/B cycle',subtitle:'Week '+week.rotation+' · '+weekLabel(),collection:'',body:'<p>Week A starts from '+dateFormat(state.settings.anchor)+'. The timetable alternates every Monday.'+(week.overridden?' This week has a school override.':'')+'</p><div class="sheet-scroll"><table><thead><tr><th>Day</th><th>Week A</th><th>Week B</th></tr></thead><tbody>'+schoolDays.map((d,i)=>'<tr><th>'+d+'</th><td>'+row('A',i)+'</td><td>'+row('B',i)+'</td></tr>').join('')+'</tbody></table></div>'})}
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
 return panel('Lesson colour sets','<div class="colour-sets">'+Object.entries(state.colour_sets).map(([name,list])=>'<div class="colour-set"><strong>'+name+'</strong><span>'+list.map(c=>'<i data-bg="'+c+'"></i>').join('')+'</span><button type="button" class="button" data-colour-set="'+name+'">Use for my subjects</button></div>').join('')+'</div><p class="hint">These colour your lessons in '+state.year+'. Change any single subject afterwards under Subjects and activities.</p>','settings')}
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
function installPanel(){if(typeof state!=='undefined'&&state.windows)return panel('User guide','<p><a href="/User-guide.pdf" target="_blank" rel="noopener">Read the user guide (PDF)</a></p>');return panel('Open from Applications','<p><a href="/User-guide.pdf" target="_blank" rel="noopener">Read the user guide (PDF)</a></p><p>Keep a copy of this AppImage in your Applications folder and add a WKS Staff Planner shortcut for your account.</p><p><button class="button" id="install-staff">Add to applications menu</button></p>')}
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

// Settings → Your data: the storage folder, removal and starting again.
let dataRemoval=null;
function dataSize(n){return n>1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB'}
function dataPage(d){
 const box=c=>`<label class="data-check"><input type="checkbox" name="category" value="${c.key}"${c.count?'':' disabled'}> ${safe(c.label)} <small>${c.count}</small></label>`;
 return title('Your data','Everything you enter is saved on this computer.','<a class="button" href="#settings/backup">Workspace backups</a>')+
 `<section class="panel panel-body data-card"><h2>Where it is saved</h2><p><code id="data-path">${safe(d.folder)}</code></p><div class="actions"><button class="button primary" data-data="open">Open folder</button><button class="button" data-data="copy">Copy path</button></div><p class="hint">Close the planner (Settings → Quit planner) before moving or deleting files in this folder.</p></section>`+
 `<section class="panel panel-body data-card"><h2>Remove information from ${d.year}</h2><p>To work on another year, change the year at the top of the page.</p><form id="data-remove"><fieldset><legend>Can be undone with History / undo</legend>${d.categories.filter(c=>!c.permanent).map(box).join('')}<div class="data-filters"><label>Term<select class="input" name="term">${options([[0,'All terms'],...[1,2,3,4].map(n=>[n,'Term '+n])],'0')}</select></label><label>Subject<select class="input" name="code">${options([['','All subjects'],...d.subjects.map(s=>[s.code,s.name])],'')}</select></label></div><p class="hint">Term and subject apply to lesson plans, teaching plan topics and assessments.</p></fieldset><fieldset><legend>Permanent</legend>${d.categories.filter(c=>c.permanent).map(box).join('')}</fieldset><button class="button">Review removal</button></form><div id="data-review" aria-live="polite"></div></section>`+
 `<section class="panel panel-body data-card"><h2>Backup files in this folder</h2><p>These may contain learner and parent details. Backups you downloaded are kept wherever your browser saved them.</p>${d.backups.map(b=>`<div class="lib-row"><div><strong>${safe(b.name)}</strong><small>${dataSize(b.size)}</small></div><button class="button" data-data="delete-backup" data-name="${safe(b.name)}">Delete</button></div>`).join('')||'<p class="hint">None.</p>'}</section>`+
 `<section class="panel panel-body data-card"><h2>Start again</h2><p>Remove your profile, timetable, planning, learners and history for <strong>both years</strong>. The planner returns to the first-run screen.</p><form id="data-reset"><label class="data-check"><input type="checkbox" name="keep_backup" checked> Save a backup first</label><label class="data-check"><input type="checkbox" name="backups"> Also delete the backup files listed above</label><label class="data-check"><input type="checkbox" name="libraries"> Also remove imported lesson libraries</label><label>Type DELETE to confirm<input class="input" name="confirm" autocomplete="off"></label><button class="button">Remove everything</button></form></section>`}
async function loadDataPage(){const request=sequence,d=await api('/api/data');if(request!==sequence)return;dataRemoval=null;app.innerHTML=dataPage(d)}
function removalRequest(form){const f=new FormData(form);return {categories:f.getAll('category'),term:Number(f.get('term')),code:f.get('code')}}
app.addEventListener('change',e=>{if(!e.target.closest('#data-remove'))return;dataRemoval=null;document.querySelector('#data-review').innerHTML=''});
app.addEventListener('submit',async e=>{const form=e.target;if(!['data-remove','data-reset'].includes(form.id))return;e.preventDefault();try{
 if(form.id==='data-remove'){const request=removalRequest(form),plan=await api('/api/change/data-preview',request);dataRemoval={...request,receipt:plan.receipt,permanent:plan.permanent};
  document.querySelector('#data-review').innerHTML=`<h3>This will remove</h3><ul>${plan.summary.map(x=>'<li>'+safe(x)+'</li>').join('')}</ul>${plan.permanent?'<p class="sp-notice">Class registers and history cannot be brought back with undo. Download a workspace backup first if you may need them.</p>':''}${plan.total?'<button type="button" class="button primary" data-data="apply">Remove now</button>':'<p>Nothing matches this selection.</p>'}`;return}
 const f=new FormData(form);if(f.get('confirm')!=='DELETE')throw Error('Type DELETE to confirm.');
 if(!confirm('Remove all planner information for both years?'))return;
 const result=await api('/api/change/data-reset',{confirm:'DELETE',keep_backup:f.has('keep_backup'),backups:f.has('backups'),libraries:f.has('libraries')});
 try{localStorage.clear()}catch{}
 if(result.backup)alert('A backup was saved in the planner folder:\n'+result.backup);
 location.href='/';
}catch(error){notify(error.message)}});
app.addEventListener('click',async e=>{const b=e.target.closest('[data-data]');if(!b)return;const action=b.dataset.data;try{
 if(action==='open'){await api('/api/change/open-folder',{});notify('Folder opened.')}
 if(action==='copy'){await navigator.clipboard.writeText(document.querySelector('#data-path').textContent);notify('Path copied.')}
 if(action==='delete-backup'){if(!confirm('Permanently delete '+b.dataset.name+'?'))return;await api('/api/change/data-delete-backup',{name:b.dataset.name});await loadDataPage();notify('Backup deleted.')}
 if(action==='apply'){if(!dataRemoval||dataRemoval.permanent&&!confirm('This cannot be undone. Remove now?'))return;b.disabled=true;await api('/api/change/data-remove',dataRemoval);state=await api('/api/state');classes=Object.assign(Object.create(null),(await api('/api/register')).classes);group='';await loadDataPage();notify('Removed.')}
}catch(error){b.disabled=false;notify(error.message)}});

