from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import json
from functools import lru_cache
@lru_cache(None)
def font(n,face='Arial Bold'):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/'+face+'.ttf',n)
def read(p):return json.loads(Path(p).read_bytes())
meta=read('Guide/scene_manifest.json')
report=read('Preview/stage1_metrics.json')
W,H=1680,992
night='#101620'
ink='#171e2a'
pearl='#eee9dc'
gold='#e4b76e'
mint='#80f8db'
sky='#b4cfe9'
fire='#f1925e'
def label(d,x,y,s,n,c=pearl,f='Arial Bold',a='lm'):
    d.text((x,y),s,font=font(n,f),fill=c,anchor=a)
def plan(pic):
    d=ImageDraw.Draw(pic)
    scale=W/(832*1.05)
    def xy(x,z):return (round(W/2+x*scale),round(H/2+(z-16)*scale))
    trace=[xy(*p) for p in report['walkthrough']['route_xz_bb']]
    for width,c in ((9,night),(4,mint)):d.line(trace,c,width,joint='curve')
    for x,z in [(0,200),(0,-42),(-288,0),(288,0),(0,0)]:
        a,b=xy(x,z)
        d.ellipse((a-8,b-8,a+8,b+8),fill=mint,outline=night,width=3)
    for w in meta['weapons']:
        x,z=w['x_bb'],w['z_bb']
        a,b=xy(x,z)
        horizontal=w['id'] in ['10','17','01','06','06B','07']
        dx=(-70 if x<0 else 70) if horizontal else 0
        dy=0 if horizontal else (-68 if z<0 else 68)
        if w['id']=='01':dx=-68;dy=-42
        if w['id']=='03':dy=0;dx=-65
        if w['id']=='04':dy=0;dx=65
        c=sky if x<-128 else fire if x>128 else gold
        u,v=a+dx,b+dy
        for color,width in [(night,7),(c,3)]:d.line([(a,b),(u,v)],color,width)
        d.ellipse((a-6,b-6,a+6,b+6),fill=c,outline=night,width=2)
        rad=32 if w['id']=='06B' else 25
        d.rounded_rectangle((u-rad,v-20,u+rad,v+20),radius=7,fill=night,outline=c,width=2)
        label(d,u,v+1,w['id'],25,c,a='mm')
    for x,s,c in [(313,'WEST   /   ZOH SHIA',sky),(840,'N     •     GUILD FORGE',gold),(1367,'EAST   /   GOGMAZIOS',fire)]:
        label(d,x,55,s,25,c,a='mm')
    d.line((68,899,160,899),mint,4)
    label(d,180,900,'Walkthrough',26,mint)
    label(d,840,944,'SOUTH GATE',23,gold,a='mm')
    x,y=1430,905
    for i in range(4):
        d.rectangle((x+i*16*scale,y,x+(i+1)*16*scale,y+8),fill=pearl if i%2==0 else '#7e8998')
    label(d,x+62,y-23,'64 BB',22,pearl,a='mm')
    return pic
def sheet(eye):
    names=['south','forge','west','east'] if eye else ['plan','grand','cloister','vault']
    titles=['South Gate','Forgemaster’s hearth','White sanctuary','Abyssal vault'] if eye else ['Bay plan','Three-wing cutaway','Alabaster cloister','Iron vault']
    captions=['Eight classic weapons  /  Guild crossing','01  •  Impact Violet  /  Five overdrive cores','08–12  /  Blazing Veiah','13–19  /  Promised Abyss'] if eye else ['16 BB per block  /  North up','South-east  /  Roof and near walls removed','West  /  Five reliquaries','East  /  Seven plinths and the Artian wall']
    page=Image.new('RGB',(W*2+104,H*2+368),night)
    d=ImageDraw.Draw(page)
    label(d,43,69,'Grand Armory',68,pearl,'Georgia')
    label(d,545,77,'III',41,gold,'Georgia')
    title='PLAYER SIGHTLINES     /     26 BB EYE HEIGHT' if eye else 'SANCTUARY PLAN     /     SPATIAL REVIEW'
    label(d,644,76,title,32,gold)
    label(d,page.width-42,76,'STAGE  01      •      '+('02' if eye else '01')+' / 02',27,sky,a='rm')
    d.line((42,122,page.width-42,122),'#7f6c50',2)
    for i,k in enumerate(names):
        pic=Image.open('Work/'+k+'.png')
        assert pic.size==(W,H)
        cam=read('Work/'+k+'.json')
        if k=='plan':pic=plan(pic)
        u=40+(i%2)*(W+24);v=142+(i//2)*(H+90)
        color=[gold,gold,sky,fire][i]
        d.rectangle((u,v,u+W,v+H+70),ink)
        d.rectangle((u,v,u+6,v+60),color)
        label(d,u+22,v+32,titles[i],35,pearl,'Georgia')
        label(d,u+W-16,v+34,captions[i],25,color,a='rm')
        page.paste(pic,(u,v+68))
    label(d,42,page.height-29,'BLOCKBENCH FREE     /     CPU PREVIEW     •     '+('Perspective  /  full geometry' if eye else 'Orthographic  /  sectional views'),22,sky)
    label(d,page.width-42,page.height-29,'20 WEAPONS     •     3 WINGS',22,gold,a='rm')
    name='eye_sightlines' if eye else 'layout_plan_and_wings'
    page.save('Preview/'+name+'.png')
    page.resize((1760,1195),Image.Resampling.LANCZOS).save('Work/'+name+'.jpg',quality=94)
sheet(False);sheet(True)
report['views']={k:read('Work/'+k+'.json') for k in ['plan','grand','cloister','vault','south','forge','west','east']}
report['pose_readback']=read('Preview/pose_readback.json')
report['min_silhouette_pct']=min(row['silhouette_pct'] for view in report['views'].values() for row in view['solo_comparison'].values())
Path('Preview/stage1_metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
