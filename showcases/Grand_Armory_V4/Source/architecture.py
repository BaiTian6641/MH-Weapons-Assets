"""A 16 BB ashlar grid. Every hall is drawn looking along local -Z."""
from core import *

# Offset, bearing, first and last floor edges, ribs at section changes.
HALLS={
 C:(0,0,0,-208,384,[-100,0,100,196,292,356]),
 W:(0,0,90,-512,-128,[-436,-336,-232,-148]),
 E:(0,0,-90,-768,-128,[-716,-632,-552,-472,-392,-312,-232,-148]),
 F:(-320,0,0,-416,-128,[-344,-256,-156]),
 B:(320,0,0,-416,-128,[-344,-256,-156])}
# post, voussoir, fillet, masonry, shadow, hanging, hearth, flagstone
ORDER={
 C:('oak','beam','gold','ash','coal','ruby','flame','paver'),
 W:('bone','marble','silver','pearl','obs','sapphire','wylk','lily'),
 E:('iron','blue','bronze','basalt','coal','indigo','flame','slate'),
 F:('obs','coal','gold','wine','basalt','ruby','dragon','slate'),
 B:('oak','teal','bronze','ash','coal','teal','thunder','paver')}
def at(d,k,u,y,v,yaw=0):
    x,z,r,*_=HALLS[d]
    dx,_,dz=rot(0,r,0)@[u,0,v]
    place(d,k,x+round(float(dx),6),y,z+round(float(dz),6),yaw+r)

def floor(d):
    _,_,_,start,end,_=HALLS[d]
    stone=ORDER[d][-1]
    for j in range(5):
        k=d+'_flag'+str(j)
        a=part(k)
        a(stone if j!=4 or d!=C else 'moss',0,-4,0,16,4,16)
    for j,m in enumerate(('runner','selvedge') if d==C else (stone,'marquetry' if d==W else 'brassline' if d in (E,F) else 'verdant')):
        part(d+'_path'+str(j))(m,0,-4,0,16,4,16)
    for u in range(-120,128,16):
        for v in range(start+8,end,16):
            j=(u*73+v*23+(u//16)*(v//16)*5)%5
            k=d+'_flag'+str(j)
            turn=(j%4)*90
            if abs(u)<32:
                k=d+'_path'+str(int(abs(u)>8))
                turn=180 if u<0 else 0
            at(d,k,u,0,v,turn)

def walls(d):
    post,beam,gold,wall,dark,cloth,fire,_=ORDER[d]
    _,_,_,start,end,_=HALLS[d]
    # Freestanding twin lancets with a solid lower dado and pierced upper lights
    k=d+'_lancet'
    a=part(k)
    for y,h,m in [(0,8,dark),(8,32,wall),(40,4,beam),(44,2,gold),(104,8,beam)]:
        a(m,0,y,0,32,h,16)
    for s in (-1,1):
        a(wall,13*s,46,0,6,58,16)
        a(post,10*s,46,6,3,39,4)
        a(post,6*s,82,6,4,22,4,tilt=s*23)
        for j in range(3):a(wall,(9-1.6*j)*s,86+6*j,0,2+3.2*j,6,12)
        a(beam,12*s,8,7,3,32,2)
    a(beam,0,46,0,2,54,5)
    a(gold,0,95,5,5,7,5)
    a(beam,0,75,0,20,3,6)
    if d==E:
        for x in (-6,6):a(post,x,46,0,3,49,4)
    for s in (-1,1):
        # Side wall panels, split at the crossing and transept doors
        v=start+16
        if d!=C:
            key=d+'_return'
            if key not in LIB:part(key)(wall,0,0,0,16,112,16)
            at(d,key,s*120,0,v+8)
            v+=16
        while v<end-(16 if d==C else 0):
            mid=v+16
            if d==C and -64<=v<64:
                v+=32
                continue
            if d in (W,E) and s==(1 if d==W else -1) and -384<=v<-256:
                v+=32
                continue
            if v+32> end-(16 if d==C else 0):
                key=d+'_return'
                if key not in LIB:part(key)(wall,0,0,0,16,112,16)
                at(d,key,s*120,0,v+8)
                break
            at(d,k,s*120,0,mid,-90*s)
            v+=32
        for x in (80,112):
            at(d,k,s*x,0,start+8)
            if d==C:at(d,k,s*x,0,end-8,180)
    if d in (C,F,B):
        portal=d+'_portal'
        a=part(portal)
        for s in (-1,1):
            a(wall,s*57,0,0,14,112,16)
            for y,w,h,m in [(0,16,8,dark),(8,10,58,post),(66,16,6,gold),(72,12,6,beam)]:
                a(m,s*44,y,0,w,h,16)
            for j,w in enumerate((14,18,25,34,44)):
                a(wall,(50-w/2)*s,78+j*6,0,w,6,10)
            for z in (-6,6):
                a(post,35*s,72,z,7,20,4,tilt=30*s)
                a(post,18*s,84,z,7,28,4,tilt=52*s)
                a(gold,42*s,68,z,9,5,4)
                a(fire,44*s,30,z,4,14,4)
        a(beam,0,108,0,100,4,16)
        a(gold,0,96,0,9,15,16)
        a(fire,0,91,0,5,6,6)
        if d==C:
            at(d,portal,0,0,376,180)
            for s in (-1,1):at(d,portal,120*s,0,0,-90*s)
        else:at(d,portal,0,0,-120)

def vault(d):
    post,beam,gold,wall,dark,cloth,fire,_=ORDER[d]
    _,_,_,start,end,ribs=HALLS[d]
    key=d+'_clerestory'
    a=part(key)
    length=16
    for s in (-1,1):
        for j in range(5):
            x=s*(120-16*j)
            a(beam if j%2==0 else post,x,112+8*j,0,16,10,length)
            a(gold if j in (0,4) else dark,x-s*7,112+8*j,0,2,3,length)
        a(beam,43*s,152,0,10,6,length)
    for v in range(start+8,end,16):at(d,key,0,0,v)
    if d==E:
        part('iron_crossbar')('iron',0,0,0,80,5,5)
        for v in range(start+16,end,16):
            if min(abs(v-t) for t in ribs)>9:at(d,'iron_crossbar',0,158,v)
    key=d+'_rib'
    a=part(key)
    for s in (-1,1):
        # Spring the arches inside the stepped soffit. Cluster shafts align with the ends.
        for y,w,h,m in [(0,12,6,dark),(6,10,6,beam),(12,12,2,gold),(14,8,70,post),(84,12,4,gold),(88,12,24,beam)]:
            a(m,s*106,y,0,w,h,14)
        for t in (-1,1):a(beam,103*s,14,t*6,4,70,3)
        a(post,s*91,94,0,20,9,12)
        a(gold,s*82,90,0,7,15,13)
        a(beam,s*82,83,0,5,8,6)
        a(post,s*93,74,0,6,27,8,tilt=s*40)
        for x,y,w,h,t in [(75,98,9,25,32),(57,115,9,27,53),(36,130,8,25,56),(14,142,8,28,60)]:
            a(post,s*x,y,0,w,h,10,tilt=s*t)
            a(gold,s*x,y-2,5,w*.34,h,2,tilt=s*t)
        for x,y in [(66,115),(46,133),(25,145)]:
            a(beam,x*s,y-4,0,10,9,12)
            a(gold,x*s,y-2,6,5,5,2,tilt=45)
        # Swallowtail standard with pierced spear motif
        for t in (-1,1):
            a(cloth,94*s,51,t*5,11,35,2)
            a(gold,94*s,85,t*5,13,2,4)
            a(gold,94*s,58,t*6.4,1.7,21,1)
            a(gold,94*s,69,t*6.4,5,5,1,tilt=45)
            a(cloth,97*s,47,t*5,5,5,2)
    a(gold,0,146,0,11,12,12)
    a(fire,0,142,0,6,5,6)
    for v in ribs:
        if (d==C and abs(v)<64) or (d in (W,E) and -392<v<-248):
            # Portal carries a transverse arch in place of the normal pair of piers.
            alt=key+'_bridge'
            if alt not in LIB:
                LIB[alt]=[dict(e,faces={}) for e in LIB[key] if e['origin'][1]>=96]
                for s in (-1,1):
                    e=cube(beam,[s*106,107,0],[12,10,14])
                    e['_mat']=beam
                    LIB[alt].append(e)
            at(d,alt,0,0,v)
        else:at(d,key,0,0,v)
    k=d+'_pendant'
    a=part(k)
    a('iron',0,-21,0,2,21,2)
    for y in [-6,-13,-20]:a(gold,0,y,0,4,2,4)
    for y,w,h,m in [(-25,9,4,beam),(-37,7,12,fire),(-40,10,3,gold),(-44,5,4,dark),(-46,3,2,gold)]:
        a(m,0,y,0,w,h,w)
    for x in (-4,4):
        for z in (-4,4):a(post,x,-37,z,2,12,2)
    for v in ribs:
        for s in (-1,1):at(d,k,46*s,129,v)

def apse(d):
    post,beam,gold,wall,dark,cloth,fire,_=ORDER[d]
    z=HALLS[d][3]+8
    k=d+'_reredos'
    a=part(k)
    a(wall,0,0,-5,128,112,6)
    a(dark,0,0,-1,96,91,2)
    for s in (-1,1):
        for x in (49,59):
            a(post,s*x,0,2,8,112,10)
            for y in (6,58,90,105):a(gold,s*x,y,2,9,4,12)
        for j in range(5):
            x=42-8*j
            a(beam,s*x,89+j*6,1,12,9,9)
            a(gold,s*x,87+j*6,6,10,2,3)
            a(post,s*x,98+j*6,0,4,18,6)
        a(cloth,s*38,9,2,10,74,4)
        a(gold,s*38,65,5,7,7,3,tilt=45)
        a(fire,s*38,67,7,3,3,2,tilt=45)
    a(gold,0,115,2,14,14,9,tilt=45)
    a(fire,0,118,6,8,8,4,tilt=45)
    if d!=C:
        # An eight-pointed reliquary crown, inset against the tall quiet panel
        for j in range(8):
            r=math.radians(j*45)
            x=math.sin(r);y=math.cos(r)
            a(gold,18*x,67+18*y,3,5,13,4,tilt=-j*45)
            a(beam,13*x,69+13*y,5,8,9,4,tilt=-j*45)
        a(gold,0,64,4,17,17,5,tilt=45)
        a(fire,0,67,7,11,11,2,tilt=45)
        for s in (-1,1):
            for j in range(3):
                x=s*(12+j*8)
                a(beam,x,5,2,6,47-j*7,4)
                a(fire,x,13,4,2,32-j*7,2)
    at(d,k,0,0,z)

def champions():
    # A shared stepped dais, two high-back thrones and a lower arc of working engines.
    a=part('victory_dais')
    a('basalt',0,0,0,184,4,68)
    a('gold',0,4,0,182,1,66)
    a('coal',0,5,0,180,3,64)
    for j in range(3):
        a('ash',0,0,37+j*6,166-12*j,6-2*j,6)
        a('gold',0,5-2*j,39+j*6,166-12*j,1,2)
        a('runner',0,6-2*j,37+j*6,32,.1,6)
    place(C,'victory_dais',0,0,-151)
    for hand in (-1,1):
        mirror=hand>0
        k='auric_mirror' if mirror else 'forge_cathedra'
        a=part(k)
        field='obs' if mirror else 'iron'
        metal='gold' if mirror else 'bronze'
        light='wylk' if mirror else 'flame'
        a(field,0,0,-3,72,78,6)
        for j in range(5):
            a(field,0,78+6*j,-3,66-12*j,6,6)
        for s in (-1,1):
            a(metal,s*34,0,1,4,78,5)
            a('gold',s*29,8,1,2,68,4)
            a('iron',s*38,0,0,5,85,9)
            for y in (0,17,62,77):
                a(metal,36*s,y,1,9,5,10)
            for j in range(5):
                a(metal,s*(31-6*j),76+6*j,1,8,6,5)
            if mirror:
                for j in range(3):
                    a('blue',s*(16+4*j),6,1,4,74-7*j,2)
                for y in (14,64):
                    a('gold',26*s,y,4,7,7,4,tilt=45)
                    a(light,26*s,y+2,6,3,3,2,tilt=45)
                    for t in (-1,1):
                        a('gold',25*s,y+2+7*t,4,3,9,3,tilt=-s*t*32)
                        a(metal,21*s,y+2+11*t,4,5,3,3)
            else:
                for j in range(4):
                    a('coal',s*(17+j*4),0,1,3,69-j*4,3)
                    a(metal,s*(17+j*4),64-j*4,3,4,4,4)
                a('ruby',s*24,12,3,6,42,3)
        for j in range(-2,3):
            a(metal,j*7,95-abs(j)*5,2,5,15-abs(j)*2,6,tilt=-j*12)
        a('gold',0,88,3,15,15,4,tilt=45)
        a(light,0,92,6,7,7,3,tilt=45)
        place(C,k,44*hand,8,-176)
    a=part('hearth_arc')
    for j,m in enumerate(('impact','flame','dragon','thunder','ice')):
        u=(j-2)*16
        z=-(j-2)**2*2
        h=6+abs(j-2)*2
        a('iron',u,0,z,16,h,15)
        a('bronze',u,h-2,z,16,1,16)
        a('gold',u,1.2,z+7,5,5,2,tilt=45)
        a(m,u,2,z+8,3,3,2,tilt=45)
        for t in (-1,1):
            a('iron',u+t*6.5,h,z,2,7,9)
            a('bronze',u+t*6.5,h+7,z,2,2,10)
        place(C,'core_'+CORES[j],-44+u,8+h,-127+z)
    place(C,'hearth_arc',-44,8,-127)

def spectrum():
    a=part('artian_high_altar')
    for y,w,h,m in [(0,132,5,'basalt'),(5,124,4,'bronze'),(9,120,12,'iron'),(21,124,3,'gold')]:
        a(m,0,y,0,w,h,28)
    for j,m in enumerate(('flame','impact','thunder','ice','poison')):
        x=(j-2)*23
        h=44-abs(j-2)*7
        a('bronze',x,24,0,21,5,22)
        a('coal',x,29,0,18,h,16)
        for s in (-1,1):
            a('iron',x+s*8,29,7,4,h,7)
            a('gold',x+s*5,24+h,8,3,11,4,tilt=s*37)
        a(m,x,33,8,10,h-7,4)
        a('gold',x,36,11,9,9,3,tilt=45)
        a(m,x,38,13,5,5,2,tilt=45)
        a('bronze',x,29+h,0,20,4,19)
        a(m,x,33+h,0,9,9,8,tilt=45)
    at(E,'artian_high_altar',0,0,-722)
    for j,m in enumerate(('flame','impact','thunder','ice','poison')):
        a=part('brazier_'+ARTIAN[j])
        for y,w,h,mat in [(0,13,4,'coal'),(4,10,2,'bronze'),(6,6,15,'iron'),(21,12,3,'bronze'),(24,14,3,'coal'),(27,11,2,m)]:
            a(mat,0,y,0,w,h,w)
        for s in (-1,1):
            a(m,s*3,28,0,4,9,5,tilt=s*17)
            a('bronze',s*6,24,0,3,8,4,tilt=-s*17)
        a(m,0,29,0,4,14,4,tilt=-10)

def shell():
    for d in ZONES:
        floor(d)
        walls(d)
        vault(d)
        apse(d)
    champions()
    spectrum()
