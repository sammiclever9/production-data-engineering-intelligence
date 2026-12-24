'use strict';
// Exercises the actual event listeners and renderer using the frozen public artifact;
// no screen snapshots or remote browser are involved.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path');
const dist=path.join(__dirname,'..','web'),getRel=s=>fs.readFileSync(path.join(dist,s),'utf8'),data=JSON.parse(fs.readFileSync(path.join(__dirname,'..','outputs','studio.json'),'utf8')),
script=getRel('production-data-engineering.js'), pure=require(path.join(dist,'production-data-engineering.js'));
class El{
 constructor(tag,id){this.tag=tag;this.id=id;this.children=[];this.content='';this.listeners={};this.disabled=false;this.hidden=false;this.value='';this.style={};}
 set textContent(x){this.content=String(x);this.children=[];}
 get textContent(){return this.content+this.children.map(c=>c.textContent).join('');}
 append(...xs){this.children.push(...xs);}
 replaceChildren(...xs){this.content='';this.children=[...xs];}
 addEventListener(k,cb){this.listeners[k]=cb;}
 change(x){assert(this.children.some(c=>c.value===x),`missing option ${x} in ${this.id}`);this.value=x;this.listeners.change();}
}
async function page(view,query='',load=data){
 const html=getRel('production-data-engineering'+(view==='hub'?'':'-studio')+'.html'), ids=[...html.matchAll(/ id="([^"]+)"/g)].map(m=>m[1]);assert.equal(ids.length,new Set(ids).size);
 const el=Object.fromEntries(ids.map(i=>[i,new El('',i)]));el['data-error'].hidden=true;
 const document={body:{dataset:{view}},getElementById:id=>{assert(Object.hasOwn(el,id),id);return el[id]},createElement:t=>new El(t),createTextNode:s=>({textContent:s})};
 const context=vm.createContext({document,window:{location:{search:query}},URLSearchParams,fetch:async p=>{assert.equal(p,'../outputs/studio.json');return {ok:true,json:async()=>load}}});
 vm.runInContext(script,context);await new Promise(r=>setImmediate(r));return el;
}
(async()=>{
 assert.equal(pure.intervalResidual({machine_units:5,packaged_units:3,net_wip_change:null,recorded_scrap_units:2}),null);
 assert.equal(pure.intervalResidual({machine_units:5,packaged_units:3,net_wip_change:0,recorded_scrap_units:2}),0);
 const hub=await page('hub');assert(hub['data-error'].hidden);assert.equal(hub['e-raw'].textContent,'133');assert.equal(hub['e-complete'].textContent,'9/16');assert.match(hub['e-take'].textContent,/−4 units.*32 units/);assert.equal(hub['res-chart'].children.length,4);assert(hub['res-chart'].children.every(x=>x.target==='_blank'&&x.rel.includes('noopener')));assert.match(hub['ex-open'].href,/2026-11-02_L-A_Day/);
 const el=await page('studio','?shift=2026-11-05_L-B_Night');assert(el['data-error'].hidden);assert.equal(el.pick.value,'2026-11-05_L-B_Night');
 const cases=new Set();
 for(const s of data.shifts){
   el.pick.change(s.shift_id);assert.equal(el['interval-body'].children.length,8);
   for(const [index,key] of ['machine_units','packaged_units','cases_only_gap_units','net_wip_change','wip_adjusted_gap_units','recorded_scrap_units','residual_units'].entries()){
     const v=s[key];const cell=el.ledger.children[index].children[1].textContent;assert.equal(v==null,cell==='Unavailable');if(v!=null){assert.equal(Number(cell.replaceAll(',','').replace('−','-')),v);}
   }
   if(s.residual_units===null)assert.match(el['reading-title'].textContent,/No reliable/);
   const intervals=data.intervals.filter(r=>r.shift_id===s.shift_id);
   for(const it of intervals){el.interval.change(it.interval_id);assert.equal(el['interval-body'].children.length,1);const listed=data.audit.filter(a=>a.shift_id===s.shift_id&&a.interval_id===it.interval_id);cases.add(it.interval_status);if(!listed.length)assert.match(el['audit-body'].textContent,/No raw delivery/);for(const a of listed)assert(el['audit-body'].textContent.includes(a.delivery_id));}
 }
 assert.equal(cases.size,4);
 el.line.change('L-B');el.shift.change('Day');el.coverage.change('incomplete');assert.equal(el.pick.children.length,data.shifts.filter(s=>s.line_id==='L-B'&&s.shift_name==='Day'&&s.status==='incomplete').length);
 el.pick.change('2026-11-04_L-B_Day');assert.equal(el.ledger.children[2].children[1].textContent,'+33');assert.equal(el.ledger.children[3].children[1].textContent,'Unavailable');assert.equal(el.ledger.children[6].children[1].textContent,'Unavailable');
 el.line.change('');el.shift.change('');el.coverage.change(''); const q=data.audit.find(a=>a.decision==='quarantined'&&a.shift_id);el.pick.change(q.shift_id);el.decision.change('quarantined');assert(el['audit-body'].textContent.includes(q.delivery_id));assert(!el['audit-body'].textContent.includes('Reading accepted'));assert(el.outside.textContent.includes('D0133'));
 const sparseData={...data,shifts:data.shifts.filter(s=>s.shift_id==='2026-11-02_L-A_Day')};const sparse=await page('studio','',sparseData);sparse.coverage.change('incomplete');assert(sparse.analysis.hidden);assert.match(sparse.matches.textContent,/No scheduled shifts/);assert.equal(sparse.pick.disabled,true);sparse.coverage.change('complete');assert(!sparse.analysis.hidden);assert.equal(sparse.pick.value,'2026-11-02_L-A_Day');
 const unsupported=await page('studio','',{...data,synthetic:false});assert.equal(unsupported['data-error'].hidden,false);assert.match(unsupported.matches.textContent,/could not be loaded/);
 console.log('PASS: 16 shifts, 128 scheduled intervals, raw lineage + QA filtering, partially available sums, URL persistence, hero figures, signed summaries, empty evidence and guarded load.');
})().catch(e=>{console.error(e);process.exitCode=1;});
