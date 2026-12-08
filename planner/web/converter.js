// Settings → File converter: PDF and Word documents to text, packed with prompts for an AI chat.
let convertData=null;
function convertPage(d){
 const files=d.files,missing=!d.available;
 const pages=f=>f.pages+' '+(f.type==='pdf'?(f.pages===1?'page':'pages'):(f.pages===1?'part':'parts'));
 const empty=f=>f.empty.length?`<span class="convert-warn">${f.empty.length===f.pages?'No text found: this looks like a scanned document. Ask the school office for a text PDF or Word copy.':(f.empty.length===1?'Page ':'Pages ')+safe(f.empty.join(', '))+(f.empty.length===1?' has':' have')+' no text'+(f.type==='pdf'?' (probably scanned)':'')+'. Check '+(f.empty.length===1?'it':'them')+' in the original.'}</span>`:'';
 return title('File converter','Turn CAPS documents, ATPs and textbooks into text an AI chat can read, with ready-made prompts for Annual Teaching Plans and lesson libraries.','<a class="button" href="#settings/libraries">Lesson libraries</a>')+
 (missing?'<p class="sp-notice">This copy of the planner cannot read PDF files. Install the latest version of the planner. Word files still work.</p>':'')+
 `<section class="panel panel-body lib-card"><h2>1. Convert documents</h2><p>Choose PDF or Word (.docx) files. Scanned pages have no text and are listed for you to check. The converted text is kept on this computer.</p><label>Documents<input class="input" type="file" id="convert-file" multiple accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"></label><div id="convert-status" aria-live="polite"></div></section>`+
 `<section class="panel panel-body lib-card"><h2>2. Choose the documents for the chat</h2>${files.length?files.map(f=>`<div class="lib-row"><label class="convert-pick"><input type="checkbox" data-convert-pick value="${safe(f.id)}" checked><span><strong>${safe(f.title)}</strong><small>${safe(f.file)} · ${pages(f)} · converted ${safe(f.converted.slice(0,10))}${empty(f)}</small></span></label><button class="button" data-convert="remove" data-id="${safe(f.id)}" data-title="${safe(f.title)}">Remove</button></div>`).join(''):'<p class="hint">No converted documents yet.</p>'}</section>`+
 `<section class="panel panel-body lib-card"><h2>3. Download the ZIP for an AI chat</h2><p>The ZIP holds the converted text, prompts for an Annual Teaching Plan, a lesson library and an assessment programme, the import templates and a library checker.</p><label>Subject the prompts are for<select class="input" id="convert-subject"><option value="">I will name the subject in the chat</option>${d.subjects.map(s=>`<option value="${safe(s.code)}">${safe(s.name)}</option>`).join('')}</select></label><div class="actions"><button class="button primary" data-convert="download"${files.length?'':' disabled'}>Download ZIP for an AI chat</button></div>`+
 `<ol class="hint"><li>Open a new chat in an AI assistant that can work with files, and attach the ZIP.</li><li>Open the prompt you need from the ZIP, copy all of it into the chat and send it.</li><li>Import what the chat makes: Annual Teaching Plans and Assessments under Import/Export, lesson libraries under Settings → Lesson libraries. You always see a preview first.</li></ol></section>`}
async function loadConverter(){const request=sequence,data=await api('/api/conversions');if(request!==sequence)return;convertData=data;showSettings('convert',convertPage(data))}
app.addEventListener('change',async e=>{if(e.target.id!=='convert-file')return;const status=document.querySelector('#convert-status'),files=[...e.target.files],done=[],failed=[];
 for(const [i,file] of files.entries()){
  status.textContent='Converting '+file.name+(files.length>1?' ('+(i+1)+' of '+files.length+')':'')+'…';
  try{if(file.size>150e6)throw Error('the file is larger than 150 MB.');const r=await api('/api/change/convert',{name:file.name,data:await fileBase64(file)});done.push(r)}
  catch(error){failed.push(file.name+': '+error.message)}}
 await loadConverter();
 const area=document.querySelector('#convert-status');
 if(area)area.innerHTML=(done.length?'<p>'+done.length+' document'+(done.length===1?'':'s')+' converted.</p>':'')+failed.map(f=>'<p class="sp-notice">'+safe(f)+'</p>').join('')});
app.addEventListener('click',async e=>{const b=e.target.closest('[data-convert]');if(!b)return;try{
 if(b.dataset.convert==='remove'){if(!confirm('Remove “'+b.dataset.title+'” from the converter? The original file on your computer is not touched.'))return;await api('/api/change/convert-remove',{id:b.dataset.id});await loadConverter();notify('Converted document removed.')}
 if(b.dataset.convert==='download'){const ids=[...document.querySelectorAll('[data-convert-pick]:checked')].map(x=>x.value);if(!ids.length)throw Error('Tick at least one document.');
  const params=new URLSearchParams();ids.forEach(id=>params.append('id',id));params.set('code',document.querySelector('#convert-subject').value);
  const link=document.createElement('a');link.href='/exports/conversions.zip?'+params;link.download='For an AI chat.zip';document.body.append(link);link.click();link.remove()}
}catch(error){notify(error.message)}});
