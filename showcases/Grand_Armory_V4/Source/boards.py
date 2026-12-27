"""Typeset the two Stage 1 boards from the fast renderer's ID and colour passes."""
from core import *
from PIL import ImageDraw, ImageFont
from functools import lru_cache

def read(path):return json.loads(Path(path).read_bytes())
meta=read('Guide/scene_manifest.json')
report=read('Preview/stage1_metrics.json')
night='#101520'
panel='#202937'
ivory='#fff1d7'
muted='#bac8d7'
gold='#f3c575'
mint='#6ef3cb'
colors={C:gold,W:'#a6daff',E:'#ff9963',F:'#ffa9ba',B:'#73ded1'}
names={C:'Champion Nave',W:'Alabaster & Frost',E:'Gogmazios Vault',F:'Forbidden Legends',B:'Wilds Frontier'}
@lru_cache(None)
def font(n,face):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/'+face+'.ttf',n)
def text(d,x,y,s,size,color=ivory,face='Arial Bold',anchor='lm'):
    d.text((x,y),s,font=font(size,face),fill=color,anchor=anchor)
def canvas(height,eye):
    page=Image.new('RGB',(3960,height),night)
    d=ImageDraw.Draw(page)
    text(d,50,77,'Grand Armory IV',87,ivory,'Georgia')
    text(d,854,86,'PLAYER SIGHTLINES    /    26 BB EYE HEIGHT' if eye else 'FLOOR PLAN    /    SECTIONAL VIEWS',36,gold)
    text(d,3908,86,'STAGE  01       •       '+('02' if eye else '01')+'   /   02',31,muted,anchor='rm')
    d.line((48,148,3912,148),'#8c7656',3)
    text(d,48,height-50,'BLOCKBENCH FREE      /      '+('Perspective     •     Full scene' if eye else 'Orthographic     •     Roof and foreground masonry removed'),30,muted)
    text(d,3912,height-50,'38 MASTERS      /      5 FLAME CORES      /      1 : 1',30,gold,anchor='rm')
    return page
def panel_view(page,key,zone,title,caption,x,y,width=1920):
    pic=Image.open('Work/'+key+'.png')
    if width!=pic.width:pic=pic.resize((width,round(pic.height*width/pic.width)),Image.Resampling.LANCZOS)
    d=ImageDraw.Draw(page)
    color=colors[zone]
    d.rectangle((x,y,x+width-1,y+86),fill=panel)
    d.rectangle((x,y,x+9,y+86),fill=color)
    text(d,x+32,y+43,title,44,ivory,'Georgia')
    text(d,x+width-24,y+46,caption,30,color,anchor='rm')
    page.paste(pic,(x,y+86))
def save(page,key):
    page.save('Preview/'+key+'.png')
    page.thumbnail((1740,1820),Image.Resampling.LANCZOS)
    page.save('Work/'+key+'.jpg',quality=96)
def plan():
    pic=Image.open('Work/plan.png').convert('RGB')
    d=ImageDraw.Draw(pic)
    scale=pic.width/(1280*1.08)
    def xy(x,z):return round(pic.width*.5+(x-128)*scale),round(pic.height*.5+(z+16)*scale)
    trace=[xy(*p) for p in route]
    for w,c in ((13,night),(6,mint)):d.line(trace,c,w,joint='curve')
    for x,z in [route[j] for j in (0,1,2,4,6,9,11)]:
        a,b=xy(x,z)
        d.ellipse((a-11,b-11,a+11,b+11),mint,night,4)
    for m in meta['weapons']:
        x,z,i,zone=m['x_bb'],m['z_bb'],m['id'],m['wing']
        a,b=xy(x,z)
        if zone==C:dx,dy=(106 if x>0 else -106),0
        elif zone in (W,E):dx,dy=0,(-89 if z<0 else 89)
        else:dx,dy=(95 if x>0 and x>320 or x<0 and x>-320 else -95),0
        if i in ('01','37'):dx,dy=0,-90
        if i=='33':dx,dy=-92,0
        if i=='30':dx,dy=93,0
        u,v=a+dx,b+dy
        color=colors[zone]
        for col,w in [(night,9),(color,4)]:d.line((a,b,u,v),col,w)
        d.ellipse((a-8,b-8,a+8,b+8),color,night,3)
        r=46 if i=='06B' else 35
        d.rounded_rectangle((u-r,v-27,u+r,v+27),radius=9,fill=night,outline=color,width=3)
        text(d,u,v+1,i,34,color,anchor='mm')
    for x,y,s,zone in [(472,48,'NW   /   FORBIDDEN LEGENDS',F),(1714,48,'NE   /   WILDS FRONTIER',B),
                       (1095,340,'CHAMPION NAVE',C),(460,1242,'WEST   /   ALABASTER & FROST',W),
                       (2050,1242,'EAST   /   GOGMAZIOS VAULT',E),(1095,1692,'SOUTH PORTAL',C)]:
        text(d,x,y,s,33,colors[zone],anchor='mm')
    text(d,1095,400,'01   +   37',31,muted,anchor='mm')
    d.polygon([(2410,147),(2384,225),(2410,208),(2436,225)],fill=ivory)
    text(d,2410,110,'N',38,anchor='mm')
    d.line((140,1486,277,1486),mint,6)
    text(d,300,1486,'Tested player route',35,mint)
    text(d,140,1554,'48 BB clear   /   16 BB per block',33,muted)
    for j in range(8):
        d.rectangle((2080+16*j*scale,1515,2080+16*(j+1)*scale,1531),ivory if j%2==0 else '#738397')
    text(d,2080,1475,'128 BB',32)
    return pic

def directory(page):
    x=2760
    d=ImageDraw.Draw(page)
    d.rectangle((x,178,3911,1913),fill=panel)
    y=240
    lookup={w['id']:w for w in MANIFEST}
    for zone in ZONES:
        c=colors[zone]
        rows=[m for m in meta['weapons'] if m['wing']==zone]
        text(d,x+40,y,names[zone],44,c,'Georgia')
        text(d,3872,y+4,str(len(rows)).zfill(2),35,c,anchor='rm')
        d.line((x+40,y+39,3870,y+39),'#566374',2)
        y+=82
        for j,m in enumerate(rows):
            i=m['id']
            model=lookup[i]
            u=x+40+(j%2)*550
            v=y+(j//2)*55
            tag=model['monster']+' '+model['folder'].split('_')[-1]
            if i=='01':tag='Wyvern Ignition'
            if i=='37':tag='Shatterseal GS'
            if zone==E:tag=model['weapon_class']+'   /   '+m['variant'].split('_')[0].title()
            text(d,u,v,i,32,c)
            text(d,u+85,v,tag,31,ivory)
        y+=55*((len(rows)+1)//2)+34
def plates():
    page=canvas(4120,False)
    page.paste(plan(),(48,178))
    directory(page)
    panel_view(page,'grand',C,'Grand Crossing','NAVE    /    08',48,1938)
    panel_view(page,'vault',E,'Artian high altar','EAST    /    14',1992,1938)
    for j,(k,zone,cap) in enumerate([('cloister',W,'WEST    /    07'),('forbidden',F,'NW    /    05'),('frontier',B,'NE    /    04')]):
        panel_view(page,k,zone,names[zone],cap,48+1296*j,3168,1272)
    save(page,'layout_plan_and_wings')
    page=canvas(3940,True)
    for j,(k,zone,title,cap) in enumerate([
        ('south',C,'South portal','Classic colonnade   /   North high apse'),
        ('forge',C,'World × Wilds','01   Wyvern Ignition      +      37   Shatterseal'),
        ('west',W,'Alabaster & Frost','Zoh Shia   /   Velkhana   /   Malzeno'),
        ('east',E,'Gogmazios Vault','14 classes   /   Five Artian elements'),
        ('legends',F,'Forbidden Legends','Northwest   /   The Evil Eye'),
        ('wilds',B,'Wilds Frontier','Northeast   /   The Arkveld pair')]):
        panel_view(page,k,zone,title,cap,48+1944*(j%2),178+1230*(j//2))
    save(page,'eye_sightlines')

def east_details():
    page=Image.new('RGB',(3960,2816),night)
    d=ImageDraw.Draw(page)
    text(d,50,77,'Grand Armory IV',87,ivory,'Georgia')
    text(d,854,86,'GOGMAZIOS VAULT    /    THE FOURTEEN CLASSES',36,gold)
    text(d,3908,86,'STAGE  01       •       AISLE STUDY',31,muted,anchor='rm')
    d.line((48,148,3912,148),'#8c7656',3)
    elements={'fire_blast':'#ff9963','dragon_violet':'#dea1ff','thunder_gold':'#ffda79','ice_cyan':'#87deff','poison_green':'#9adf99'}
    report['east_aisle_views']={}
    for j in range(15):
        x=48+j%5*776
        y=178+j//5*854
        key='bay_%d'%(j+13) if j<14 else 'high_altar'
        report['east_aisle_views'][key]=read('Work/'+key+'.json')
        if j<14:
            m=meta['weapons'][j+13]
            title=m['id']+'    '+MANIFEST[j+13]['weapon_class']
            caption=m['variant'].replace('_',' ').title()
            c=elements[m['variant']]
        else:
            title,caption,c='High altar','Artian spectrum',gold
        d.rectangle((x,y,x+759,y+70),panel)
        d.rectangle((x,y,x+7,y+70),c)
        text(d,x+24,y+36,title,33,ivory,'Georgia')
        text(d,x+740,y+36,caption,26,c,anchor='rm')
        page.paste(Image.open('Work/'+key+'.png').resize((760,760),Image.Resampling.LANCZOS),(x,y+70))
    text(d,48,2764,'26 BB EYE HEIGHT     /     Full scene from the centre aisle',30,muted)
    text(d,3912,2764,'14 MASTERS      /      5 ELEMENTS',30,gold,anchor='rm')
    save(page,'east_vault_details')

route=report['walkthrough']['route_xz_bb']
report['views']={k:read('Work/'+k+'.json') for k in ['plan','grand','cloister','vault','forbidden','frontier','south','forge','west','east','legends','wilds']}
rows=[row for view in report['views'].values() for row in view['solo_comparison'].values()]
report['min_silhouette_pct']=min(r['silhouette_pct'] for r in rows)
assert set(report['views']['plan']['visible_pixels'])=={m['id'] for m in MANIFEST}
plates()
east_details()
sightlines={}
for view in list(report['views'].values())+list(report['east_aisle_views'].values()):
    for i,row in view['solo_comparison'].items():
        if row['border_px']>0:sightlines[i]=max(sightlines.get(i,0),row['silhouette_pct'])
assert len(sightlines)==38
report['best_silhouette_pct_by_master']=sightlines
Path('Preview/stage1_metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
