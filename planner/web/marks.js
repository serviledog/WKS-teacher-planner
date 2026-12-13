// Marks and moderation for Programme of Assessment tasks: the school's moderation workbook inside the planner.
// #marks lists the tasks; #marks/<task id> opens one task with its details, pre-moderation, mark sheet, results,
// post-moderation and letters. Printing and PDF/Excel exports are made by the server (/exports/marks.*).
let marksList=null,marksData=null,marksDraft=null,marksDirty=false;
const marksIntro='Record marks for each formal task, moderate them and prepare letters for learners below the subject minimum.';
const MARK_TABS=[['details','Details'],['pre','Pre-moderation'],['sheet','Mark sheet'],['results','Results'],['post','Post-moderation'],['letters','Letters']];
const MARK_PARTS=[['details','Assessment details'],['pre','Pre-moderation'],['sheet','Mark sheet'],['rank','Rank order'],['diagnostic','Diagnostic analysis'],['post','Post-moderation'],['letters','Letters to parents']];
if(!ui.marksTab)ui.marksTab='details';

function marksPage(){return title('Marks and moderation',marksIntro)+'<p>Loading…</p>'}
function marksHref(id,tab){return '#marks/'+encodeURIComponent(id)+(tab?'/'+tab:'')}
function marksExport(kind,parts,learner){
 const u=new URL('/exports/marks.'+kind,location.href);u.searchParams.set('task',marksData.task.id);
 for(const p of parts||[])u.searchParams.append('part',p);
 if(learner)u.searchParams.set('learner',learner);
 return yearUrl(u.pathname+u.search);
}
function pct(v,d=1){return v===null||v===undefined?'—':(Math.round(v*100*10**d+1e-9)/10**d).toFixed(d)+'%'}

async function loadMarks(){
 const request=sequence,[,id,tab]=(location.hash.slice(1)).split('/');
 if(id){
  if(tab&&MARK_TABS.some(([k])=>k===tab))ui.marksTab=tab;
  const data=await api('/api/marks?task='+encodeURIComponent(decodeURIComponent(id)));
  if(request!==sequence||ui.page!=='marks')return;
  marksData=data;marksDraft=structuredClone(data.record);marksDirty=false;renderMarks();
 }else{
  const data=await api('/api/marks');
  if(request!==sequence||ui.page!=='marks')return;
  marksList=data;marksData=null;renderMarksList();
 }
}

function renderMarksList(){
 const tasks=marksList.tasks;
 if(!tasks.length){app.innerHTML=title('Marks and moderation',marksIntro,'<a class="button" href="#assessments">Programme of Assessment</a>')+
  '<section class="panel panel-body"><h2>No assessment tasks yet</h2><p>Add your formal tasks on the Programme of Assessment page first. Each task then gets its own mark sheet here.</p></section>';return}
 const groups=[1,2,3,4].map(term=>{
  const rows=tasks.filter(t=>t.term===term).map(t=>`<tr><td>${safe(t.group)} · ${safe(t.subject)}</td>
   <td><a class="table-link" href="${marksHref(t.id)}">${safe(t.title)}</a><small>${safe(t.kind)}${t.start?' · '+dateFormat(t.start,{day:'numeric',month:'short'}):''}</small></td>
   <td>${t.started?`${t.completed} of ${t.learners} marked`:(t.learners?'Not started':'<span class="table-warning">No class list</span>')}${t.below?`<small class="table-warning">${t.below} below the minimum</small>`:''}</td>
   <td class="no-print"><a class="button" href="${marksHref(t.id,'sheet')}">Marks</a> <a class="button" href="${marksHref(t.id,'pre')}">Pre-moderation</a></td></tr>`).join('');
  return rows?`<tbody><tr class="programme-term"><th colspan="4">Term ${term}</th></tr>${rows}</tbody>`:'';
 }).join('');
 app.innerHTML=title('Marks and moderation',marksIntro,'<a class="button" href="#assessments">Programme of Assessment</a>')+
  `<section class="panel"><div class="sheet-scroll"><table class="paper-grid programme-table marks-list"><thead><tr><th>Class and subject</th><th>Assessment</th><th>Marks</th><th class="no-print"></th></tr></thead>${groups}</table></div></section>
  <p class="hint">Learners come from the class lists on Learner information. Marks are kept with your planner, are included in backups and can be undone in History.</p>`;
}

function marksHeader(){
 const t=marksData.task,r=marksData.result;
 const tabs=MARK_TABS.map(([k,l])=>`<a class="button${ui.marksTab===k?' primary':''}" href="${marksHref(t.id,k)}" aria-current="${ui.marksTab===k?'page':'false'}">${l}</a>`).join('');
 return title(safe(t.title||'Assessment'),`${safe(r.group)} · ${safe(r.subject)} · Term ${safe(t.term)} · ${safe(t.kind||'Assessment')}${marksData.assessment_date?' · '+safe(marksData.assessment_date):''}`,
  '<a class="button" href="#marks">All tasks</a><a class="button" href="#assessments">Programme of Assessment</a>')+
  `<nav class="chips marks-tabs no-print" aria-label="Marks pages">${tabs}</nav>`;
}

function marksExportPanel(){
 const boxes=MARK_PARTS.map(([k,l])=>`<label class="check"><input type="checkbox" name="mk-part" value="${k}" checked> ${l}</label>`).join('');
 return `<details class="panel marks-export no-print"><summary class="panel-title"><h2>${icon('print')}Print or export</h2></summary><div class="panel-body">
  <p class="hint">Choose the parts, then print them, save a PDF or download an Excel workbook. Each part starts on a new page.</p>
  <div class="marks-parts">${boxes}</div>
  <div class="actions"><button type="button" class="button" data-mk="export" data-kind="html">${icon('print')}Print</button>
  <button type="button" class="button" data-mk="export" data-kind="pdf">Save as PDF</button>
  <button type="button" class="button" data-mk="export" data-kind="xlsx">Excel workbook</button></div></div></details>`;
}

function renderMarks(){
 if(ui.page!=='marks'||!marksData)return;
 const body={details:marksDetails,pre:marksPre,sheet:marksSheet,results:marksResults,post:marksPost,letters:marksLetters}[ui.marksTab]||marksDetails;
 app.innerHTML=marksHeader()+body()+marksExportPanel();
 if(ui.marksTab==='sheet')marksRecalc();
}

function sectionRows(){
 return marksDraft.sections.map((s,i)=>`<tr><th scope="row">S${i+1}</th><td><input class="input" maxlength="60" data-mk-sec="name" data-i="${i}" value="${safe(s.name)}" placeholder="Section ${i+1}"></td>
  <td><input class="input compact" inputmode="decimal" data-mk-sec="max" data-i="${i}" value="${safe(s.max)}"></td>
  <td>${marksDraft.sections.length>1?`<button type="button" class="button text" data-mk="remove-section" data-i="${i}">Remove</button>`:''}</td></tr>`).join('');
}
function marksDetails(){
 const d=marksDraft,t=marksData.task,r=marksData.result,total=d.sections.reduce((a,s)=>a+Number(s.max||0),0);
 const warn=t.marks&&total&&Number(t.marks)!==total?`<p class="table-warning">The sections add up to ${total}, but the Programme of Assessment gives ${safe(t.marks)} marks.</p>`:'';
 const everyone=r.everyone;
 const learners=everyone.length?everyone.map(x=>`<label class="check"><input type="checkbox" data-mk-excl="${safe(x.key)}"${x.excluded?' checked':''}> ${safe(x.surname)}, ${safe(x.name)}</label>`).join(''):'<p>No learners yet. Add the class list on <a href="#learners">Learner information</a>.</p>';
 return panel('Sections and maxima',`<table class="paper-grid marks-sections"><thead><tr><th>No.</th><th>Section name (optional)</th><th>Maximum</th><th></th></tr></thead><tbody>${sectionRows()}</tbody>
   <tfoot><tr><th></th><th>Total</th><th>${total}</th><th>${d.sections.length<10?'<button type="button" class="button text" data-mk="add-section">Add section</button>':''}</th></tr></tfoot></table>${warn}`)+
  panel('People and minimum',`<div class="form-grid marks-people">
   <label>Educator<input class="input" maxlength="500" data-mk-f="educator" value="${safe(d.educator)}"></label>
   <label>Moderator<input class="input" maxlength="100" data-mk-f="moderator" value="${safe(d.moderator)}"></label>
   <label>DH moderator<input class="input" maxlength="100" data-mk-f="dh_moderator" value="${safe(d.dh_moderator)}"></label>
   <label>Subject minimum (%)<input class="input compact" inputmode="decimal" data-mk-f="minimum" value="${safe(d.minimum)}"></label></div>
   <p class="hint">The names come from <a href="#settings/educators">Settings → Educators and moderators</a> for every ${safe(r.subject)} task. Type other names here to change them for this task only; clear a box to use the subject's name again.</p>
   <label class="check"><input type="checkbox" id="mk-min-all"> Use this minimum for every ${safe(r.subject)} task of ${safe(r.group)}</label>
   <p class="hint">CAPS promotion levels: Home Language 50%, First Additional Language 40%, Mathematics 40%, other subjects 40%.</p>`)+
  panel('Learners who do not take this subject',`<p class="hint">Tick learners to leave off this mark sheet, for example learners who take the other First Additional Language.</p><div class="marks-learners">${learners}</div>`)+
  `<div class="actions no-print"><button type="button" class="button primary" data-mk="save-details">Save details</button><span class="hint" id="mk-status"></span></div>`;
}

function marksPre(){
 const pre=marksDraft.pre;let n=0;
 const rows=marksData.pre_groups.map(([g,qs])=>`<tr class="mp-grouprow"><th colspan="5">${safe(g)}</th></tr>`+qs.map(q=>{const i=n++;
  const radios=['yes','no','na'].map(v=>`<td class="marks-radio"><input type="radio" name="pre-${i}" value="${v}" aria-label="${v==='na'?'Not applicable':v}"${pre.answers[i]===v?' checked':''}></td>`).join('');
  return `<tr><td>${safe(q)}</td>${radios}<td><input class="input" maxlength="300" data-mk-pre-c="${i}" value="${safe(pre.comments[i])}"></td></tr>`}).join('')).join('');
 return `<div class="actions no-print"><a class="button primary" target="_blank" rel="noopener" href="${marksExport('html',['pre'])}">${icon('print')}Print pre-moderation form</a></div>`+
  panel('Pre-moderation tool',`<table class="paper-grid marks-check"><thead><tr><th>Criterion</th><th>Yes</th><th>No</th><th>N/A</th><th>Comment</th></tr></thead><tbody>${rows}</tbody></table>
   <label class="marks-wide">Overall comments / required amendments<textarea class="input" rows="5" maxlength="3000" id="mk-pre-overall">${safe(pre.overall)}</textarea></label>`)+
  `<div class="actions no-print"><button type="button" class="button primary" data-mk="save-pre">Save pre-moderation</button><span class="hint" id="mk-status"></span></div>`;
}

function marksSheet(){
 const d=marksDraft,r=marksData.result,secs=d.sections;
 if(!r.learners.length)return panel('Mark sheet','<p>No learners on this mark sheet. Add the class list on <a href="#learners">Learner information</a>, or untick learners on Details.</p>');
 const head=secs.map((s,i)=>`<th title="${safe(s.name)}">S${i+1}<small>${safe(s.max)}</small></th>`).join('');
 const rows=r.learners.map((x,row)=>{const v=d.marks[x.key]||[];
  return `<tr data-key="${safe(x.key)}"><td>${x.no}</td><td>${safe(x.surname.toUpperCase())}</td><td>${safe(x.name)}</td>`+
   secs.map((s,i)=>`<td><input class="input mark-cell" aria-label="${safe(x.name)} ${safe(x.surname)} section ${i+1}" data-row="${row}" data-col="${i}" value="${safe(v[i]??'')}" inputmode="decimal" maxlength="6"></td>`).join('')+
   `<td class="num mk-total"></td><td class="num mk-pct"></td><td class="mk-note"></td></tr>`}).join('');
 return panel('Mark sheet',`<p class="hint">Type or paste marks (from Excel too). Use the arrow keys to move. Type <strong>AB</strong> for a learner who was absent with a valid reason; enter 0 for a genuine zero. Marks below the subject minimum for a section are shaded.</p>
  <div class="sheet-scroll"><table class="paper-grid marks-grid" id="marks-grid"><thead><tr><th>No.</th><th>Surname</th><th>Preferred name</th>${head}<th>Total<small>${secs.reduce((a,s)=>a+Number(s.max),0)}</small></th><th>%</th><th>Notes</th></tr></thead><tbody>${rows}</tbody></table></div>`)+
  `<div class="actions no-print"><button type="button" class="button primary" data-mk="save-marks">Save marks</button><span class="hint" id="mk-status">${marksDirty?'Unsaved changes':''}</span>
  <a class="button" target="_blank" rel="noopener" href="${marksExport('html',['sheet'])}">${icon('print')}Print mark sheet</a></div>`;
}

function markValue(raw,max){
 const s=String(raw??'').trim();if(!s)return {empty:true};
 if(s.toUpperCase()==='AB')return {absent:true};
 const n=Number(s.replace(',','.'));
 if(!Number.isFinite(n)||n<0||n>max||Math.round(n*2)!==n*2)return {bad:true};
 return {n};
}
function marksRecalc(){
 const grid=document.querySelector('#marks-grid');if(!grid)return;
 const secs=marksDraft.sections,total=secs.reduce((a,s)=>a+Number(s.max),0),min=Number(marksDraft.minimum)/100;
 for(const tr of grid.tBodies[0].rows){
  let sum=0,count=0,absent=false,bad=false;
  for(const input of tr.querySelectorAll('.mark-cell')){const s=secs[+input.dataset.col],v=markValue(input.value,Number(s.max));
   input.classList.toggle('mark-bad',!!v.bad);input.classList.toggle('mark-low',v.n!==undefined&&v.n<Number(s.max)*min);
   if(v.absent)absent=true;else if(v.bad)bad=true;else if(v.n!==undefined){sum+=v.n;count++}}
  const done=!absent&&!bad&&count===secs.length;
  tr.querySelector('.mk-total').textContent=done?String(Math.round(sum*2)/2):'';
  tr.querySelector('.mk-pct').textContent=done&&total?pct(sum/total):'';
  tr.querySelector('.mk-note').textContent=bad?'Check marks / section limits':absent?'Absent':count&&count<secs.length?'Complete all sections':done&&sum/total<min?'Below minimum':'';
  tr.classList.toggle('mark-below',done&&sum/total<min);
 }
}

function marksResults(){
 const r=marksData.result,s=r.stats;
 if(marksDirty)return panel('Results','<p>Save the marks first to see the results.</p>');
 const ranks=r.ranked.map(x=>`<tr class="${x.below?'mark-below':''}"><td>${x.rank}</td><td>${safe(x.surname.toUpperCase())}</td><td>${safe(x.name)}</td><td class="num">${x.total}</td><td class="num">${pct(x.fraction)}</td><td>${x.level} ${safe(x.descriptor)}${x.below?' (below min.)':''}</td></tr>`).join('');
 const secs=r.sections.map(x=>`<tr class="${x.weak?'mark-below':''}"><td>${safe(x.name)}</td><td class="num">${x.max}</td><td class="num">${pct(x.average)}</td></tr>`).join('');
 const levels=s.bands.map((c,i)=>`<tr><td>${7-i}</td><td>${['Outstanding','Meritorious','Substantial','Adequate','Moderate','Elementary','Not achieved'][i]}</td><td>${['80-100','70-79','60-69','50-59','40-49','30-39','0-29'][i]}%</td><td class="num">${c}</td></tr>`).join('');
 const stat=(l,v)=>`<div><span>${l}</span><strong>${v}</strong></div>`;
 return `<section class="panel"><div class="panel-body marks-stats">${stat('Completed',s.completed+' of '+s.learners)}${stat('Met minimum',s.met??'—')}${stat('Below minimum',s.below)}${stat('Absent',s.absent)}${stat('Mean',pct(s.mean))}${stat('Median',pct(s.median))}${stat('Pass rate',pct(s.pass_rate,0))}</div></section>
  <div class="marks-two">${panel('Rank order',ranks?`<table class="paper-grid"><thead><tr><th>No.</th><th>Surname</th><th>Preferred name</th><th>Mark</th><th>%</th><th>CAPS level</th></tr></thead><tbody>${ranks}</tbody></table>`:'<p>No completed results yet.</p>')}
  <div>${panel('Section performance',`<table class="paper-grid"><thead><tr><th>Section</th><th>Maximum</th><th>Average</th></tr></thead><tbody>${secs}</tbody></table>`)}
  ${panel('CAPS levels',`<table class="paper-grid"><thead><tr><th>Level</th><th>Descriptor</th><th>Range</th><th>Learners</th></tr></thead><tbody>${levels}</tbody></table>`)}</div></div>
  ${panel('Diagnostic comment',r.diagnostic.split('\n\n').map(p=>'<p>'+safe(p)+'</p>').join(''))}
  ${r.remediation?panel('Remediation and extension',r.remediation.split('\n\n').map(p=>'<p>'+safe(p)+'</p>').join('')):''}
  <div class="actions no-print"><a class="button" target="_blank" rel="noopener" href="${marksExport('html',['rank','diagnostic'])}">${icon('print')}Print rank order and diagnostic analysis</a></div>`;
}

function marksPost(){
 const r=marksData.result,post=marksDraft.post;
 const sample=r.sample.map(x=>`<tr><td>${safe(x.surname.toUpperCase())}, ${safe(x.name)}</td><td class="num">${x.total} / ${r.stats.total}</td>
  <td><input class="input compact" inputmode="decimal" data-mk-mod="${safe(x.key)}" value="${safe(post.moderated[x.key]??'')}"></td>
  <td><input class="input" maxlength="300" data-mk-note="${safe(x.key)}" value="${safe(post.notes[x.key]||'')}"></td></tr>`).join('');
 const crit=marksData.post_questions.map((q,i)=>`<tr><td>${safe(q)}</td>${['yes','no'].map(v=>`<td class="marks-radio"><input type="radio" name="post-${i}" value="${v}" aria-label="${v}"${post.answers[i]===v?' checked':''}></td>`).join('')}
  <td><input class="input" maxlength="300" data-mk-post-c="${i}" value="${safe(post.comments[i])}"></td></tr>`).join('');
 return panel('Sample for moderation',sample?`<p class="hint">Four scripts spread across the rank order: the top, about one third and two thirds of the way down, and the bottom. Enter the moderated total where it differs, with a reason.</p>
   <table class="paper-grid"><thead><tr><th>Learner</th><th>Original</th><th>Moderated total</th><th>Comment</th></tr></thead><tbody>${sample}</tbody></table>`:'<p>Save completed marks first; the sample is chosen from them.</p>')+
  panel('Moderation criteria',`<table class="paper-grid marks-check"><thead><tr><th>Criterion</th><th>Yes</th><th>No</th><th>Comment</th></tr></thead><tbody>${crit}</tbody></table>`)+
  panel('Recommendations',`<label class="marks-wide">For learner support<textarea class="input" rows="4" maxlength="3000" id="mk-post-support">${safe(post.learner_support)}</textarea></label>
   <label class="marks-wide">For the educator / department<textarea class="input" rows="4" maxlength="3000" id="mk-post-educator">${safe(post.educator)}</textarea></label>`)+
  `<div class="actions no-print"><button type="button" class="button primary" data-mk="save-post">Save post-moderation</button><span class="hint" id="mk-status"></span>
  <a class="button" target="_blank" rel="noopener" href="${marksExport('html',['post'])}">${icon('print')}Print post-moderation</a></div>`;
}

function marksLetters(){
 const r=marksData.result,set=marksData.settings,d=marksDraft;
 const list=r.letters.map(x=>`<tr><td>${safe(x.surname.toUpperCase())}, ${safe(x.name)}</td><td class="num">${pct(x.fraction)}</td>
  <td class="no-print"><a class="button" target="_blank" rel="noopener" href="${marksExport('html',['letters'],x.key)}">${icon('print')}Print</a>
  <button type="button" class="button" data-mk="letter-pdf" data-key="${safe(x.key)}">PDF</button></td></tr>`).join('');
 return panel('Learners below the subject minimum',list?`<table class="paper-grid"><thead><tr><th>Learner</th><th>Result</th><th class="no-print"></th></tr></thead><tbody>${list}</tbody></table>
   <div class="actions"><a class="button primary" target="_blank" rel="noopener" href="${marksExport('html',['letters'])}">${icon('print')}Print all letters</a>
   <button type="button" class="button" data-mk="export-one" data-kind="pdf" data-part="letters">All letters as PDF</button>
   <button type="button" class="button" data-mk="export-one" data-kind="xlsx" data-part="letters">All letters in Excel</button></div>`
   :(marksDirty?'<p>Save the marks first.</p>':'<p>No learner is below the subject minimum, so no letters are needed.</p>'))+
  panel('Letter details',`<div class="form-grid marks-people">
   <label>Letter date<input class="input compact" type="date" data-mk-f="letter_date" value="${safe(d.letter_date)}"></label>
   <label>Principal<input class="input" maxlength="100" id="mk-principal" value="${safe(set.principal)}"></label>
   <label>School phone<input class="input" maxlength="40" id="mk-phone" value="${safe(set.phone)}"></label>
   <label>School e-mail<input class="input" maxlength="120" id="mk-email" value="${safe(set.email)}"></label></div>
   <p class="hint">Leave the letter date empty to use the day the letters are printed. The principal, phone and e-mail are used on every letter.</p>`)+
  `<div class="actions no-print"><button type="button" class="button primary" data-mk="save-letters">Save letter details</button><span class="hint" id="mk-status"></span></div>`;
}

function readDraftFields(){
 for(const el of app.querySelectorAll('[data-mk-f]')){const k=el.dataset.mkF;marksDraft[k]=k==='minimum'?Number(String(el.value).replace(',','.')):el.value.trim()}
 for(const el of app.querySelectorAll('[data-mk-sec]')){const s=marksDraft.sections[+el.dataset.i];s[el.dataset.mkSec]=el.dataset.mkSec==='max'?el.value.replace(',','.'):el.value}
}
function readGrid(){
 const out={};
 for(const tr of document.querySelectorAll('#marks-grid tbody tr')){const vals=[...tr.querySelectorAll('.mark-cell')].map(i=>i.value.trim());
  out[tr.dataset.key]=vals.map(v=>v===''?null:v.toUpperCase()==='AB'?'AB':Number(v.replace(',','.')))}
 return out;
}
async function saveMarks(change,message){
 const status=document.querySelector('#mk-status');if(status)status.textContent='Saving…';
 try{await api('/api/change/marks',{task:marksData.task.id,...change});marksDirty=false;notify(message+' Undo is in History.');await loadMarks()}
 catch(e){if(status)status.textContent='';notify(e.message)}
}
async function marksDownload(kind,parts,learner){
 if(kind==='html'){window.open(marksExport('html',parts,learner),'_blank','noopener');return}
 notify(kind==='pdf'?'Making the PDF…':'Making the workbook…');
 try{const response=await fetch(marksExport(kind,parts,learner));
  if(!response.ok){let msg='The file could not be made.';try{msg=(await response.json()).error||msg}catch{}throw new Error(msg)}
  const name=(response.headers.get('Content-Disposition')||'').match(/filename="([^"]+)"/)?.[1]||'Marks.'+kind;
  const link=document.createElement('a');link.href=URL.createObjectURL(await response.blob());link.download=name;document.body.append(link);link.click();
  setTimeout(()=>{URL.revokeObjectURL(link.href);link.remove()},2000);notify('Saved '+name+' to your Downloads folder.')}
 catch(e){notify(e.message)}
}

app.addEventListener('click',async e=>{
 if(ui.page!=='marks')return;
 const b=e.target.closest('[data-mk]');if(!b)return;
 const a=b.dataset.mk;
 if(a==='add-section'){readDraftFields();marksDraft.sections.push({name:'',max:10});renderMarks();return}
 if(a==='remove-section'){readDraftFields();marksDraft.sections.splice(+b.dataset.i,1);renderMarks();return}
 if(a==='save-details'){readDraftFields();
  const excluded=[...app.querySelectorAll('[data-mk-excl]:checked')].map(x=>x.dataset.mkExcl);
  const change={sections:marksDraft.sections.map(s=>({name:s.name,max:Number(s.max)})),educator:marksDraft.educator,moderator:marksDraft.moderator,
   dh_moderator:marksDraft.dh_moderator,minimum:marksDraft.minimum,excluded};
  if(document.querySelector('#mk-min-all')?.checked){try{await api('/api/change/marks',{settings:true,minimums:{...marksData.settings.minimums,[marksData.task.code]:marksDraft.minimum}})}catch(err){notify(err.message);return}}
  return saveMarks(change,'Details saved.')}
 if(a==='save-pre'){const n=marksDraft.pre.answers.length;
  const answers=[...Array(n)].map((_,i)=>app.querySelector(`input[name="pre-${i}"]:checked`)?.value||'');
  const comments=[...Array(n)].map((_,i)=>app.querySelector(`[data-mk-pre-c="${i}"]`).value);
  return saveMarks({pre:{answers,comments,overall:app.querySelector('#mk-pre-overall').value}},'Pre-moderation saved.')}
 if(a==='save-marks')return saveMarks({marks:readGrid()},'Marks saved.');
 if(a==='save-post'){const n=marksDraft.post.answers.length,moderated={},notes={};
  for(const el of app.querySelectorAll('[data-mk-mod]'))if(el.value.trim())moderated[el.dataset.mkMod]=el.value.trim();
  for(const el of app.querySelectorAll('[data-mk-note]'))if(el.value.trim())notes[el.dataset.mkNote]=el.value.trim();
  const answers=[...Array(n)].map((_,i)=>app.querySelector(`input[name="post-${i}"]:checked`)?.value||'');
  const comments=[...Array(n)].map((_,i)=>app.querySelector(`[data-mk-post-c="${i}"]`).value);
  return saveMarks({post:{moderated,notes,answers,comments,learner_support:app.querySelector('#mk-post-support').value,educator:app.querySelector('#mk-post-educator').value}},'Post-moderation saved.')}
 if(a==='save-letters'){readDraftFields();
  try{await api('/api/change/marks',{settings:true,principal:app.querySelector('#mk-principal').value,phone:app.querySelector('#mk-phone').value,email:app.querySelector('#mk-email').value})}catch(err){notify(err.message);return}
  return saveMarks({letter_date:marksDraft.letter_date},'Letter details saved.')}
 if(a==='export'){const parts=[...app.querySelectorAll('[name="mk-part"]:checked')].map(x=>x.value);
  if(!parts.length){notify('Tick at least one part.');return}
  if(marksDirty&&!confirm('You have unsaved marks. Export what is saved?'))return;
  return marksDownload(b.dataset.kind,parts)}
 if(a==='export-one')return marksDownload(b.dataset.kind,[b.dataset.part]);
 if(a==='letter-pdf')return marksDownload('pdf',['letters'],b.dataset.key);
});
app.addEventListener('input',e=>{
 if(ui.page!=='marks')return;
 if(e.target.matches('.mark-cell')){marksDirty=true;const s=document.querySelector('#mk-status');if(s)s.textContent='Unsaved changes';marksRecalc()}
});
app.addEventListener('keydown',e=>{
 const el=e.target;if(ui.page!=='marks'||!el.matches('.mark-cell')||e.altKey||e.ctrlKey||e.metaKey)return;
 const move={ArrowLeft:[0,-1],ArrowRight:[0,1],ArrowDown:[1,0],ArrowUp:[-1,0],Enter:[1,0]}[e.key];if(!move)return;
 if((e.key==='ArrowLeft'&&el.selectionStart>0)||(e.key==='ArrowRight'&&el.selectionEnd<el.value.length))return;
 const next=document.querySelector(`#marks-grid [data-row="${+el.dataset.row+move[0]}"][data-col="${+el.dataset.col+move[1]}"]`);
 if(next){e.preventDefault();next.focus();next.select()}
});
app.addEventListener('paste',e=>{
 const el=e.target;if(ui.page!=='marks'||!el.matches('.mark-cell'))return;
 const text=e.clipboardData.getData('text/plain').replace(/\r\n?/g,'\n').replace(/\n$/,'');if(!/[\t\n]/.test(text))return;
 e.preventDefault();const r0=+el.dataset.row,c0=+el.dataset.col;
 text.split('\n').forEach((line,i)=>line.split('\t').forEach((v,j)=>{const cell=document.querySelector(`#marks-grid [data-row="${r0+i}"][data-col="${c0+j}"]`);if(cell)cell.value=v.trim()}));
 marksDirty=true;marksRecalc();const s=document.querySelector('#mk-status');if(s)s.textContent='Unsaved changes';
});
window.addEventListener('beforeunload',e=>{if(ui.page==='marks'&&marksDirty){e.preventDefault();e.returnValue=''}});
