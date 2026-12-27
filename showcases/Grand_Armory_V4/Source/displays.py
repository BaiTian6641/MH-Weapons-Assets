"""Curatorial layout. X across each hall, Z toward the visitor."""
from architecture import *

# ID : local X, local Z, yaw, deck height, gap
BAYS={
 '01':(-44,-156,0,22,7),'37':(44,-156,0,15,6),
 '02':(-78,270,40,10,4),'05':(78,270,-40,10,4),
 '03':(-67,181,77,17,6),'04':(67,181,-32,10,4),
 '06':(-56,87,16,11,4),'06B':(56,87,-18,11,5),
 '08':(-76,-195,43,9,4),'09':(76,-195,-43,9,4),
 '11':(-64,-272,28,11,4),'12':(64,-272,-24,12,5),
 '28':(-56,-391,17,12,4),'10':(56,-391,-18,12,4),
 '33':(0,-451,0,16,6),
 '27':(-76,-203,37,15,5),'29':(76,-203,-40,10,5),
 '31':(-57,-298,21,10,4),'32':(57,-298,-21,10,4),
 '30':(0,-362,0,17,6),
 '07':(-73,-204,36,12,5),'36':(73,-204,-36,12,5),
 '34':(-56,-319,18,13,4),'35':(56,-319,-18,10,5)}
for side,ids in [(-1,[19,15,13,23,21,16,25]),(1,[14,26,18,20,24,22,17])]:
    for j,i in enumerate(ids):
        u=[76,70,66,65,61,56,51][j]
        if i in (18,23):u=61
        v=[190,267,386,461,536,611,686][j]
        yaw=[50,38,28,24,19,15,12][j]
        BAYS[str(i)]=(side*u,-v,-side*yaw,10+j+{16:30,20:23,21:14,22:30,23:5,25:6}.get(i,0),4)

def stand(m,parts):
    i,d=m['id'],m['wing']
    post,beam,gold,wall,dark,cloth,light,_=ORDER[d]
    x,v,yaw,h,gap=BAYS[i]
    master=i in ('01','37')
    k='stand_'+m['folder']
    a=part(k)
    active=[e for e in parts if e['visibility']]
    lo,hi=bounds(active)
    w=60 if master else max(30,min(62,math.ceil(hi[0])*2+5))
    depth=max(22,math.ceil(hi[2])*2+8)
    if i in ('18','23'):
        depth-=4
        w-=6
    if d==E:
        light=['flame','impact','thunder','ice','poison'][ARTIAN.index(m['variant'])]
        at(d,'brazier_'+m['variant'],np.sign(x)*88,0,v-(43 if i=='23' else 24 if i=='15' else 36))
    base='obs' if i=='37' else 'iron' if i=='01' else post if d==C else wall
    a('basalt' if d==C else dark,0,0,0,w,2,depth)
    a(base,0,2,0,w-3,h-5,depth-3)
    a(gold,0,h-3,0,w-2,1,depth-2)
    a(beam if not master else base,0,h-2,0,w,2,depth)
    a(gold,0,h/2-2,depth/2-.5,5,4,2,tilt=45)
    a(light,0,h/2-1,depth/2+.6,2,2,.6,tilt=45)
    for s in (-1,1):
        u=s*(w/2-4)
        a(dark,u,2,depth/2-2,4,h-4,4)
        a(gold,u,h-4,depth/2,2,2,1)
        if h>=25:
            a('iron',u*.68,3,depth/2-1,3,h-7,3)
            a('bronze',u*.68,h-10,depth/2,4,4,2,tilt=45)
            a('bronze',u*.68,6,depth/2,4,4,2,tilt=45)
        if master:
            a(gold,u,h,0,7,3,10)
            a('obs',u,h+3,0,5,6,6)
            a(gold,u,h+9,0,6,2,7)
            a('wylk' if i=='37' else 'flame',u,h+11,0,4,4,4,tilt=45)
            for j in range(3):
                a(gold,u-s*(j*4+5),3+j*2,depth/2-1,5,2,2)
    # Contact pads touch the first solid along each rear or vertical sweep.
    c,axes=obb(active)
    vol=np.prod(np.linalg.norm(axes,axis=2),axis=1)
    for j in range(2):
        target=[0,hi[1]*(.32+j*.37)] if i=='37' else [(-1 if j==0 else 1)*hi[0]*.42,hi[1]*(.17+.32*j)]
        idx=np.argmin(np.linalg.norm(c[:,:2]-target,axis=1)-np.minimum(2,vol**.333))
        xx,yy,zz=c[idx]
        if j==0 and i!='37':
            hit=first_hit(active,[xx,0,zz],[2,1,2],1)
            a('iron',xx,h,zz,2,gap+hit,2,'fork')
            a(gold,xx,h,zz,3,2,3)
        else:
            end=first_hit(active,[xx,yy,0],[2,2,1],2)
            back=lo[2]-2
            a(base,xx,h,back,2,gap+yy+1,2,'stanchion')
            a('iron',xx,h+gap+yy-1,(end+back)/2,2,2,end-back,'saddle_'+str(j))
            a(gold,xx,h+gap+yy-1.5,back,3,3,2.5)
    y=8 if master else 0
    at(d,k,x,y,v,yaw)
    at(d,'weapon_'+m['folder'],x,y+h+gap,v,yaw)

def layout():
    shell()
    records={}
    for i,m in enumerate(MANIFEST):
        parts,paths,info,bb=pose(i)
        k='weapon_'+m['folder']
        LIB[k]=parts
        records[k]=(m,info)
        stand(m,parts)
    for v in CORES:
        parts,paths,info,bb=pose(0,v)
        k='core_'+v
        LIB[k]=parts
        m=MANIFEST[0]
        records[k]=(dict(m,id=v,bbmodel=variant(m,v),variant=v,cubes=len(parts),
                         textures_dir=m['textures_dir_rel']+'/Variants/'+v),info)
    return records
if __name__=='__main__':
    layout()
    audit([(n,k,items) for d,n,k,p,items in instances()])
