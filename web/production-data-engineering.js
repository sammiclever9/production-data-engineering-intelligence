/* The site consumes exactly the versioned artifact exported by the Python/SQL pipeline.
 * Missing inputs must never be coerced to zero. All data is synthetic. */
'use strict';
(() => {
const nf = new Intl.NumberFormat('en-US'), isNum = Number.isFinite;
const n = x => isNum(x) ? nf.format(x) : 'Unavailable';
const signed = x => isNum(x) ? (x < 0 ? '−' : x > 0 ? '+' : '') + nf.format(Math.abs(x)) : 'Unavailable';
const dateName = iso => new Date(iso+'T12:00:00Z').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
const utc = iso => typeof iso==='string' ? iso.replace('T',' ').replace(/:00Z$/, ' UTC').replace(/Z$/,' UTC') : 'Unavailable';
const label = s => dateName(s.shift_date)+' · '+s.line_id+' · '+s.shift_name;
const intervalResidual = r => [r.machine_units,r.packaged_units,r.net_wip_change,r.recorded_scrap_units].every(isNum) ? r.machine_units-r.packaged_units-r.net_wip_change-r.recorded_scrap_units : null;
const evidenceShift = shifts => shifts.filter(s=>s.status==='complete' && isNum(s.residual_units)).sort((a,b)=>Math.abs(b.residual_units)-Math.abs(a.residual_units)||a.shift_id.localeCompare(b.shift_id))[0]||null;
const filtered = (rows,line,shift,coverage)=>rows.filter(s=>(!line||s.line_id===line)&&(!shift||s.shift_name===shift)&&(!coverage||s.status===coverage));
const friendlyReasons={
 valid_reading:'Reading accepted', partial_reading:'Reading accepted; fields missing',
 older_revision:'Newer revision arrived',exact_replay:'Exact repeat delivery',
 conflicting_latest_payloads:'Conflicting values at latest revision',dimension_mismatch:'Line or product does not match schedule',
 invalid_downtime:'Invalid downtime duration', negative_source_count:'Negative source count', unknown_interval:'Interval not in schedule'
};
const ledgerFields=[
 ['machine_units','Machine units','Units recorded by the machine',false],
 ['packaged_units','Packaged units','Cases × units per case',false],
 ['cases_only_gap_units','Cases-only gap','Machine − packaged',true],
 ['net_wip_change','Change in unfinished units','Closing WIP − opening WIP, summed across intervals',true],
 ['wip_adjusted_gap_units','WIP-adjusted gap','Cases-only gap − change in unfinished units',true],
 ['recorded_scrap_units','Recorded scrap','Separately recorded, not inferred from the gap',false],
 ['residual_units','Signed residual','WIP-adjusted gap − recorded scrap',true]
];
function interpret(s){
 const r=s.residual_units;
 if(!isNum(r)){
  const missing=['machine_units','packaged_units','net_wip_change','recorded_scrap_units'].filter(k=>!isNum(s[k])).map(k=>({machine_units:'machine count',packaged_units:'packed count',net_wip_change:'WIP change',recorded_scrap_units:'recorded scrap'}[k]));
  return ['No reliable closing balance.','The shift is missing complete inputs for '+missing.join(', ')+'. Calculating a residual would treat missing information as production data.','Use the interval ledger below to locate the missing, partial or blocked reading. Other fully supported totals are still shown.'];
 }
 if(r===0)return ['Balanced at shift level.','The machine count is fully accounted for by packed units, the change in unfinished units and recorded scrap across this shift.','A zero shift residual can hide offsetting interval differences. Inspect the hourly ledger before treating individual intervals as reconciled.'];
 if(r>0)return [n(r)+' '+(r===1?'unit remains':'units remain')+' unexplained.','The machine recorded '+n(r)+' more '+(r===1?'unit':'units')+' than the packed count, change in unfinished units and recorded scrap explain.','Review the timing of the counts and the WIP handoff. This residual is not additional scrap.'];
 return ['Other counts exceed the machine by '+n(Math.abs(r))+'.','Taken together, packed units, the change in unfinished units and recorded scrap account for '+n(Math.abs(r))+' more '+(r===-1?'unit':'units')+' than the machine recorded.','Check the handoff and source readings before changing a scrap report. A negative residual is not negative scrap.'];
}
const $=id=>document.getElementById(id), set=(id,v)=>{$(id).textContent=v};
function elem(tag,txt,cl){const e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(cl)e.className=cl;return e;}
function option(value,txt){const o=elem('option',txt);o.value=value;return o;}
function fill(id,opts,want=''){const x=$(id);x.replaceChildren(...opts.map(([v,t])=>option(v,t)));const v=opts.some(([v])=>v===want)?want:opts[0]?.[0];if(v!==undefined)x.value=v;x.disabled=!opts.length;return x.value;}
const distinct=(rows,key)=>[...new Set(rows.map(r=>r[key]).filter(x=>x!=null))].sort();
function td(txt,cl=''){return elem('td',txt,cl)}
function cellNumber(value,sign=false){return td((sign?signed:n)(value),'right '+(isNum(value)?'num':'muted'));}
function stateCell(x){const c=td();c.append(elem('span',x,'state '+(x==='quarantined'||x==='blocked'||x==='missing'||x==='partial'?'flag':x==='superseded'||x==='duplicate'?'dim':'')));return c;}
function emptyRow(msg,count){const tr=elem('tr'),c=td(msg,'empty');c.colSpan=count;tr.append(c);return tr;}
function hub(d){
 const s=evidenceShift(d.shifts);
 set('e-raw',n(d.quality.raw_rows));set('e-complete',n(d.quality.complete_shifts)+'/'+n(d.shifts.length));set('e-quarantine',n(d.quality.quarantined_rows));
 if(!s){set('ex-id','No complete shift');set('ex-line','No fully supported residual available');['ex-machine','ex-pack','ex-wip','ex-scrap','ex-res'].forEach(id=>set(id,'Unavailable'));return;}
 set('ex-id',s.line_id+' / '+s.shift_name+' shift');set('ex-line',dateName(s.shift_date)+' · Product '+s.product_id);
 set('ex-machine',n(s.machine_units));set('ex-pack',n(s.packaged_units));set('ex-wip',signed(s.net_wip_change));set('ex-scrap',n(s.recorded_scrap_units));set('ex-res',signed(s.residual_units));
 $('ex-open').href='production-data-engineering-studio.html?shift='+encodeURIComponent(s.shift_id);
 const ok=d.shifts.filter(x=>x.status==='complete'&&isNum(x.residual_units));
 const nonzero=ok.filter(x=>x.residual_units!==0).sort((a,b)=>Math.abs(b.residual_units)-Math.abs(a.residual_units)||a.shift_id.localeCompare(b.shift_id));
 const bound=Math.max(1,...nonzero.map(x=>Math.abs(x.residual_units)));
 $('res-chart').replaceChildren(...nonzero.map(x=>{const a=elem('a',null,'chartrow');a.href='production-data-engineering-studio.html?shift='+encodeURIComponent(x.shift_id);a.target='_blank';a.rel='noopener noreferrer';a.ariaLabel=label(x)+': signed residual '+signed(x.residual_units)+' units. Open shift in a new tab.';
 const track=elem('span',null,'chart-track'),bar=elem('span',null,'bar '+(x.residual_units<0?'neg':'pos'));bar.style.width=(50*Math.abs(x.residual_units)/bound)+'%';track.append(bar);a.append(elem('span',label(x),'chartname'),track,elem('b',signed(x.residual_units),'chartval'));return a;}));
 if(!nonzero.length)$('res-chart').append(elem('p','No nonzero residual among the complete shifts.','micro'));
 set('chart-caption',n(ok.length-nonzero.length)+' additional complete shifts balanced at zero. '+n(d.shifts.length-ok.length)+' shifts lack a complete residual and are excluded, not scored as zero.');

 set('e-take','Among the '+ok.length+' complete shifts, '+ok.filter(x=>x.residual_units!==0).length+' had an unexplained difference. Combined, the signed differences sum to '+signed(ok.reduce((t,x)=>t+x.residual_units,0))+' units; counted without cancellation, they total '+n(ok.reduce((t,x)=>t+Math.abs(x.residual_units),0))+' units. That is why the studio lets you inspect each shift separately.');
}
function studio(d){
 const q=d.quality, all=d.shifts, baseInt=d.intervals, audit=d.audit;
 fill('line',[['','All lines'],...distinct(all,'line_id').map(v=>[v,v])]);fill('shift',[['','All types'],...distinct(all,'shift_name').map(v=>[v,v])]);fill('coverage',[['','All coverage'],['complete','Complete'],['incomplete','Incomplete']]);
 const risk=evidenceShift(all), initial=new URLSearchParams(window.location.search).get('shift');
 let current,entries,deliveries;
 function updatePick(wanted){
  const group=filtered(all,$('line').value,$('shift').value,$('coverage').value);
  fill('pick',group.map(s=>[s.shift_id,label(s)]),wanted || '');
  set('matches',group.length?'Showing '+group.length+' of '+all.length+' scheduled shifts. Times in the interval ledger are UTC.':'No scheduled shifts match these filters. Choose a different line, shift type or coverage.');
  $('analysis').hidden=!group.length;
  if(group.length) renderShift();else{current=null;entries=[];deliveries=[];}
 }
 function renderShift(){
  const s=all.find(s=>s.shift_id===$('pick').value);if(!s)return;
  current=s;entries=baseInt.filter(x=>x.shift_id===s.shift_id);deliveries=audit.filter(x=>x.shift_id===s.shift_id);
  const rates=[...new Set(entries.map(x=>x.units_per_case).filter(isNum))];
  set('selected',label(s));set('range',s.product_id+' · '+(rates.length===1?rates[0]+' units per case · ':'')+s.valid_intervals+'/'+s.expected_intervals+' fully populated hourly readings · '+s.accepted_intervals+' accepted (including partials)');
  set('status',s.status==='complete'?'Complete inputs':'Incomplete inputs');$('status').className='pill'+(s.status==='complete'?'':' warn');
  $('ledger').replaceChildren(...ledgerFields.map(([key,title,details,sign])=>{
   const r=elem('tr');if(key==='residual_units')r.className='sum';const c=td(title);c.append(elem('span',details));r.append(c,cellNumber(s[key],sign));return r;
  }));
  const [title,body,action]=interpret(s);set('reading-title',title);set('reading-body',body);set('reading-action',action);
  fill('interval',[['','All scheduled intervals'],...entries.map(x=>[x.interval_id,x.interval_start.slice(11,16)+' UTC · '+x.interval_status])]);
  fill('decision',[['','All decisions'],...distinct(deliveries,'decision').map(v=>[v,v.charAt(0).toUpperCase()+v.slice(1)])]);
  renderIntervals();
 }
 function renderIntervals(){
  if(!current)return;
  const selected=$('interval').value; const rows=entries.filter(x=>!selected||x.interval_id===selected);
  set('interval-note',rows.length+' of '+entries.length+' scheduled intervals shown. “Unavailable” means the necessary reading is absent or not usable; it never means zero.');
  $('interval-body').replaceChildren(...rows.map(x=>{
   const r=elem('tr');r.append(td(utc(x.interval_start)),stateCell(x.interval_status),td(x.delivery_id??'None selected'),
    cellNumber(x.machine_units),cellNumber(x.packaged_units),cellNumber(x.net_wip_change,true),cellNumber(x.recorded_scrap_units),cellNumber(intervalResidual(x),true));return r;
  }));renderAudit();
 }
 function renderAudit(){
  if(!current)return;
  const selected=$('interval').value,decision=$('decision').value;
  const group=deliveries.filter(r=>!selected||selected===r.interval_id), result=group.filter(r=>!decision||r.decision===decision);
  set('audit-note',result.length+' of '+group.length+' raw deliveries shown for '+(selected?selected:'the selected shift')+'. Revisions are preserved; only accepted deliveries can feed the interval ledger.');
  $('audit-body').replaceChildren(...(result.length?result.map(x=>{
   const r=elem('tr');r.append(td(x.delivery_id),cellNumber(x.revision),stateCell(x.decision),td(friendlyReasons[x.reason]||x.reason),td(x.interval_id),td(utc(x.received_at)),cellNumber(x.machine_units),cellNumber(x.case_count),td(n(x.wip_open_units)+' → '+n(x.wip_close_units),'right'),cellNumber(x.recorded_scrap_units),cellNumber(x.downtime_minutes));return r;
  }):[emptyRow(group.length?'No deliveries match this decision filter.':'No raw delivery is linked to this scheduled interval or shift.',11)]));
 }
 const quality=[['Raw deliveries',q.raw_rows],['Accepted deliveries',q.accepted_rows],['Duplicate deliveries',q.duplicate_rows],['Superseded deliveries',q.superseded_rows],['Quarantined deliveries',q.quarantined_rows],['Scheduled intervals',q.expected_intervals],['Fully valid intervals',baseInt.filter(r=>r.interval_status==='valid').length],['Partial intervals',q.partial_intervals],['Missing intervals',q.missing_intervals],['Blocked intervals',q.blocked_intervals]];
 $('quality').replaceChildren(...quality.map(([k,v])=>{const c=elem('div');c.append(elem('b',n(v)),document.createTextNode(k));return c}));
 const scheduledIds=new Set(all.map(s=>s.shift_id));const outside=audit.filter(r=>!scheduledIds.has(r.shift_id));
 const wrap=$('outside');wrap.replaceChildren(elem('b','Deliveries outside the shift schedule'),...outside.map(x=>elem('p',x.delivery_id+' · '+x.interval_id+' · '+x.decision+': '+(friendlyReasons[x.reason]||x.reason)+'. Not rolled into a shift total.','micro')));if(!outside.length)wrap.append(elem('p','No off-schedule deliveries in this run.','micro'));
 ['line','shift','coverage'].forEach(id=>$(id).addEventListener('change',()=>updatePick(current?.shift_id)));
 $('pick').addEventListener('change',renderShift);$('interval').addEventListener('change',renderIntervals);$('decision').addEventListener('change',renderAudit);
 updatePick(all.some(s=>s.shift_id===initial)?initial:risk?.shift_id);
}
function check(d){if(d.schema_version!==1||d.synthetic!==true||!d.quality||!['shifts','intervals','audit'].every(k=>Array.isArray(d[k])))throw Error('Unsupported or non-demo data');return d;}
if(typeof module!=='undefined'&&module.exports)module.exports={intervalResidual,evidenceShift,filtered,signed,interpret,check};
if(typeof document==='undefined')return;
(async()=>{try{const r=await fetch('../outputs/studio.json');if(!r.ok)throw Error('Evidence unavailable');const d=check(await r.json());if(document.body.dataset.view==='hub')hub(d);else studio(d);}
catch(e){$('data-error').hidden=false;if($('matches'))set('matches','The evidence file could not be loaded. Filters are unavailable.');}})();
})();
