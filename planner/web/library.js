// Lesson Library: browse a subject's library by term, topic and sub-topic; read and edit lessons; add ticked lessons to a class.
let libData=null,libAdd=null;
const libPrefsKey='wks-lesson-library-'+activeYear;
let libPrefs={id:'',code:'',open:'',expanded:['T1']};try{libPrefs={...libPrefs,...JSON.parse(localStorage.getItem(libPrefsKey)||'{}')}}catch{}
const libTicked=new Set();let libEditing=false;
function rememberLibrary(){try{localStorage.setItem(libPrefsKey,JSON.stringify({id:libPrefs.id,code:libPrefs.code,open:libPrefs.open,expanded:libPrefs.expanded}))}catch{}}
const libIntro='Browse your lesson libraries, read and edit lessons, and add them to your planner.';
function lessonLibraryPage(){return title('Lesson Library',libIntro,libraryButtons())+'<p>Loading…</p>'}
function libraryButtons(){return '<button type="button" class="button" data-templates="open">Download templates</button><a class="button" href="#settings/libraries">Import a library</a><a class="button" href="#subject-planner">Subject Planner</a>'}
async function loadLessonLibrary(){const request=sequence;const data=await api('/api/library-browser?id='+encodeURIComponent(libPrefs.id||''));if(request!==sequence||ui.page!=='library')return;
 if(data.library&&data.library.id!==libPrefs.id){libTicked.clear();libPrefs.id=data.library.id}libData=data;
 if(!data.classes.some(c=>c.code===libPrefs.code))libPrefs.code=data.classes[0]?.code||'';
 if(libPrefs.open&&!data.library?.lessons.some(l=>l.id===libPrefs.open))libPrefs.open='';rememberLibrary();renderLessonLibrary()}
function libLessons(){return libData.library.lessons}
function libNumber(l){const same=libLessons().filter(x=>x.term===l.term);return same.indexOf(l)+1}
function libEdit(id){return libData.edits[id]}
function libShown(l){const e=libEdit(l.id);return e&&e.use==='edited'?{...l,...e.lesson}:l}
function libIdsUnder(kind,key){const ls=libLessons();return ls.filter(l=>kind==='term'?l.term===key:kind==='module'?l.module_id===key:l.section_id===key).map(l=>l.id)}
function libBox(ids,label){const n=ids.filter(k=>libTicked.has(k)).length;return `<input type="checkbox" class="lib-tick" aria-label="${safe(label)}" data-ids="${safe(ids.join(' '))}"${n&&n===ids.length?' checked':''}${n&&n<ids.length?' data-partial="true"':''}>`}
function libTags(l){const tags=[];if(libEdit(l.id))tags.push('<span class="lib-tag lib-tag-edit">Edited</span>');
 for(const p of libData.planned[l.id]||[])tags.push(`<span class="lib-tag" title="${safe(dateFormat(p.date,fullDate))}">${safe(p.group)} · ${dateFormat(p.date)}</span>`);
 if(l.kind==='assessment_draft'||/^FORMAL ASSESSMENT/i.test(l.title))tags.push('<span class="lib-tag lib-tag-task">Assessment</span>');return tags.join('')}
function libTree(){
 const lib=libData.library,open=new Set(libPrefs.expanded);
 return [1,2,3,4].map(term=>{const mods=lib.modules.filter(m=>m.term===term);if(!mods.length)return '';const ids=libIdsUnder('term',term);
  return `<details class="lib-term" data-key="T${term}"${open.has('T'+term)?' open':''}><summary>${libBox(ids,'Term '+term)}<strong>Term ${term}</strong><small>${mods.length} topic${mods.length===1?'':'s'} · ${ids.length} lessons</small></summary>`+
  mods.map(m=>{const mids=libIdsUnder('module',m.id);return `<details class="lib-module" data-key="${safe(m.id)}"${open.has(m.id)?' open':''}><summary>${libBox(mids,m.title)}<strong>${safe(m.title)}</strong><small>${mids.length} lesson${mids.length===1?'':'s'}</small></summary>`+
   m.sections.map(s=>{const sl=libLessons().filter(l=>l.section_id===s.id);return `<div class="lib-section"><div class="lib-section-head">${libBox(sl.map(l=>l.id),s.title)}<span>${safe(s.title)}</span></div>`+
    sl.map(l=>`<div class="lib-lesson${l.id===libPrefs.open?' is-open':''}">${libBox([l.id],libShown(l).title)}<button type="button" class="lib-open" data-lib-open="${safe(l.id)}"><span class="lib-n">${libNumber(l)}</span><span class="lib-t">${safe(libShown(l).title)}</span></button><span class="lib-tags">${libTags(l)}</span></div>`).join('')+'</div>'}).join('')+'</details>'}).join('')+'</details>'}).join('')}
function libList(title,items){items=(items||[]).filter(x=>String(x).trim());return items.length?`<h3>${title}</h3><ul>${items.map(x=>'<li>'+safe(x)+'</li>').join('')}</ul>`:''}
function libPara(title,text){return String(text||'').trim()?`<h3>${title}</h3><p class="lib-pre">${safe(text)}</p>`:''}
function libSources(l){const lib=libData.library;return (l.sources||[]).map(r=>{const src=lib.sources.find(s=>s.id===r.document_id);return `<a href="${yearUrl('/library/source?id='+encodeURIComponent(r.document_id))}#page=${r.pdf_pages[0]}" target="_blank" rel="noopener">${safe(src?.title||r.source)} · PDF ${r.pdf_pages.length===1?'p.':'pp.'} ${r.pdf_pages[0]}${r.pdf_pages.length>1?'–'+r.pdf_pages.at(-1):''}</a>`}).join('<br>')}
function libLessonView(){
 const original=libLessons().find(l=>l.id===libPrefs.open);if(!original)return '<div class="lib-empty"><h2>Choose a lesson</h2><p>Open a term and a topic, then click a lesson to read it here. Tick lessons to add them to a class.</p></div>';
 if(libEditing)return libEditForm(original);
 const e=libEdit(original.id),l=libShown(original),m=libData.library.modules.find(x=>x.id===l.module_id),s=m?.sections.find(x=>x.id===l.section_id);
 const planned=(libData.planned[l.id]||[]).map(p=>`${p.group} on ${dateFormat(p.date,{weekday:'short',day:'numeric',month:'short'})}`);
 const version=e?`<label class="lib-version">Version<select class="input" id="lib-version">${options([['edited','My edit (saved '+dateFormat(e.saved)+')'],['original','Original (library revision '+libData.library.revision+')']],e.use)}</select></label>`+
  (e.use==='edited'?'<p class="hint">Your edit is used when you add this lesson to your planner. Lessons already in your planner are not changed.</p>':'<p class="hint">The original is used when you add this lesson to your planner. Your edit is kept.</p>')+
  ((original.revision||1)>(e.based_on_revision||1)?'<p class="sp-notice">The library has a newer version of this lesson than the one you edited. Choose Original to read it.</p>':''):'';
 const steps=(l.stages||[]).map(st=>`<li><strong>${st.minutes} min · ${safe(st.title)}:</strong> ${safe(st.instructions)}</li>`).join('');
 return `<div class="lib-view-head"><p class="lib-crumbs">Term ${l.term} · ${safe(m?.title||'')} · ${safe(s?.title||'')} · Lesson ${libNumber(original)}</p>
  <div class="actions"><button type="button" class="button" data-lib-act="edit">${e?'Edit my version':'Edit lesson'}</button><button type="button" class="button" data-lib-act="print">Print</button></div></div>
  <h2>${safe(l.title)}${e?' <span class="lib-tag lib-tag-edit">Edited</span>':''}</h2><p class="lib-meta">${l.estimated_minutes||''} minutes${planned.length?' · Planned for '+safe(planned.join(', ')):' · Not yet in your planner'}</p>${version}
  <div class="lib-cols"><div>${libList('What learners learn',l.content_points)}${libList('Learning objectives',l.objectives)}${libList('Success criteria',l.success_criteria)}${libPara('Resources',l.resources)}${libSources(l)?'<h3>Sources</h3><p>'+libSources(l)+'</p>':''}</div>
  <div>${steps?'<h3>Lesson sequence</h3><ol class="lib-steps">'+steps+'</ol>':''}${libPara('Activities and exercises',l.activities)}${libPara('Assessment for learning',l.assessment)}
  ${l.differentiation?libPara('Support',l.differentiation.support)+libPara('Extension',l.differentiation.extension):''}${libPara('Homework',l.homework)}${libPara('Safety',l.safety)}${libPara('Teacher note',l.teacher_note)}</div></div>`}
function libStepRow(st={minutes:10,title:'',instructions:''}){return `<div class="lib-step"><label>Minutes<input class="input" type="number" min="0" max="240" name="minutes" value="${Number(st.minutes)||0}"></label><label>Step<input class="input" name="step" maxlength="80" value="${safe(st.title)}"></label><label class="lib-wide">What happens<textarea class="input" name="instructions" rows="2" maxlength="1500">${safe(st.instructions)}</textarea></label><button type="button" class="button text" data-lib-act="step-remove" aria-label="Remove this step">Remove</button></div>`}
function libEditForm(original){
 const l=libShown(original),e=libEdit(original.id),area=(name,label,value,rows=4,limit=3000)=>`<label>${label}<textarea class="input" name="${name}" rows="${rows}" maxlength="${limit}">${safe(value||'')}</textarea></label>`;
 return `<form id="lib-edit" class="lib-form"><h2>Edit lesson</h2><p class="hint">Your version is saved in your planner and kept when a newer library is imported. The original stays available.</p>
  <label>Lesson title<input class="input" name="title" maxlength="140" required value="${safe(l.title)}"></label>
  ${area('content_points','What learners learn (one point per line)',(l.content_points||[]).join('\n'),3)}${area('objectives','Learning objectives (one per line)',(l.objectives||[]).join('\n'),3)}${area('success_criteria','Success criteria (one per line)',(l.success_criteria||[]).join('\n'),3)}
  <fieldset><legend>Lesson sequence</legend><div id="lib-steps">${(l.stages||[]).map(libStepRow).join('')}</div><button type="button" class="button" data-lib-act="step-add">Add a step</button></fieldset>
  ${area('activities','Activities and exercises',l.activities,3)}${area('assessment','Assessment for learning',l.assessment,4)}${area('support','Support',l.differentiation?.support,2,1500)}${area('extension','Extension',l.differentiation?.extension,2,1500)}
  ${area('homework','Homework',l.homework,2)}${area('resources','Resources',l.resources,3)}${area('safety','Safety',l.safety,2,1000)}${area('teacher_note','Teacher note',l.teacher_note,2)}
  <div class="actions"><button class="button primary">Save my version</button><button type="button" class="button" data-lib-act="cancel">Cancel</button>${e?'<button type="button" class="button text" data-lib-act="remove-edit">Remove my edit</button>':''}</div></form>`}
function renderLessonLibrary(){
 if(ui.page!=='library'||!libData)return;const d=libData;
 if(!d.library){app.innerHTML=title('Lesson Library',libIntro,libraryButtons())+'<section class="panel panel-body"><h2>No lesson libraries yet</h2><p>Import the library file for a subject to read its lessons here and add them to your planner.</p><div class="actions"><a class="button primary" href="#settings/libraries">Import a library</a></div></section>';return}
 const n=libTicked.size,cls=d.classes.find(c=>c.code===libPrefs.code);
 const add=d.classes.length?`<label class="lib-inline">Add to<select class="input" id="lib-class">${options(d.classes.map(c=>[c.code,c.group+' · '+c.name]),libPrefs.code)}</select></label><button type="button" class="button primary" data-lib-act="add"${n?'':' disabled'}>Add ${n||''} selected lesson${n===1?'':'s'}</button>`:'<span class="hint">None of your classes uses this library yet.</span>';
 app.innerHTML=title('Lesson Library',libIntro,libraryButtons())+
  `<section class="panel panel-body lib-bar"><label class="lib-inline">Subject<select class="input" id="lib-subject">${options(d.libraries.map(l=>[l.id,l.title+' · '+l.lessons+' lessons']),d.library.id)}</select></label>
   <div class="lib-add">${n?`<span><strong>${n} ticked</strong> <button type="button" class="button text" data-lib-act="clear">Clear</button></span>`:''}${add}</div></section>
  <div class="lib-panes"><section class="panel lib-tree" aria-label="Lessons by term">${libTree()}</section><section class="panel lib-view" id="lib-view" aria-live="polite">${libLessonView()}</section></div>`;
 for(const box of app.querySelectorAll('.lib-tick[data-partial]'))box.indeterminate=true;
 if(cls&&n)app.querySelector('[data-lib-act="add"]').title=`Adds the ticked lessons to ${cls.group} ${cls.name}, in the first free periods from today`;
}
function libFormLesson(form){const f=form.elements,lines=name=>f[name].value.split('\n').map(x=>x.trim()).filter(Boolean);
 return {title:f.title.value,content_points:lines('content_points'),objectives:lines('objectives'),success_criteria:lines('success_criteria'),
  stages:[...form.querySelectorAll('.lib-step')].map(r=>({minutes:Number(r.querySelector('[name=minutes]').value)||0,title:r.querySelector('[name=step]').value,instructions:r.querySelector('[name=instructions]').value})),
  activities:f.activities.value,assessment:f.assessment.value,differentiation:{support:f.support.value,extension:f.extension.value},homework:f.homework.value,resources:f.resources.value,safety:f.safety.value,teacher_note:f.teacher_note.value}}
function libRedrawView(){const v=app.querySelector('#lib-view');if(v)v.innerHTML=libLessonView();for(const r of app.querySelectorAll('.lib-lesson'))r.classList.toggle('is-open',r.querySelector('[data-lib-open]')?.dataset.libOpen===libPrefs.open)}
async function libAddLessons(){
 const request={library:libData.library.id,code:libPrefs.code,lessons:[...libTicked]};const r=await api('/api/change/library-add-preview',request);libAdd={request,result:r};
 let box=document.querySelector('#lib-add-dialog');if(!box){box=document.createElement('dialog');box.id='lib-add-dialog';document.body.append(box)}
 const rows=r.rows.map(x=>`<tr><td>${dateFormat(x.date,{weekday:'short',day:'numeric',month:'short'})}<small>${x.start}–${x.end}</small></td><td>${safe(x.title)}</td></tr>`).join('');
 box.innerHTML=`<div class="dialog-head"><div><h2>Add lessons to ${safe(r.group)}</h2><p>Each lesson goes into the next free period from today in its term. Held periods and the catch-up week are skipped.</p></div></div><div class="dialog-body">
  ${rows?`<table class="lib-add-table"><thead><tr><th>Period</th><th>Lesson</th></tr></thead><tbody>${rows}</tbody></table>`:'<p>No lessons can be added.</p>'}
  ${r.skipped.length?`<p class="sp-notice">Already in your planner, so not added again: ${safe(r.skipped.join('; '))}</p>`:''}
  ${r.unplaced.length?`<p class="sp-notice">No free period left in the term for: ${safe(r.unplaced.join('; '))}</p>`:''}${r.warnings.map(w=>'<p class="hint">'+safe(w)+'</p>').join('')}
  <div class="actions">${rows?`<button type="button" class="button primary" id="lib-add-apply">Add ${r.rows.length} lesson${r.rows.length===1?'':'s'}</button>`:''}<button type="button" class="button" id="lib-add-close">Cancel</button></div></div>`;
 box.querySelector('#lib-add-close').onclick=()=>box.close();
 const go=box.querySelector('#lib-add-apply');if(go)go.onclick=async()=>{go.disabled=true;try{const done=await api('/api/change/library-add-apply',{request:libAdd.request,receipt:libAdd.result.receipt});box.close();libTicked.clear();notify(`${done.added} lesson${done.added===1?'':'s'} added. Undo is in History.`);await loadLessonLibrary()}catch(error){go.disabled=false;notify(error.message)}};
 box.showModal()}
function libPrint(){const v=app.querySelector('#lib-view');if(!v)return;document.body.classList.add('lib-printing');window.print();setTimeout(()=>document.body.classList.remove('lib-printing'),500)}
app.addEventListener('change',async e=>{
 if(ui.page!=='library')return;const t=e.target;
 try{
  if(t.id==='lib-subject'){libPrefs.id=t.value;libPrefs.open='';libEditing=false;libTicked.clear();rememberLibrary();return await loadLessonLibrary()}
  if(t.id==='lib-class'){libPrefs.code=t.value;rememberLibrary();return}
  if(t.id==='lib-version'){await api('/api/change/library-edit',{id:libPrefs.open,action:'use',use:t.value});notify(t.value==='edited'?'Your edit will be used in your planner.':'The original will be used in your planner.');return await loadLessonLibrary()}
  if(t.classList.contains('lib-tick')){for(const k of t.dataset.ids.split(' '))t.checked?libTicked.add(k):libTicked.delete(k);const y=app.querySelector('.lib-tree').scrollTop,w=window.scrollY;renderLessonLibrary();app.querySelector('.lib-tree').scrollTop=y;window.scrollTo(0,w)}
 }catch(error){notify(error.message)}});
app.addEventListener('toggle',e=>{const d=e.target;if(ui.page!=='library'||!d.matches?.('details[data-key]'))return;const k=d.dataset.key,s=new Set(libPrefs.expanded);d.open?s.add(k):s.delete(k);libPrefs.expanded=[...s];rememberLibrary()},true);
app.addEventListener('click',async e=>{
 if(ui.page!=='library')return;
 if(e.target.closest('summary')&&e.target.classList.contains('lib-tick'))return; // ticking a term or topic does not fold it
 const open=e.target.closest('[data-lib-open]');if(open){if(libEditing&&!confirm('Leave the lesson you are editing? Unsaved changes are lost.'))return;libEditing=false;libPrefs.open=open.dataset.libOpen;rememberLibrary();libRedrawView();if(innerWidth<1000)app.querySelector('#lib-view').scrollIntoView({block:'start'});return}
 const b=e.target.closest('[data-lib-act]');if(!b)return;const a=b.dataset.libAct;
 try{
  if(a==='clear'){libTicked.clear();renderLessonLibrary()}
  if(a==='add')await libAddLessons();
  if(a==='edit'){libEditing=true;libRedrawView()}
  if(a==='cancel'){libEditing=false;libRedrawView()}
  if(a==='print')libPrint();
  if(a==='step-add')app.querySelector('#lib-steps').insertAdjacentHTML('beforeend',libStepRow());
  if(a==='step-remove')b.closest('.lib-step').remove();
  if(a==='remove-edit'){if(!confirm('Remove your edit of this lesson? The original lesson is used again. Undo is in History.'))return;await api('/api/change/library-edit',{id:libPrefs.open,action:'remove'});libEditing=false;notify('Your edit was removed.');await loadLessonLibrary()}
 }catch(error){notify(error.message)}});
app.addEventListener('submit',async e=>{if(e.target.id!=='lib-edit')return;e.preventDefault();const b=e.target.querySelector('.primary');b.disabled=true;
 try{await api('/api/change/library-edit',{id:libPrefs.open,action:'save',lesson:libFormLesson(e.target)});libEditing=false;notify('Your version of the lesson is saved. Undo is in History.');await loadLessonLibrary()}catch(error){b.disabled=false;notify(error.message)}});

// Lesson library templates from the ATPs (library_templates.py): choose grades and subjects, download one ZIP.
function templateChooser(){
 const mine=new Set(Object.values(state.framework_for||{}));
 const grades=[...new Set(state.frameworks.map(f=>f.grade))];
 if(!grades.length)return '<p>No subjects are on this computer yet. Add your classes (each class downloads its grade), or download subjects under <a href="#data/frameworks">Import/Export → CAPS starter frameworks</a>.</p>';
 return '<p>Each template starts a lesson library from the Annual Teaching Plan: its topics, content and assessment, with a prompt for an AI chat. Add your textbook pages from Settings → File converter, and the AI writes lessons that fit what you teach from.</p>'+
  grades.map(g=>'<fieldset class="pack-group"><legend>Grade '+g+'</legend>'+state.frameworks.filter(f=>f.grade===g).map(f=>'<label class="check-field"><input type="checkbox" data-template-id="'+safe(f.id)+'"'+(mine.has(f.id)?' checked':'')+'> '+safe(f.subject)+'</label>').join('')+'</fieldset>').join('')+
  '<div class="actions"><button type="button" class="button primary" data-templates="download">Download ticked templates</button></div>';
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-templates]');if(!b)return;
 if(b.dataset.templates==='open'){showEditor({heading:'Download lesson library templates',subtitle:'Your own subjects are ticked.',collection:'',body:templateChooser()});return}
 const ids=[...document.querySelectorAll('[data-template-id]:checked')].map(x=>x.dataset.templateId);
 if(!ids.length){notify('Tick at least one subject.');return}
 if(ids.length>60){notify('Choose at most 60 subjects at a time.');return}
 const link=document.createElement('a');link.href='/exports/library-templates.zip?'+ids.map(i=>'id='+encodeURIComponent(i)).join('&');link.download='';document.body.append(link);link.click();link.remove();
});
