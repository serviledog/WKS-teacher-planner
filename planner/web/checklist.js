// Checklist: each section of a class's year plan, with the date it was completed and a note.
// Dates come from the lessons on the Weekly Plan; the teacher can change any entry.
let checklistData=null,checklistDialog=null;
const checklistIntro='Each section of the year plan with the date it was completed. Dates fill in once its lessons have taken place.';
function checklistPage(){return title('ATP Checklists',checklistIntro)+'<p>Loading…</p>'}
function checklistLink(){return '<a class="button" href="#checklist">ATP Checklists</a>'}
async function loadChecklist(){
 const request=sequence;
 if(subjectPrefs.checklistTerm===undefined)subjectPrefs.checklistTerm=currentTerm();
 const data=await api('/api/checklist?code='+encodeURIComponent(subjectPrefs.code||'')+'&term='+subjectPrefs.checklistTerm);
 if(request!==sequence||ui.page!=='checklist')return;
 checklistData=data;subjectPrefs.code=data.code;rememberSubject();renderChecklist();
}
function clDate(day){return dateFormat(day,{day:'numeric',month:'short'})}
function clLesson(l,number){
 const when=l.taught?`<button type="button" class="cl-when cl-taught" data-cl="week" data-date="${l.taught}" title="Open the Weekly Plan for this week">✓ ${clDate(l.taught)}</button>`
  :l.planned?`<button type="button" class="cl-when" data-cl="week" data-date="${l.planned}" title="Open the Weekly Plan for this week">${clDate(l.planned)}</button>`
  :`<span class="cl-when cl-none">${l.optional?'Optional':'Not planned'}</span>`;
 return `<li>${number?`<span class="cl-n">${number}</span>`:''}<span class="cl-text"><strong>${safe(l.title)}</strong>${l.activities?` <span class="cl-act">${safe(l.activities)}</span>`:''}</span>${l.id?when:''}</li>`;
}
function clCompleted(r,d){
 const how=r.state==='done'?'Entered':r.state==='open'?'Marked not complete':r.date?'From lessons':'';
 const progress=d.source==='library'?`${r.taught} of ${r.lessons.length} lessons taught`:`${r.taught} of ${r.needed} lesson${r.needed===1?'':'s'} taught`;
 return `<td class="cl-done">${r.date?`<strong>${dateFormat(r.date,{day:'numeric',month:'short',year:'numeric'})}</strong>`:'<span class="cl-blank"></span>'}
  <small class="no-print">${how?how+' · ':''}${progress}</small></td>`;
}
function renderChecklist(){
 if(ui.page!=='checklist'||!checklistData)return;
 const d=checklistData,term=d.term,links='<a class="button" href="#subject-planner">Subject Planner</a><a class="button" href="#weekly">Weekly Plan</a>';
 const print='<button type="button" class="button primary" data-cl="print">'+icon('print')+'Print</button>';
 if(!d.code){app.innerHTML=title('ATP Checklists',checklistIntro,links)+'<section class="panel panel-body"><h2>No classes to show yet</h2><p>Subjects you teach appear here once they are on your timetable.</p></section>';return}
 const subject=d.subjects.find(s=>s.code===d.code);
 const chips=[1,2,3,4].map(n=>`<button type="button" data-cl="term" data-value="${n}" aria-pressed="${n===term}">Term ${n} <small>${d.counts[n][0]}/${d.counts[n][1]}</small></button>`).join('')+`<button type="button" data-cl="term" data-value="0" aria-pressed="${term===0}">Whole year</button>`;
 let body='',lastTerm=0,lastTopic=null,number=0;
 for(const r of d.sections){
  if(term===0&&r.term!==lastTerm){body+=`<tr class="cl-term"><th colspan="4">Term ${r.term}</th></tr>`;lastTerm=r.term;lastTopic=null}
  if(d.source==='library'&&r.topic!==lastTopic){body+=`<tr class="cl-topic"><th colspan="4">${safe(r.topic)}</th></tr>`;lastTopic=r.topic;number=0}
  const lessons=r.lessons.map(l=>clLesson(l,d.source==='library'?++number:0)).join('');
  body+=`<tr class="cl-row${r.date?' cl-complete':''}"><td class="cl-section"><strong>${safe(r.title)}</strong>${r.pacing?`<small>${safe(r.pacing)}</small>`:''}</td>
   <td><ul class="cl-lessons">${lessons}</ul></td>${clCompleted(r,d)}
   <td class="cl-note">${r.note?safe(r.note):''}<button type="button" class="button text no-print cl-edit" data-cl="edit" data-key="${safe(r.key)}" aria-label="Edit ${safe(r.title)}">Edit</button></td></tr>`;
 }
 const done=d.sections.filter(r=>r.date).length;
 const source=d.source==='library'?`From the lesson library <strong>${safe(d.title)}</strong>. A section is complete once all its lessons have taken place; lessons marked Not taught or Partly taught count when they are taught later.`
  :d.source==='topics'?'This class has no lesson library, so the list follows your Annual Teaching Plan topics. A topic is complete once lessons linked to it have taken place for its full number of lessons.'
  :'There is no lesson library or Annual Teaching Plan for this class yet.';
 app.innerHTML=title('ATP Checklists',checklistIntro,print+links)+
  `<div class="panel panel-body sp-controls no-print"><label>Class and subject<select class="input" id="cl-subject">${options(d.subjects.map(a=>[a.code,a.group+' · '+a.name]),d.code)}</select></label>
   <div class="chips" role="group" aria-label="Term">${chips}</div></div>
  <p class="hint no-print">${source} Choose <strong>Edit</strong> to change a date or add a note.</p>
  <article class="report cl-report"><header class="cl-head"><div><p>${safe(state.school)}</p><h2>ATP Checklist · ${safe(subject?subject.group+' '+subject.name:d.code)}</h2></div>
   <p>${term?'Term '+term:'Whole year'} · ${done} of ${d.sections.length} section${d.sections.length===1?'':'s'} complete</p></header>
  <table class="cl-table"><colgroup><col class="cl-c1"><col><col class="cl-c3"><col class="cl-c4"></colgroup>
   <thead><tr><th>Section</th><th>Lessons and activities</th><th>Completed</th><th>Notes</th></tr></thead>
   <tbody>${body||'<tr><td colspan="4">Nothing to show for this term.</td></tr>'}</tbody></table></article>`;
}
function editChecklist(key){
 const r=checklistData.sections.find(x=>x.key===key);if(!r)return;
 if(!checklistDialog){checklistDialog=document.createElement('dialog');checklistDialog.id='checklist-editor';document.body.append(checklistDialog)}
 const auto=r.auto?dateFormat(r.auto,fullDate):'not yet: some lessons have still to take place';
 const term=checklistData.terms.find(t=>t.number===r.term)||checklistData.terms[0];
 checklistDialog.innerHTML=`<form method="dialog"><div class="dialog-head"><div><h2>${safe(r.title)}</h2><p>${safe(r.topic||'')}${r.topic?' · ':''}Term ${r.term}</p></div></div>
  <div class="dialog-body"><fieldset class="cl-choice"><legend>Completed</legend>
   <label class="data-check"><input type="radio" name="state" value="auto"${r.state==='auto'?' checked':''}> Use the lesson dates <small>(${safe(auto)})</small></label>
   <label class="data-check"><input type="radio" name="state" value="done"${r.state==='done'?' checked':''}> Completed on <input class="input" type="date" name="date" value="${r.state==='done'?r.date:(r.auto||(checklistData.today>=term.start&&checklistData.today<=term.end?checklistData.today:''))}" min="${state.terms[0].start.slice(0,4)}-01-01" max="${state.terms[0].start.slice(0,4)}-12-31"></label>
   <label class="data-check"><input type="radio" name="state" value="open"${r.state==='open'?' checked':''}> Not complete yet</label></fieldset>
   <label class="cl-note-field">Note<textarea class="input" name="note" maxlength="300" rows="3" placeholder="For example: practical done as a demonstration">${safe(r.note)}</textarea></label>
   <p class="form-error" hidden></p></div>
  <div class="dialog-foot"><button type="button" class="button" value="cancel" data-cl="cancel">Cancel</button><button type="submit" class="button primary">Save</button></div></form>`;
 const form=checklistDialog.querySelector('form'),error=form.querySelector('.form-error');
 form.elements.date.addEventListener('input',()=>{form.querySelector('[value="done"]').checked=true});
 form.querySelector('[data-cl="cancel"]').onclick=()=>checklistDialog.close();
 form.onsubmit=async e=>{e.preventDefault();const submit=form.querySelector('[type="submit"]');submit.disabled=true;error.hidden=true;
  try{await api('/api/change/checklist',{code:checklistData.code,section:r.key,state:form.elements.state.value,date:form.elements.date.value,note:form.elements.note.value});
   checklistDialog.close();notify('ATP Checklist updated. Undo is in History.');await loadChecklist()}
  catch(err){error.textContent=err.message;error.hidden=false}finally{submit.disabled=false}};
 checklistDialog.showModal();
}
app.addEventListener('change',async e=>{if(e.target.id!=='cl-subject')return;subjectPrefs.code=e.target.value;rememberSubject();try{await loadChecklist()}catch(error){notify(error.message)}});
app.addEventListener('click',async e=>{const b=e.target.closest('[data-cl]');if(!b)return;try{
 const a=b.dataset.cl;
 if(a==='term'){subjectPrefs.checklistTerm=Number(b.dataset.value);rememberSubject();return await loadChecklist()}
 if(a==='edit')return editChecklist(b.dataset.key);
 if(a==='print')return window.print();
 if(a==='week'){ui.date=b.dataset.date;ui.month=ui.date.slice(0,7)+'-01';location.hash='weekly'}
}catch(error){notify(error.message)}});
