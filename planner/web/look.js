// "School timetable" look: soft subject tiles with a coloured edge, navy headings and the school header on printed pages.
// The flat look is the planner's original one. Printing can use either design, whatever the look on screen.
function lookName(){return theme.look==='flat'?'flat':'school'}
function shortSubject(item){
 const n=String(item.label||item.name||'').replace(/^Life Skills:\s*/,'');
 const map=[[/^Mathematics$/i,'Maths'],[/^English\s*·?\s*Home Language$/i,'English HL'],[/^English\s*·?\s*First Additional Language$/i,'English FAL'],
  [/^Afrikaans\s*·?\s*First Additional Language$/i,'Afrikaans FAL'],[/^Natural Sciences and Technology$/i,'NST'],[/^Economic and Management Sciences$/i,'EMS'],
  [/^Personal and Social Well-being$/i,'PSW'],[/^Physical Education$/i,'PE'],[/^Life Orientation$/i,'Life Orientation']];
 for(const [re,short] of map)if(re.test(n))return short;
 return n.replace(/\s*·\s*Home Language$/,' HL').replace(/\s*·\s*First Additional Language$/,' FAL');
}
const ttBand=name=>/break|lunch/i.test(name);
const ttBandLabel=name=>/lunch/i.test(name)?'LUNCH':'BREAK';
const ttMinutes=t=>Number(t.slice(0,2))*60+Number(t.slice(3,5));
const ttHours=n=>{const whole=Math.floor(n),half=n-whole>=.5;return (whole||!half?String(whole):'')+(half?'½':'')};
function ttTile(item,view,showTime,half){
 const time=showTime?`${item.start}–${item.end}`:'';
 if(item.kind==='lesson'){
  const coloured=useColours(view.startsWith('class')?'class':view);
  const sub=[view==='teacher'?item.group:'',time].filter(Boolean).join(' · ');
  const who=view.startsWith('class')&&item.educators?.length?educatorLine(item.educators):'';
  return `<div class="tt-tile${half?' tt-half':''}${coloured?' tt-coloured':''}" data-colour="${coloured?safe(subjectColour(item.code)):''}" title="${safe(item.name+(who?' · '+who:''))}"><b>${safe(shortSubject(item))}</b>${who?`<small class="tt-educator">${safe(who)}</small>`:''}${sub?`<small>${safe(sub)}</small>`:''}</div>`}
 if(item.kind==='open')return `<div class="tt-free${half?' tt-half':''}"><b>Free</b>${time?`<small>${time}</small>`:''}</div>`;
 return `<div class="tt-tile tt-grey${half?' tt-half':''}"><b>${safe(item.name.replace(/\s*\(Hall\)$/,''))}</b>${time?`<small>${time}</small>`:''}</div>`}
/* Merge neighbouring free half-hours so a free lesson shows once. */
function ttMergeOpen(items){const out=[];for(const it of items){const last=out.at(-1);if(it.kind==='open'&&last?.kind==='open'&&last.slot+last.blocks===it.slot)out[out.length-1]={...last,blocks:last.blocks+it.blocks,end:it.end};else out.push({...it})}return out}
function schoolGrid(rotation,view){
 const bells=state.form_bells,pattern=state.patterns[rotation][view],main=bells[0];
 const tracks=[];for(const b of main)for(let i=0;i<b.span;i++)tracks.push(b.fixed?'minmax(0,1.5fr)':'minmax(0,1fr)');
 const first=main[0].slot,area=(row,slot,span)=>`${row} / ${slot-first+2} / span 1 / span ${span}`,col=(slot,span)=>`${slot-first+2} / span 1 / span ${span}`;
 const head=`<div class="tt-h tt-h-day" data-grid-area="1 / 1 / span 1 / span 1">Day<small>${safe(state.register_time?'Register '+state.register_time:'')}</small></div>`+
  main.map(b=>`<div class="tt-h" data-grid-area="${area(1,b.slot,b.span)}">${safe(b.fixed&&/break/i.test(b.label)?'Break':b.label)}<small>${safe(b.time)}</small></div>`).join('');
 const rows=pattern.map((day,index)=>{
  const row=index+2,headers=bells[index===4?1:0],items=ttMergeOpen(day),cells=[];
  const regular=item=>main.some(b=>b.slot===item.slot&&b.span===item.blocks&&b.time===`${item.start}–${item.end}`);
  for(const h of headers){
   const inside=items.filter(it=>it.slot>=h.slot&&it.slot<h.slot+h.span);
   const covering=items.find(it=>it.slot<h.slot&&it.slot+it.blocks>h.slot);
   if(covering)continue;
   if(!inside.length){cells.push(`<div class="tt-c tt-c-band" data-grid-area="${area(row,h.slot,h.span)}">${h.fixed?(ttBand(h.label)?`<span>${ttBandLabel(h.label)}</span>`:`<div class="tt-tile tt-grey tt-home"><b>${/closed/i.test(h.label)?'Home time':safe(h.label)}</b></div>`):''}</div>`);continue}
   const one=inside.length===1&&inside[0].slot===h.slot&&inside[0].blocks>=h.span?inside[0]:null;
   if(one){const span=Math.max(one.blocks,h.span);
    cells.push(one.kind==='fixed'&&ttBand(one.name)?`<div class="tt-c tt-c-band" data-grid-area="${area(row,one.slot,span)}"><span>${ttBandLabel(one.name)}</span>${regular(one)?'':`<small>${one.start}–${one.end}</small>`}</div>`
     :`<div class="tt-c" data-grid-area="${area(row,one.slot,span)}">${ttTile(one,view,!regular(one)||index===4&&one.kind!=='open')}</div>`);continue}
   cells.push(`<div class="tt-c tt-stack" data-grid-area="${area(row,h.slot,h.span)}">${inside.map(it=>it.kind==='fixed'&&ttBand(it.name)?`<div class="tt-free tt-half"><b>${ttBandLabel(it.name)}</b><small>${it.start}–${it.end}</small></div>`:ttTile(it,view,true,true)).join('')}</div>`);
  }
  return `<div class="tt-day" data-grid-area="${row} / 1 / span 1 / span 1">${safe(schoolDays[index])}</div>`+cells.join('');
 }).join('');
 return `<div class="tt-grid" data-grid-columns="minmax(112px,.9fr) ${tracks.join(' ')}" role="table" aria-label="Timetable Week ${rotation}">${head}${rows}</div>`}
function ttLegend(rotation,view){
 if(view!=='teacher')return '';
 const counts=new Map();let teaching=0,free=0;const main=state.form_bells;
 state.patterns[rotation][view].forEach((day,index)=>{for(const it of day){const periods=it.blocks/2;
  if(it.kind==='lesson'){counts.set(it.code,(counts.get(it.code)||0)+periods);teaching+=periods}
  else if(it.kind==='open'&&main[index===4?1:0].some(b=>!b.fixed&&it.slot>=b.slot&&it.slot<b.slot+b.span))free+=periods}});
 const key=[...counts].sort((a,b)=>b[1]-a[1]).map(([code,n])=>{const item=state.subjects.find(s=>s.code===code)||{code,name:code};
  return `<span><i class="tt-key" data-colour="${safe(subjectColour(code))}"></i>${safe(shortSubject(item))}${item.group?' '+safe(item.group):''} <b>${ttHours(n)}</b></span>`}).join('');
 return `<div class="tt-legend"><div class="tt-legend-key">${key}</div><div><b>Teaching:</b> ${ttHours(teaching)} periods <b class="tt-gap">Free:</b> ${ttHours(free)} periods</div></div>`}
function schoolGrades(){const grades=[...new Set(myActivities().filter(a=>a.teaches!==false&&a.group).map(a=>String(a.group).match(/^(?:Grade\s*)?(R|\d+)/i)?.[1]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
 return grades.length?(grades.length===1?'Grade ':'Grades ')+grades.slice(0,-1).join(', ')+(grades.length>1?' and ':'')+grades.at(-1):''}
function schoolHeader(kicker,big,sub){
 return `<header class="school-head">${badgeSrc() ? `<img src="${badgeSrc()}" alt="">` : ""}<div class="school-head-name"><strong>${safe(state.school)}</strong><span>${safe(sub)}</span></div>
  <div class="school-head-right"><small>${safe(kicker)}</small><strong>${safe(big)}</strong></div></header>`}
function schoolTimetableSheets(rotations,view){
 const label=view==='teacher'?'My teaching timetable':view.startsWith('class:')?'Class timetable':'Class timetable';
 const who=view==='teacher'?[schoolGrades(),state.teacher].filter(Boolean).join(' · '):view.startsWith('class:')?'Grade '+view.slice(6):(state.class_group?'Grade '+state.class_group:'');
 return rotations.map(r=>`<section class="paper-cycle school-sheet">${schoolHeader(label.toUpperCase()+' · '+state.year,'Week '+r,who)}${ttLegend(r,view)}${schoolGrid(r,view)}</section>`).join('')}
/* Grid placement and font fitting are applied after each redraw (the page's security policy blocks style attributes). */
/* Shrink a tile's text until it fits. A narrow tile drops its times first, so the name stays readable. */
function fitTiles(root=document){
 const over=el=>el.scrollHeight>el.clientHeight+1||el.scrollWidth>el.clientWidth+1;
 for(const el of root.querySelectorAll('.tt-tile,.tt-free')){el.style.removeProperty('--fit');el.classList.remove('tt-notime');
  const start=parseFloat(getComputedStyle(el).fontSize)||14;let size=start,guard=0;
  while(over(el)&&size>6&&guard++<40){
   if(size<=start*.72&&el.querySelector('small')&&!el.classList.contains('tt-notime')){el.classList.add('tt-notime');size=start;el.style.removeProperty('--fit');continue}
   size-=.5;el.style.setProperty('--fit',size+'px')}}}
let fitTimer=0;
new MutationObserver(()=>{let found=false;for(const el of document.querySelectorAll('[data-grid-columns]'))if(el.style.gridTemplateColumns!==el.dataset.gridColumns){el.style.gridTemplateColumns=el.dataset.gridColumns;found=true}
 for(const el of document.querySelectorAll('[data-grid-area]'))if(!el.style.gridArea){el.style.gridArea=el.dataset.gridArea;found=true}
 if(found){clearTimeout(fitTimer);fitTimer=setTimeout(()=>fitTiles(),60)}}).observe(document.body,{childList:true,subtree:true});
addEventListener('beforeprint',()=>{document.documentElement.classList.add('printing');fitTiles()});
addEventListener('afterprint',()=>{document.documentElement.classList.remove('printing');fitTiles()});
addEventListener('resize',()=>{clearTimeout(fitTimer);fitTimer=setTimeout(()=>fitTiles(),150)});
