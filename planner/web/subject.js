// Subject Planner: one class's lessons for a whole term, with quick actions on each period.
let subjectData=null,pickerData=null,libraryPicker=null,libraryPickerItem=null;
const subjectPrefsKey='wks-subject-planner-'+activeYear;
let subjectPrefs={term:0,code:'',library:''};try{subjectPrefs={...subjectPrefs,...JSON.parse(localStorage.getItem(subjectPrefsKey)||'{}')}}catch{}
function rememberSubject(){try{localStorage.setItem(subjectPrefsKey,JSON.stringify(subjectPrefs))}catch{}}
const subjectIntro='One class’s lessons for the whole term: what is taught, what is planned and what comes next.';
function subjectPlannerPage(){return title('Subject Planner',subjectIntro)+'<p>Loading…</p>'}
function libraryCompatible(code){return !!state.library_subjects?.includes(code)}
function currentTerm(){return state.terms.find(t=>ui.date>=t.start&&ui.date<=t.end)?.number||1}
function librarySourceLinks(lesson){const lib=pickerData?.library;if(!lib)return '';return lesson.sources.map(r=>{const src=lib.sources.find(s=>s.id===r.document_id);return `<a href="${yearUrl('/library/source?id='+encodeURIComponent(r.document_id))}#page=${r.pdf_pages[0]}" target="_blank" rel="noopener">${safe(src?.title||r.source)} · PDF ${r.pdf_pages.length===1?'p.':'pp.'} ${r.pdf_pages[0]}${r.pdf_pages.length>1?'–'+r.pdf_pages.at(-1):''}</a>`}).join('<br>')}
function lessonLibraryNote(plan){if(!plan?.library_ids?.length)return '';return `<p class="hint library-linked">From the lesson library. This copy can be edited freely.</p>`}
async function loadSubjectPlanner(){const request=sequence;const term=subjectPrefs.term||currentTerm();subjectData=await api('/api/subject-planner?code='+encodeURIComponent(subjectPrefs.code||'')+'&term='+term);if(request!==sequence||ui.page!=='subject-planner')return;subjectPrefs.code=subjectData.code;subjectPrefs.term=subjectData.term;rememberSubject();renderSubjectPlanner()}
function fillTermButton(d,term){const t=state.terms.find(x=>x.number===term);if(!t)return '';const from=ui.date>=t.start&&ui.date<=t.end?ui.date:t.start;return `<button class="button primary" data-action="library-fill" data-value="term" data-code="${safe(d.code)}" data-date="${from}">Fill from library</button>`}
function spStatus(x){
 if(x.held)return ['held','Held: no teaching'];
 if(x.plan?.moved_to)return ['moved','Moved to '+dateFormat(x.plan.moved_to)];
 if(x.plan?.status==='Taught')return ['taught','Taught'];
 if(x.plan?.status==='Partly taught')return ['partly','Partly taught'];
 if(x.plan)return ['planned','Planned'];
 if(x.buffer)return ['catchup','Catch-up week'];
 return ['empty','Not planned'];
}
function spRow(x,d){
 const [kind,label]=spStatus(x),past=x.date<d.today,when=dateFormat(x.date,{weekday:'short',day:'numeric',month:'short'});
 const lib=x.plan?.library?.length?`<small>Library lesson ${x.plan.library.map(l=>l.number?l.number:'').filter(Boolean).join(', ')}${x.plan.library.length===1&&x.plan.library[0].title!==x.plan.title?' · '+safe(x.plan.library[0].title):''}</small>`:'';
 const tasks=x.assessments.map(a=>`<span class="sp-task">${safe(a)}</span>`).join('');
 const acts=[];
 if(!x.held){
  acts.push(`<button class="button" data-sp="open" data-id="${safe(x.id)}">${x.plan?'Open':'Plan'}</button>`);
  if(x.plan&&!x.plan.moved_to&&x.plan.status!=='Taught'){
   if(x.date<=d.today)acts.push(`<button class="button" data-sp="taught" data-id="${safe(x.id)}">Taught</button>`);
   acts.push(`<button class="button" data-sp="missed" data-id="${safe(x.id)}" title="This lesson did not happen: it and the planned lessons after it move on by one period">Not taught</button>`);
  }
  if(!x.plan&&!x.assessments.length)acts.push(`<button class="button text" data-sp="hold" data-id="${safe(x.id)}" title="No teaching in this period, for example an outing. Filling and moving lessons skip it.">Hold</button>`);
 } else acts.push(`<button class="button text" data-sp="release" data-id="${safe(x.id)}">Release</button>`);
 return `<tr class="sp-${kind}${past?' sp-past':''}${x.date===d.today?' sp-today':''}"><td class="sp-when"><strong>${when}</strong><small>${x.start}–${x.end}</small></td>
  <td><span class="sp-state sp-state-${kind}">${label}</span>${x.plan&&!x.held?`<span class="sp-title">${safe(x.plan.title||'Untitled plan')}</span>`:''}${lib}${tasks}</td>
  <td class="sp-actions">${acts.join('')}</td></tr>`;
}
function renderSubjectPlanner(){
 if(ui.page!=='subject-planner'||!subjectData)return;
 const d=subjectData,term=d.term;
 if(!d.code){app.innerHTML=title('Subject Planner',subjectIntro)+'<section class="panel panel-body"><h2>No classes to show yet</h2><p>Subjects you teach appear here once they are on your timetable.</p><div class="actions"><a class="button primary" href="#timetable">Timetable</a></div></section>';return}
 const ps=d.periods,count=f=>ps.filter(f).length;
 const taught=count(x=>x.plan?.status==='Taught'),planned=count(x=>x.plan&&!x.plan.moved_to&&x.plan.status!=='Taught'&&!x.held),held=count(x=>x.held);
 const open=count(x=>!x.plan&&!x.held&&x.date>=d.today);
 const lib=d.library;
 const pace=lib?(lib.remaining===0?`All ${lib.lessons} library lessons for this term are planned.`
   :lib.remaining<=lib.free?`${lib.remaining} library lesson${lib.remaining===1?'':'s'} still to plan, and ${lib.free} free period${lib.free===1?'':'s'} left before the catch-up week. Next: <strong>${safe(lib.next)}</strong>.`
   :`${lib.remaining} library lessons still to plan, but only ${lib.free} free period${lib.free===1?'':'s'} left before the catch-up week. ${lib.remaining-lib.free} will not fit: use the catch-up week, or skip or shorten lessons. Next: <strong>${safe(lib.next)}</strong>.`):'';
 const weeks=[...new Set(ps.map(x=>x.week))];
 const body=weeks.map(w=>{const rows=ps.filter(x=>x.week===w),first=rows[0],last=rows.at(-1),now=rows.some(x=>x.date===d.today)||(d.today>=first.date&&d.today<=last.date);
  return `<tbody class="sp-week${now?' sp-now':''}"><tr class="sp-week-head"><th colspan="3">Week ${w} (Week ${first.rotation}) · ${dateFormat(first.date)}${last.date!==first.date?' – '+dateFormat(last.date):''}${now?' · this week':''}</th></tr>${rows.map(x=>spRow(x,d)).join('')}</tbody>`}).join('');
 app.innerHTML=title('Subject Planner',subjectIntro,(lib?fillTermButton(d,term):'')+checklistLink()+'<a class="button" href="#settings/libraries">Lesson libraries</a>')+
 `<div class="panel panel-body sp-controls"><label>Class and subject<select class="input" id="sp-subject">${options(d.subjects.map(a=>[a.code,a.group+' · '+a.name]),d.code)}</select></label>
   <div class="chips" role="group" aria-label="Term">${[1,2,3,4].map(n=>`<button type="button" data-sp="term" data-value="${n}" aria-pressed="${n===term}">Term ${n}</button>`).join('')}</div></div>
  <section class="panel panel-body sp-summary"><p><strong>${ps.length} periods</strong> in Term ${term} (${dateFormat(d.start)} – ${dateFormat(d.end)}) · ${taught} taught · ${planned} planned · ${open} not yet planned${held?` · ${held} held`:''}</p>
   ${lib?`<p>${pace}</p>`:'<p class="hint">No lesson library matches this class, so plans are written in the lesson editor. A library can be added under Lesson libraries.</p>'}
   <p class="hint">If a lesson does not happen, choose <strong>Not taught</strong>: it and the planned lessons after it move on by one period. Hold a period when there will be no teaching, for example an outing.</p></section>
  <section class="panel"><table class="sp-table">${body||'<tbody><tr><td>No lessons for this class in this term.</td></tr></tbody>'}</table></section>`;
 paintSubjects();
 app.querySelector('.sp-now')?.scrollIntoView({block:'start'});
}
async function editSubjectPeriod(id){const slot=subjectData.periods.find(s=>s.id===id);if(!slot)return;ui.date=slot.date;week=await api('/api/week?date='+slot.date);showLesson(id)}
async function subjectAction(a,id){
 const d=subjectData,i=d.periods.findIndex(x=>x.id===id),x=d.periods[i];
 if(a==='open')return editSubjectPeriod(id);
 if(a==='hold'||a==='release'){await api('/api/change/subject-hold',{code:d.code,term:d.term,id,held:a==='hold'});notify(a==='hold'?'Period held. Filling and moving lessons will skip it.':'Period released.');return loadSubjectPlanner()}
 if(a==='taught'){await api('/api/change/lesson-outcome',{id,reason:'Taught',reason_note:''});notify('Marked as taught.');return loadSubjectPlanner()}
 if(a==='missed'){
  const later=d.periods.slice(i+1).filter(p=>!p.held&&!p.plan?.moved_to);
  const target=later[0];if(!target)throw Error('There is no later period this term to move the lesson to. Open the lesson and choose Move lesson.');
  const gap=later.findIndex(p=>!p.plan);const moving=gap<0?later.length:gap;
  if(!confirm(`“${x.plan.title||'This lesson'}” on ${dateFormat(x.date,fullDate)} was not taught.\n\nIt moves to ${dateFormat(target.date,fullDate)}, and ${moving?`the ${moving} planned lesson${moving===1?'':'s'} after it move${moving===1?'s':''} on by one period`:'nothing else needs to move'}. Undo is in History.`))return;
  await api('/api/change/reschedule',{id,target:target.id,mode:'shift',reason:'Not taught',reason_note:''});
  notify('Lessons moved on by one period.');return loadSubjectPlanner();
 }
}
app.addEventListener('change',async e=>{if(e.target.id!=='sp-subject')return;subjectPrefs.code=e.target.value;rememberSubject();try{await loadSubjectPlanner()}catch(error){notify(error.message)}});
app.addEventListener('click',async e=>{const b=e.target.closest('[data-sp]');if(!b)return;try{
 if(b.dataset.sp==='term'){subjectPrefs.term=Number(b.dataset.value);rememberSubject();return await loadSubjectPlanner()}
 b.disabled=true;await subjectAction(b.dataset.sp,b.dataset.id);
}catch(error){notify(error.message)}finally{b.disabled=false}});

// Settings → Lesson libraries: import, replace and remove subject libraries.
let libraryUpload=null;
function librariesPage(d){return title('Lesson libraries','Add the lesson libraries you have prepared for each subject and grade.','<a class="button" href="#settings/convert">File converter</a><a class="button" href="#subject-planner">Subject Planner</a>')+
 `<section class="panel panel-body lib-card"><h2>Import a library</h2><p>Choose the <strong>library.json</strong> file, or the ZIP that contains it. Nothing is added until you have checked it.</p><label>Library file<input class="input" type="file" id="lib-file" accept=".json,.zip,application/json,application/zip"></label><div id="lib-review" aria-live="polite"></div></section>`+
 `<section class="panel panel-body lib-card"><h2>Available libraries</h2>${d.libraries.map(l=>`<div class="lib-row"><div><strong>${safe(l.title)}</strong><small>${safe(l.subject)} · Grade ${safe(l.grade)} · ${l.lessons} lessons · revision ${l.revision} · <br>${l.sources_found} of ${l.sources} source PDFs found</small></div>${l.imported!==false?`<button class="button" data-lib="remove" data-id="${safe(l.id)}" data-title="${safe(l.title)}">Remove</button>`:''}</div>`).join('')}</section>`+
 `<section class="panel panel-body lib-card"><h2>Source PDFs</h2><p>Lesson page links open PDFs from your resource library folder.</p><label>Resource folder<input class="input" id="lib-folder" value="${safe(d.folder)}" placeholder="Full folder path"></label><div class="actions"><button class="button" data-lib="folder">Save folder</button></div></section>`}
async function loadLibraries(){const request=sequence,data=await api('/api/libraries');if(request!==sequence)return;libraryUpload=null;showSettings('libraries',librariesPage(data))}
function listBlock(heading,items,open){return items.length?`<details${open?' open':''}><summary>${heading} (${items.length})</summary><ul>${items.slice(0,60).map(x=>'<li>'+safe(x)+'</li>').join('')}${items.length>60?'<li>…and '+(items.length-60)+' more</li>':''}</ul></details>`:''}
function showLibraryReview(r){
 if(!r.ok)return `<h3>This library cannot be imported</h3><p>${r.error_count} problem${r.error_count===1?'':'s'} found. Ask for these to be corrected in the chat that created it.</p>${listBlock('Problems',r.errors,true)}<div class="actions"><button class="button" data-lib="copy">Copy problem list</button></div>`;
 const kind=r.status==='new'?'New library':r.status==='same'?'Already installed, with identical content':'Replaces the installed revision '+r.installed_revision;
 return `<h3>${safe(r.title)}</h3><p>${kind} · ${safe(r.subject)} · Grade ${safe(r.grade)} · revision ${r.revision}<br>Lessons by term: ${r.terms.map((n,i)=>'Term '+(i+1)+': '+n).join(' · ')}</p>`+
 r.warnings.map(w=>'<p class="sp-notice">'+safe(w)+'</p>').join('')+listBlock('Classes that will see it',r.classes,true)+
 (r.status==='replace'?listBlock('Lessons added',r.added)+listBlock('Lessons changed',r.changed)+listBlock('Lessons removed',r.removed,true)+'<p class="hint">Lesson plans already saved to your timetable are not changed. The replaced file is kept.</p>':'')+
 listBlock('Decisions the library leaves to you',r.decisions)+
 (r.status==='same'?'':`<div class="actions"><button class="button primary" data-lib="apply">${r.status==='new'?'Import library':'Replace library'}</button></div>`)}
function fileBase64(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.slice(reader.result.indexOf(',')+1));reader.onerror=()=>reject(Error('The file could not be read.'));reader.readAsDataURL(file)})}
async function refreshLibraries(message){state=await api('/api/state');await loadLibraries();notify(message)}
app.addEventListener('change',async e=>{if(e.target.id!=='lib-file')return;const area=document.querySelector('#lib-review');libraryUpload=null;area.innerHTML='';const file=e.target.files[0];if(!file)return;
 try{if(file.size>15e6)throw Error('The file is larger than 15 MB. Import library.json on its own.');area.textContent='Checking…';const data=await fileBase64(file),result=await api('/api/change/library-import-preview',{data});libraryUpload={data,result};area.innerHTML=showLibraryReview(result)}catch(error){area.textContent=error.message}});
app.addEventListener('click',async e=>{const b=e.target.closest('[data-lib]');if(!b)return;const a=b.dataset.lib;try{
 if(a==='copy'){await navigator.clipboard.writeText('Please correct these problems in library.json:\n'+libraryUpload.result.errors.join('\n'));notify('Problem list copied.')}
 if(a==='apply'){b.disabled=true;await api('/api/change/library-import-apply',{data:libraryUpload.data,receipt:libraryUpload.result.receipt});await refreshLibraries('Library imported.')}
 if(a==='remove'){if(!confirm('Remove “'+b.dataset.title+'”? Saved lesson plans keep their content.'))return;await api('/api/change/library-remove',{id:b.dataset.id});await refreshLibraries('Library removed.')}
 if(a==='folder'){await api('/api/change/library-folder',{folder:document.querySelector('#lib-folder').value.trim()});await loadLibraries();notify('Resource folder saved.')}
}catch(error){b.disabled=false;notify(error.message)}});

// A separate picker overlays the existing editor, preserving unsaved fields until the teacher confirms replacement.
async function openLibraryPicker(id){
 const item=findLesson(id);if(!item)return;libraryPickerItem=item;
 const term=state.terms.find(t=>t.start<=item.date&&item.date<=t.end)?.number||1;
 let data=await api('/api/library-lessons?code='+encodeURIComponent(item.code)+'&term='+term+'&library='+encodeURIComponent(subjectPrefs.library||''));if(!data.library)throw Error('No lesson library matches this class.');pickerData=data;
 if(!libraryPicker){libraryPicker=document.createElement('dialog');libraryPicker.id='library-picker';document.body.append(libraryPicker)}
 const modules=data.library.modules.filter(m=>m.term===term&&m.scope==='core');
 libraryPicker.innerHTML=`<div class="dialog-head"><div><h2>Choose a library lesson</h2><p>${safe(item.group)} · ${dateFormat(item.date)} · ${safe(data.library.title)}</p></div><button class="button" id="lp-close">Close</button></div><div class="dialog-body"><p class="hint">Selecting a lesson populates the editor. Review and save it normally. Assessment tasks and dates are not created.</p>${data.libraries.length>1?'<label>Library<select class="input" id="lp-library">'+options(data.libraries.map(l=>[l.id,l.title]),data.library.id)+'</select></label>':''}<div class="field-pair"><label>Module<select class="input" id="lp-module">${options(modules.map(m=>[m.id,m.title]),modules[0]?.id)}</select></label><label>Section<select class="input" id="lp-section"></select></label></div><label>Lesson<select class="input" id="lp-lesson"></select></label><div id="lp-preview"></div></div><div class="dialog-foot"><button class="button primary" id="lp-use">Use in lesson editor</button></div>`;
 const update=(level)=>{const m=data.library.modules.find(m=>m.id===libraryPicker.querySelector('#lp-module').value);if(!m)return;if(level==='module')libraryPicker.querySelector('#lp-section').innerHTML=options(m.sections.map(s=>[s.id,s.title]),m.sections[0]?.id);const sec=libraryPicker.querySelector('#lp-section').value;if(level!=='lesson'){const ls=data.library.lessons.filter(l=>l.module_id===m.id&&l.section_id===sec);libraryPicker.querySelector('#lp-lesson').innerHTML=options(ls.map(l=>[l.id,l.title]),ls[0]?.id)}const l=data.library.lessons.find(l=>l.id===libraryPicker.querySelector('#lp-lesson').value);if(l)libraryPicker.querySelector('#lp-preview').innerHTML='<h3>Coverage</h3><ul>'+l.content_points.map(p=>'<li>'+safe(p)+'</li>').join('')+'</ul><p>'+safe(l.resources)+'</p><p>'+librarySourceLinks(l)+'</p>'};
 libraryPicker.querySelector('#lp-module').onchange=()=>update('module');libraryPicker.querySelector('#lp-section').onchange=()=>update('section');libraryPicker.querySelector('#lp-lesson').onchange=()=>update('lesson');libraryPicker.querySelector('#lp-close').onclick=()=>libraryPicker.close();update('module');
 const chooser=libraryPicker.querySelector('#lp-library');if(chooser)chooser.onchange=async()=>{subjectPrefs.library=chooser.value;rememberSubject();libraryPicker.close();await openLibraryPicker(item.id)};
 libraryPicker.querySelector('#lp-use').onclick=async()=>{try{const id=libraryPicker.querySelector('#lp-lesson').value,l=data.library.lessons.find(l=>l.id===id);if(!l)return;const form=dialog.querySelector('form[data-collection="plans"]');if(!form)throw Error('Reopen the lesson editor.');if(!confirm('Replace the editable planning fields with this library lesson? Your saved version stays unchanged until you select Save lesson.'))return;
 const preview=await api('/api/change/library-preview',{code:item.code,term,template_ids:[id],slots:[item.id],mode:'load',allow_replace:true,allow_buffer:true,allow_overrun:true});const draft=preview.changes[0].after;
 if(form.elements.namedItem('topic'))form.elements.namedItem('topic').value=draft.topic||'';
 for(const name of ['title','objectives','activities','resources','exercises','assessment','differentiation','homework']){const input=form.elements.namedItem(name);if(input){input.value=draft[name]||'';input.dispatchEvent(new Event('input',{bubbles:true}))}}
 for(const name of ['weekly_topic','weekly_outline','weekly_activities','weekly_homework']){let input=form.elements.namedItem(name);if(!input){input=document.createElement('input');input.type='hidden';input.name=name;form.append(input)}input.value=draft[name]||''}
 const auto=form.elements.namedItem('auto_weekly');if(auto)auto.value='false';
 let link=form.elements.namedItem('library_ids');if(!link){link=document.createElement('input');link.type='hidden';link.name='library_ids';form.append(link)}link.value=JSON.stringify([id]);form.dataset.dirty='true';libraryPicker.close();notify('Library lesson loaded into the editor. Review and save.');
 }catch(error){notify(error.message)}};
 if(!libraryPicker.open)libraryPicker.showModal();
}
document.addEventListener('click',async e=>{const b=e.target.closest('[data-library-picker]');if(!b)return;try{await openLibraryPicker(b.dataset.libraryPicker)}catch(error){notify(error.message)}});
