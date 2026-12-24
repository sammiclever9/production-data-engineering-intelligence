"""Regenerate all Power BI report/model definition files from the project's gold outputs. Python >= 3.10."""
import argparse, base64, csv, gzip, hashlib, json
from collections import Counter
from pathlib import Path

NAME = 'ProductionLedger'
SCHEMA = 'https://developer.microsoft.com/json-schemas/fabric/'
SHIFT = {'Shift ID':'shift_id','Date':'shift_date','Line':'line_id','Product':'product_id','Shift':'shift_name','Status':'status','Expected hours':'expected_intervals','Accepted hours':'accepted_intervals','Fully valid hours':'valid_intervals','Machine units':'machine_units','Packaged units':'packaged_units','WIP change':'net_wip_change','Recorded scrap':'recorded_scrap_units','Cases gap':'cases_only_gap_units','WIP gap':'wip_adjusted_gap_units','Residual':'residual_units','Downtime minutes':'downtime_minutes'}

def jsonread(path): return json.loads(path.read_text(encoding='utf-8'))
def write(path, s): path.parent.mkdir(exist_ok=True,parents=True); path.write_text(s.rstrip()+'\n',encoding='utf-8')
def export(path, sc, **d): write(path,json.dumps(dict({'$schema':SCHEMA+sc+'/schema.json'},**d),indent=2,ensure_ascii=False))
def slug(n): return "'"+n.replace("'","''")+"'"
def measure(expr,desc,fmt='#,##0;-#,##0;0'): return expr,desc,fmt

def load(folder):
    folder=Path(folder)/'outputs'
    data=jsonread(folder/'studio.json')
    assert data['schema_version']==1 and data['synthetic'] is True
    all_shifts=data['shifts']; ref={s['shift_id']:s for s in all_shifts}; assert len(all_shifts)==len(ref)>0
    with (folder/'gold_shifts.csv').open(encoding='utf-8-sig',newline='') as f: gold=list(csv.DictReader(f))
    assert len(gold)==len(ref) and {r["shift_id"] for r in gold}==set(ref)
    shifts=[]
    for row in gold:
        match=ref[row['shift_id']]
        assert all(row[k] == ('' if match[k] is None else str(match[k])) for k in SHIFT.values()),row
        d={name:match[k] for name,k in SHIFT.items()}
        # A complete shift must have fully measured counts. Absence is not evidence of balance.
        if d['Status']=='complete':
            assert all(d[k] is not None for k in list(SHIFT)[6:])
            assert d['Cases gap']==d['Machine units']-d['Packaged units']
            assert d['WIP gap']==d['Cases gap']-d['WIP change']
            assert d['Residual']==d['WIP gap']-d['Recorded scrap']
        else: assert d['Status']=='incomplete'
        d['Action']=('Restore inputs' if d['Status']!='complete' else ('Check counts' if d['Residual'] else 'Balanced'))
        shifts.append(d)
    order={'Restore inputs':0,'Check counts':1,'Balanced':2}
    for i,r in enumerate(sorted(shifts,key=lambda r:(order[r['Action']],-abs(r['Residual'] or 0),r['Shift ID'])),1): r['Priority']=i
    quality=data['quality']; audit=data['audit']; counts=Counter(x['decision'] for x in audit)
    quality_cols={'Raw deliveries':'raw_rows','Accepted deliveries':'accepted_rows','Duplicate deliveries':'duplicate_rows','Superseded deliveries':'superseded_rows','Quarantined deliveries':'quarantined_rows','Missing scheduled hours':'missing_intervals','Expected scheduled hours':'expected_intervals','Blocked hours':'blocked_intervals','Partial hours':'partial_intervals'}
    quality_row={s:quality[k] for s,k in quality_cols.items()}
    assert len(audit)==quality['raw_rows']==sum(quality[k] for k in ['accepted_rows','duplicate_rows','superseded_rows','quarantined_rows'])
    assert all(counts[k]==quality[k+'_rows'] for k in ('accepted','duplicate','superseded','quarantined'))
    reasons=Counter(x['reason'] for x in audit if x['decision']!='accepted')
    labels={'exact_replay':'Identical replay','older_revision':'Older revision','conflicting_latest_payloads':'Conflicting payloads','invalid_downtime':'Invalid downtime','dimension_mismatch':'Reference mismatch','negative_source_count':'Negative source count','unknown_interval':'Unscheduled interval'}
    audit_rows=[{'Review reason':labels.get(key,key.replace('_',' ').capitalize()),'Source reason':key,'Deliveries':n} for key,n in sorted(reasons.items())]
    return shifts,quality_row,audit_rows

def model_table(base, name, cols, rows, measures,desc):
    lines=['/// '+desc,'table '+name]
    for n,(e,descr,fmt) in measures.items():
        lines+=['','\t/// '+descr,'\tmeasure '+slug(n)+' = '+e,'\t\tformatString: '+fmt]
    for col,typ,hidden in cols:
        lines+=['','\tcolumn '+slug(col),'\t\tdataType: '+typ,'\t\tsummarizeBy: none','\t\tsourceColumn: '+col]
        if hidden: lines+=['\t\tisHidden']
    # JSON null remains Power Query null. Date is intentionally an ISO calendar label (not local midnight / time hierarchy).
    encoded=base64.b64encode(gzip.compress(json.dumps(rows,separators=(',',':'),ensure_ascii=True).encode(),mtime=0)).decode()
    mty={'int64':'Int64.Type','string':'type text'}
    casts=', '.join('{"'+k+'", '+mty[t]+'}' for k,t,_ in cols)
    m=['let','    Encoded = "'+encoded+'",','    Bytes = Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.GZip),','    Rows = Table.FromRecords(Json.Document(Bytes)),','    Typed = Table.TransformColumnTypes(Rows, {'+casts+'}, "en-US")','in','    Typed']
    lines+=['','\tpartition '+name+' = m','\t\tmode: import','\t\tsource =',*['\t\t\t\t'+l for l in m]]
    write(base/'definition/tables'/f'{name}.tmdl','\n'.join(lines))

def definitions(src,out):
    shifts,qr,ar=load(src); model=out/(NAME+'.SemanticModel'); report=out/(NAME+'.Report')
    export(out/(NAME+'.pbip'),'pbip/pbipProperties/1.0.0',version='1.0',artifacts=[{'report':{'path':NAME+'.Report'}}],settings={'enableAutoRecovery':True})
    export(model/'definition.pbism','item/semanticModel/definitionProperties/1.0.0',version='4.2',settings={})
    export(report/'definition.pbir','item/report/definitionProperties/2.0.0',version='4.0',datasetReference={'byPath':{'path':'../'+NAME+'.SemanticModel'}})
    export(report/'definition/version.json','item/report/definition/versionMetadata/1.0.0',version='2.0.0')
    export(report/'definition/report.json','item/report/definition/report/3.0.0',themeCollection={})
    write(model/'definition/database.tmdl','database\n\tcompatibilityLevel: 1601')
    write(model/'definition/model.tmdl','model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n\nref table Shifts\nref table Intake\nref table Exceptions')
    elig='FILTER ( Shifts, Shifts[Status] = "complete" )'
    def tot(col, absolute=False):
        v=f'Shifts[{col}]'
        return f'IF ( [Complete shifts] > 0, SUMX ( {elig}, '+(f'ABS ( {v} )' if absolute else v)+' ), BLANK () )'
    sm={
        'Scheduled shifts':measure('COALESCE ( COUNTROWS ( Shifts ), 0 )','Scheduled shifts in the current filter context.'),
        'Complete shifts':measure(f'COALESCE ( COUNTROWS ( {elig} ), 0 )','Shifts with all required inputs. These are the common comparison set for all reconciliation measures.'),
        'Shifts withheld':measure('[Scheduled shifts] - [Complete shifts]','Incomplete shifts excluded from these reconciled totals; not an estimate of their units.'),
        'Complete share':measure('DIVIDE ( [Complete shifts], [Scheduled shifts] )','Fraction of selected shifts with complete inputs.','0.0%'),
        'Cases-only gap':measure(tot('Cases gap'),'Machine units minus packaged units on complete shifts; signed units, not scrap.'),
        'WIP-adjusted gap':measure(tot('WIP gap'),'Cases-only gap less change in work in process, on the same complete shifts.'),
        'Logged scrap':measure(tot('Recorded scrap'),'Measured scrap on complete shifts.'),
        'Signed residual':measure(tot('Residual'),'Sum of signed complete-shift residuals after WIP change and recorded scrap. Opposite signs can cancel.'),
        'Absolute residual':measure(tot('Residual',True),'Sum of the absolute residual per complete shift. Not the absolute value of the grand total and not machine loss.'),
        'Open differences':measure('COALESCE ( COUNTROWS ( FILTER ( Shifts, Shifts[Status] = "complete" && Shifts[Residual] <> 0 ) ), 0 )','Complete shifts with any nonzero residual; this demo imposes no tolerance.'),
        'Queue order':measure('MIN ( Shifts[Priority] )','First restore incomplete data, then check largest absolute shift differences, then balanced shifts.')}
    qnames={'Raw deliveries':'Raw rows','Accepted deliveries':'Accepted rows','Duplicate deliveries':'Duplicate rows','Superseded deliveries':'Superseded rows','Quarantined deliveries':'Quarantined rows','Missing scheduled hours':'Missing hours','Expected scheduled hours':'Scheduled hours','Blocked hours':'Blocked intervals','Partial hours':'Partial intervals'}
    qm={qnames[k]:measure(f'MAX ( Intake[{k}] )','Full-run count on the snapshot, not a shift-filtered count.') for k in qr}
    em={'Affected deliveries':measure('SUM ( Exceptions[Deliveries] )','Nonaccepted deliveries in the selected audit reason; one decision per raw row.')}
    scols=[(k,'string' if i<6 else 'int64',i>=6) for i,k in enumerate(SHIFT)]+[('Action','string',False),('Priority','int64',True)]
    model_table(model,'Shifts',scols,shifts,sm,'One row per scheduled shift; NULL is not zero. Source: outputs/gold_shifts.csv reconciled to outputs/studio.json.')
    model_table(model,'Intake',[(k,'int64',True) for k in qr],[qr],qm,'One row for the entire synthetic delivery file. Deliberately disconnected; do not slice by shifts.')
    model_table(model,'Exceptions',[('Review reason','string',False),('Source reason','string',True),('Deliveries','int64',True)],ar,em,'One row per nonaccepted reason; each raw delivery has exactly one final routing decision.')
    # Fingerprint the exact revision even when only a raw reading in the audit snapshot changed.
    write(out/'snapshot.json',json.dumps({'schema_version':1,'synthetic':True,'sha256':{f:hashlib.sha256((src/'outputs'/f).read_bytes()).hexdigest() for f in ('gold_shifts.csv','studio.json')}},indent=2))
    from layout import draw
    draw(report)
    write(out/'.gitignore','**/.pbi/\n*.pbix\n*.user\n**/__pycache__/')
    print(f'Built {len(shifts)} shifts, {len(ar)} audit reasons, {len(sm)+len(qm)+len(em)} explicit DAX measures.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--source-root',type=Path,default=Path(__file__).resolve().parents[2]); p.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]); a=p.parse_args();definitions(a.source_root,a.out)
