"""Render an accessible static overview from the imported shift snapshot. Not a Desktop export. Requires Pillow."""
import argparse
from pathlib import Path
from collections import defaultdict
from PIL import Image,ImageDraw,ImageFont
from build_report import load
from layout import NAVY,MINT,CREAM,INK,SOFT,TEAL,AMBER,BLUE

def render(src,out):
    shifts,_,_=load(src); complete=[r for r in shifts if r['Status']=='complete']; S=len(shifts); C=len(complete)
    byline=defaultdict(list);bydate=defaultdict(list)
    for r in complete:byline[r['Line']].append(r);bydate[r['Date']].append(r)
    w,h=1440,850;scale=2
    im=Image.new('RGB',(w*scale,h*scale),NAVY); d=ImageDraw.Draw(im)
    fonts={}
    def font(size,b=False):
        name='DejaVuSans'+('-Bold' if b else '')+'.ttf'
        if (size,b) not in fonts: fonts[size,b]=ImageFont.truetype(name,size*scale)
        return fonts[size,b]
    def box(x,y,r,b,fill,rad=0):d.rounded_rectangle(tuple(int(n*scale) for n in (x,y,r,b)),radius=int(rad*scale),fill=fill)
    def line(x1,y1,x2,y2,fill,width=1):d.line([tuple(int(n*scale) for n in (x1,y1)),tuple(int(n*scale) for n in (x2,y2))],fill=fill,width=width*scale)
    def txt(x,y,s,size=16,fill=INK,b=False,anchor='lt'):d.text((int(x*scale),int(y*scale)),s,font=font(size,b),fill=fill,anchor=anchor)
    txt(42,35,'CLEVERSTREAMS    /    PRODUCTION LEDGER',15,MINT,True)
    txt(42,71,'Can we close the shift?',48,CREAM,True)
    txt(44,139,'Start with the shifts you can trust. Then investigate the counts that do not balance.',21,SOFT)
    box(1145,43,1398,83,'#163C44',22);txt(1272,62,'SYNTHETIC  /  DEMO',14,MINT,True,'mm')
    signed=sum(r['Residual'] for r in complete); absolute=sum(abs(r['Residual']) for r in complete)
    cards=[('Complete shifts',str(C),f'of {S} scheduled'),('Shifts withheld',str(S-C),'inputs need attention'),('Signed residual',f'{signed:,}'.replace('-','−'),'units, net of offsetting signs'),('Absolute residual',f'{absolute:,}','units across complete shifts')]
    for i,(label,val,subtitle) in enumerate(cards):
        x=42+i*342;box(x,194,x+326,333,CREAM,13);box(x,211,x+4,315,AMBER if i==2 else TEAL,2)
        txt(x+18,212,label,17,INK,True);txt(x+18,246,val,44,INK,True);txt(x+18,303,subtitle,14,'#41606A')
    def panel(x,y,r,b):
        box(x,y,r,b,CREAM,14)
    panel(42,357,702,678);panel(722,357,1398,678)
    txt(64,379,'Where the gap changes',23,INK,True)
    txt(744,379,'What cancels across shifts?',23,INK,True)
    txt(64,417,'Signed units by production line',14,'#45616A');txt(744,417,'Residual units by shift-start date',14,'#45616A')
    def legend(x,y,labels):
        for t,c,offset in labels:
            box(x+offset,y+2,x+offset+12,y+14,c,3);txt(x+offset+18,y,t,13,INK)
    legend(65,445,[('Cases-only',BLUE,0),('WIP-adjusted',TEAL,110),('Residual',AMBER,239)])
    legend(746,445,[('Signed',AMBER,0),('Absolute',TEAL,91)])
    def grouped(rect,names,series,colors,lo,hi,ticks):
        x0,y0,x1,y1=rect; cy=lambda n:y1-(n-lo)/(hi-lo)*(y1-y0)
        for t in ticks:
            y=cy(t);line(x0,y,x1,y,'#93AAA6' if t==0 else '#D6E1DC')
            txt(x0-8,y,str(t).replace('-','−'),11,'#526976',False,'rm')
        for i,(name,nums) in enumerate(zip(names,series)):
            center=x0+(i+.5)*(x1-x0)/len(names);width=min(47,(x1-x0)/len(names)/(len(colors)+1))
            for j,(val,c) in enumerate(zip(nums,colors)):
                x=center+(j-len(colors)/2)*width;y=cy(val);zero=cy(0)
                if val:box(x+2,min(y,zero),x+width-2,max(y,zero),c)
                else:line(x+3,zero,x+width-3,zero,c,2)
                txt(x+width/2,y-7 if val>=0 else y+8,str(val).replace('-','−'),12,INK,True,'mb' if val>=0 else 'mt')
            txt(center,y1+14,name,14,INK,False,'mt')
    dates=sorted(bydate);lines=sorted(byline)
    ls=[[sum(r[k] for r in byline[l]) for k in ('Cases gap','WIP gap','Residual')] for l in lines]
    ds=[[sum(r['Residual'] for r in bydate[t]),sum(abs(r['Residual']) for r in bydate[t])] for t in dates]
    grouped((111,494,676,629),lines,ls,[BLUE,TEAL,AMBER],-30,190,[0,75,150]);grouped((782,494,1368,629),['Nov '+str(int(t[-2:])) for t in dates],ds,[AMBER,TEAL],-9,27,[-5,0,10,20])
    txt(43,710,'INTERPRETATION',13,MINT,True)
    txt(43,740,'Opposite signs hide discrepancies in the net. Restore missing readings before comparing incomplete shifts.',20,CREAM)
    line(43,789,1398,789,'#315159')
    txt(43,810,'DATA-RENDERED PREVIEW  •  NOT A POWER BI DESKTOP SCREENSHOT',13,SOFT,True)
    txt(1398,810,'01  /  SHIFT CLOSE',13,MINT,True,'rt')
    im.resize((w,h),Image.Resampling.LANCZOS).save(out/'preview.png',optimize=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]);a=p.parse_args();render(a.source_root,a.out)
