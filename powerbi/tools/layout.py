"""Two interactive PBIR pages. All measures reference the imported synthetic snapshot."""
from hashlib import sha256
from build_report import export
NAVY, MINT, CREAM, INK, SOFT, TEAL, AMBER, BLUE='#0B2932','#A2EACE','#F7FBF8','#123440','#BAD5D5','#147A71','#B65B24','#466498'
def string(s): return {'expr':{'Literal':{'Value':"'"+s.replace("'","''")+"'"}}}
def num(n): return {'expr':{'Literal':{'Value':str(n)+'D'}}}
def yes(b=True): return {'expr':{'Literal':{'Value':str(b).lower()}}}
def color(c): return {'solid':{'color':string(c)}}
def prop(**kw): return [{'properties':kw}]
def default(**kw): return [{'properties':kw,'selector':{'id':'default'}}]
def bg(c): return prop(show=yes(),color=color(c),transparency=num(0))
def pad(n):return prop(**{k:num(n) for k in ['left','right','top','bottom']})
def field(t,n,kind): return {kind:{'Expression':{'SourceRef':{'Entity':t}},'Property':n}}
def refs(t,roles):
    return {'queryState':{role:{'projections':[{'field':field(t,n,k),'queryRef':t+'.'+n,'nativeQueryRef':n} for n,k in ns]} for role,ns in roles.items()}}
def frame(title): return {'title':prop(show=yes(),text=string(title),fontColor=color(INK),fontSize=num(13),bold=yes()),'background':bg(CREAM),'padding':pad(11)}
def draw(report):
    base=report/'definition/pages'; names=['reconcile','sourceAudit']
    export(base/'pages.json','item/report/definition/pagesMetadata/1.0.0',pageOrder=names,activePageName=names[0])
    for page,title in zip(names,['01 | Shift close','02 | Intake & review queue']):
        p=base/page
        export(p/'page.json','item/report/definition/page/2.0.0',name=page,displayName=title,displayOption='FitToPage',width=1280,height=760,objects={'background':prop(color=color(NAVY),transparency=num(0)),'outspace':prop(color=color(NAVY),transparency=num(0))})
        idx=0
        def vis(id,x,y,w,h,v):
            nonlocal idx
            key=sha256(('production-v1/'+page+'/'+id).encode()).hexdigest()[:20]
            export(p/'visuals'/key/'visual.json','item/report/definition/visualContainer/2.4.0',name=key,position={'x':x,'y':y,'width':w,'height':h,'z':idx,'tabOrder':idx},visual=v)
            idx+=1
        def tx(id,x,y,w,h,lines):
            paras=[{'textRuns':[{'value':text,'textStyle':{'fontFamily':'Segoe UI Semibold' if bold else 'Segoe UI','fontSize':f'{pt}pt','color':col,**({'fontWeight':'bold'} if bold else {})}}]} for text,pt,col,bold in lines]
            vis(id,x,y,w,h,{'visualType':'textbox','objects':{'general':prop(paragraphs=paras)},'visualContainerObjects':{'background':prop(show=yes(False))}})
        def slicer(n,x,w):
            vis('slicer'+n,x,23,w,75,{'visualType':'slicer','query':refs('Shifts',{'Values':[(n,'Column')]}),'objects':{'data':prop(mode=string('Dropdown')),'header':prop(show=yes(),text=string(n),fontSize=num(10))},'visualContainerObjects':{'background':bg(CREAM),'padding':pad(8)}})
        def card(n,t,x):
            vis('card'+n,x,131,295,107,{'visualType':'cardVisual','query':refs(t,{'Data':[(n,'Measure')]}),'objects':{'value':default(fontSize=num(29),fontColor=color(INK)),'label':default(fontSize=num(11),fontColor=color(TEAL)),'padding':default(paddingUniform=num(4))},'visualContainerObjects':{'background':bg(CREAM),'padding':pad(8)}})
        def chart(id,typ,x,y,w,h,t,category,measures,title,axis,colors,order=None):
            query=refs(t,{'Category':[(category,'Column')],'Y':[(m,'Measure') for m in measures]})
            sort,kind,direction=order or (category,'Column','Ascending')
            query['sortDefinition']={'sort':[{'field':field(t,sort,kind),'direction':direction}]}
            # Intentionally no axis minimum: a signed difference can fall below zero.
            obj={'legend':prop(show=yes(len(measures)>1),position=string('Top'),fontSize=num(9)),'categoryAxis':prop(showAxisTitle=yes(False)),'valueAxis':prop(showAxisTitle=yes(),titleText=string(axis)),'dataPoint':[{'selector':{'metadata':t+'.'+m},'properties':{'fill':color(c)}} for m,c in zip(measures,colors)]}
            vis(id,x,y,w,h,{'visualType':typ,'query':query,'objects':obj,'visualContainerObjects':frame(title)})
        if page=='reconcile':
            tx('title',23,10,745,108,[('CLEVERSTREAMS    /    PRODUCTION LEDGER     •     01',11,MINT,True),('Can we close the shift?',26,CREAM,True),('Reconcile machine counts, packaging, work in process and logged scrap.',12,SOFT,False)])
            slicer('Line',798,126);slicer('Date',936,182);slicer('Shift',1130,126)
            for x,n in zip([24,336,648,960],['Complete shifts','Shifts withheld','Signed residual','Absolute residual']):card(n,'Shifts',x)
            chart('bridges','clusteredColumnChart',24,257,633,354,'Shifts','Line',['Cases-only gap','WIP-adjusted gap','Signed residual'],'Where the gap changes','Signed units',[BLUE,TEAL,AMBER])
            chart('dates','clusteredColumnChart',671,257,585,354,'Shifts','Date',['Signed residual','Absolute residual'],'What cancels across shifts?','Units',[AMBER,TEAL])
            tx('foot',24,627,1229,116,[('READ THE DIFFERENCE     /     SYNTHETIC DEMONSTRATION',10,MINT,True),('Only complete shifts enter the unit totals. A negative residual is a discrepancy to check, not negative scrap.',12,CREAM,False),('Absolute residual adds the size of each shift difference before signs can cancel. Missing production is never estimated.',11,SOFT,False),('Next: open “02 | Intake & review queue” to see which records to restore or recount first.',10,SOFT,False)])
        else:
            tx('title',23,10,1227,109,[('CLEVERSTREAMS    /    PRODUCTION LEDGER     •     02',11,MINT,True),('What needs attention first?',26,CREAM,True),('Intake shows the full file. The queue ranks data recovery before a recount.',12,SOFT,False)])
            for x,n in zip([24,336,648,960],['Raw rows','Accepted rows','Quarantined rows','Missing hours']):card(n,'Intake',x)
            chart('exceptions','clusteredBarChart',24,257,503,354,'Exceptions','Review reason',['Affected deliveries'],'Why deliveries were not accepted','Deliveries',[TEAL],('Affected deliveries','Measure','Descending'))
            fields=[('Queue order','Measure'),('Date','Column'),('Line','Column'),('Shift','Column'),('Action','Column'),('Signed residual','Measure')]
            query=refs('Shifts',{'Values':fields}); query['sortDefinition']={'sort':[{'field':field('Shifts','Queue order','Measure'),'direction':'Ascending'}]}
            vis('queue',541,257,715,354,{'visualType':'tableEx','query':query,'objects':{'grid':prop(textSize=num(10)),'total':prop(totals=yes(False))},'visualContainerObjects':frame('Shift review queue  /  priority order')})
            tx('foot',24,627,1231,117,[('TWO DIFFERENT DENOMINATORS     /     SYNTHETIC DEMONSTRATION',10,MINT,True),('Rows are deliveries. Hours are scheduled slots. Several deliveries can refer to one slot, and a missing hour has no delivery.',12,CREAM,False),('Accepted partial readings can preserve known fields without making the shift complete. A blank residual is unknown, not zero.',11,SOFT,False),('Queue: restore inputs first, then investigate the largest absolute residual. Balanced means complete with a zero shift residual.',10,SOFT,False)])
