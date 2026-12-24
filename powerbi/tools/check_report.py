"""Verify embedded imports, PBIR references, routing, and reconciliation; optionally validate official Microsoft JSON Schemas."""
from pathlib import Path
from collections import Counter
from functools import lru_cache
from urllib.parse import urlparse
from urllib.request import urlopen
import argparse, base64, gzip, json, re, tempfile, hashlib
from build_report import load, jsonread, NAME

def walk(x):
    if isinstance(x,dict):
        yield x
        for y in x.values(): yield from walk(y)
    if isinstance(x,list):
        for y in x: yield from walk(y)

def check(out,src,schemas):
    shifts,q,a=load(src); expected={'Shifts':shifts,'Intake':[q],'Exceptions':a}
    for f,sha in jsonread(out/'snapshot.json')['sha256'].items(): assert hashlib.sha256((src/'outputs'/f).read_bytes()).hexdigest()==sha,f
    attributes={}
    for table,rows in expected.items():
        s=(out/(NAME+'.SemanticModel')/'definition/tables'/(table+'.tmdl')).read_text()
        enc=re.search(r'Encoded = "([A-Za-z0-9+/=]+)"',s).group(1)
        assert json.loads(gzip.decompress(base64.b64decode(enc)))==rows,table
        measures=set(re.findall(r"^\tmeasure '([^']+)' = ",s,re.M)); cols=set(re.findall(r"^\tcolumn '([^']+)'$",s,re.M))
        assert set(rows[0])==cols and len(rows)>0,table
        attributes[table]={'Column':cols,'Measure':measures}
    r=out/(NAME+'.Report')
    assert (r/jsonread(r/'definition.pbir')['datasetReference']['byPath']['path']/'definition.pbism').exists()
    assert (out/jsonread(out/(NAME+'.pbip'))['artifacts'][0]['report']['path']).resolve()==r.resolve()
    cfg=jsonread(r/'definition/pages/pages.json'); pages=cfg['pageOrder']
    assert cfg['activePageName'] in pages and len(pages)==2
    slicers=set(); visuals=0
    for n in pages:
        p=r/'definition/pages'/n; pg=jsonread(p/'page.json'); assert pg['name']==n
        for path in p.glob('visuals/*/visual.json'):
            doc=jsonread(path); assert doc['name']==path.parent.name; vis=doc['visual']; pos=doc['position']
            assert pos['x']>=0 and pos['y']>=0 and pos['x']+pos['width']<=pg['width'] and pos['y']+pos['height']<=pg['height']
            for v in walk(vis):
                for k in ['Measure','Column']:
                    if k not in v: continue
                    e=v[k]['Expression']['SourceRef']['Entity']; c=v[k]['Property']; assert c in attributes[e][k],(e,c,k)
                    if vis['visualType']=='slicer':slicers.add((e,c))
            visuals+=1
    assert slicers=={('Shifts','Line'),('Shifts','Date'),('Shifts','Shift')}
    complete=[r for r in shifts if r['Status']=='complete']; withheld=[r for r in shifts if r['Status']!='complete']
    add=lambda col:sum(r[col] for r in complete)
    signed=add('Residual'); absolute=sum(abs(r['Residual']) for r in complete)
    assert len({r['Shift ID'] for r in shifts})==len(shifts)
    assert sum(r['Accepted hours'] for r in shifts)==q['Accepted deliveries']
    assert sum(r['Expected hours'] for r in shifts)==q['Expected scheduled hours']
    assert sum(r['Fully valid hours'] for r in shifts)+q['Partial hours']+q['Blocked hours']+q['Missing scheduled hours']==q['Expected scheduled hours']
    assert add('Cases gap')-add('WIP change')==add('WIP gap') and add('WIP gap')-add('Recorded scrap')==signed
    assert sum(r['Deliveries'] for r in a)==q['Raw deliveries']-q['Accepted deliveries']
    assert sorted(r['Priority'] for r in shifts)==list(range(1,len(shifts)+1))
    assert all(r['Priority']<=len(withheld) for r in withheld)
    # Snapshot regression checks: a freeze change should force an intentional update of the accompanying evidence and PNG.
    assert (len(shifts),len(complete),len(withheld),signed,absolute)==(16,9,7,-4,32)
    assert all(r['Residual'] is None for r in withheld)
    print('Verified embedded JSON/M inputs, query bindings, date/line/shift slicers, all page positions, queue and signed/absolute arithmetic.')
    print(f'{len(pages)} pages / {visuals} visuals. Complete {len(complete)} of {len(shifts)}; signed {signed}, absolute {absolute}; cases-only {add("Cases gap")}, WIP-adjusted {add("WIP gap")}, logged scrap {add("Recorded scrap")}.')
    if schemas:
        from jsonschema import Draft7Validator
        from referencing import Registry,Resource
        from referencing.jsonschema import DRAFT7
        cache=Path(tempfile.gettempdir())/'cleverstreams-microsoft-schema-cache';cache.mkdir(exist_ok=True)
        @lru_cache(maxsize=None)
        def fetch(uri):
            assert urlparse(uri).scheme=='https' and urlparse(uri).hostname=='developer.microsoft.com' and urlparse(uri).path.startswith('/json-schemas/fabric/'),uri
            fp=cache/(hashlib.sha256(uri.encode()).hexdigest()+'.json')
            if fp.exists():return jsonread(fp)
            with urlopen(uri,timeout=25) as resp: data=json.load(resp)
            fp.write_text(json.dumps(data));return data
        def resource(uri):
            schema=fetch(uri)
            # Some embedded schema resources use relative references without a declared $id. The registry preserves the requested retrieval URI.
            return Resource.from_contents(schema,default_specification=DRAFT7)
        registry=Registry(retrieve=resource); count=0
        for p in [out/(NAME+'.pbip'),r/'definition.pbir',out/(NAME+'.SemanticModel')/'definition.pbism',*sorted((r/'definition').rglob('*.json'))]:
            doc=jsonread(p); uri=doc['$schema']; raw=fetch(uri); Draft7Validator(raw,registry=registry).validate(doc); count+=1
        print(f'Microsoft JSON Schema validation passed for {count} files. Does not execute Power BI Desktop or DAX.')
if __name__=='__main__':
    par=argparse.ArgumentParser(description=__doc__);par.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]);par.add_argument('--source-root',type=Path,default=Path(__file__).resolve().parents[2]);par.add_argument('--schemas',action='store_true');x=par.parse_args();check(x.out,x.source_root,x.schemas)
