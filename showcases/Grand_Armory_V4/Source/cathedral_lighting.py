"""Camera, bounce and practical light paths for the cathedral."""
import numpy as np
import math

TINT={'flame':(.95,.39,.075),'impact':(.53,.088,.98),'thunder':(.99,.71,.083),
      'ice':(.09,.72,1),'poison':(.10,.95,.26),'dragon':(.96,.055,.17),'wylk':(.48,.63,1)}
JETS={'impact_violet':(.72,.32,1),'01':(.77,.46,1),'dragon_abyss':(.96,.085,.23),
      'ice_cryo':(.21,.79,1),'thunder_arc':(1,.76,.13),'fire_blast':(.95,.32,.075)}
def emission_split(node,feed,outputs,bs,out,slot,variant,spec,jet):
    if 'transmission' in outputs:
        feed(outputs['transmission'],bs.inputs['Transmission Weight'])
        bs.inputs['IOR'].default_value=1.31
    if variant=='Mercury':
        for ch,low,high in [('metallic',.75,.92),('roughness',.12,.35)]:
            adjust=node('MapRange',ch+' polish',55,860 if ch=='metallic' else 590)
            adjust.inputs['To Min'].default_value=low;adjust.inputs['To Max'].default_value=high
            feed(outputs[ch],adjust.inputs[0]);feed(adjust.outputs[0],bs.inputs[ch.capitalize()])
    emission=outputs['emissive']
    if slot==1 or jet:
        tint=TINT[variant] if slot==1 else JETS[spec['name'].split()[0]]
        pigment=node('VectorMath','Jewel absorption',-245,-860)
        pigment.operation='MULTIPLY';pigment.inputs[1].default_value=tint
        feed(emission,pigment.inputs[0]);emission=pigment.outputs[0]
    visible,indirect=(1.72,4.65) if slot==1 else (1.8,5.05) if jet else (2.05,4.4)
    path=node('LightPath','Ray type',80,-510)
    mix=node('MixShader','Camera and bounce',770,-310)
    feed(path.outputs['Is Camera Ray'],mix.inputs[0])
    for index,label,strength in [(1,'Indirect radiance',indirect),(2,'Camera radiance',visible)]:
        branch=node('Emission',label,435,-360*index)
        feed(emission,branch.inputs['Color'])
        branch.inputs['Strength'].default_value=strength
        feed(branch.outputs[0],mix.inputs[index])
    add=node('AddShader','Reflected and emitted',1000,250)
    feed(bs.outputs[0],add.inputs[0]);feed(mix.outputs[0],add.inputs[1])
    out.location=(1210,250);feed(add.outputs[0],out.inputs['Surface'])

def node(t,kind,label,x,y):
    n=t.nodes.new('ShaderNode'+kind)
    n.name=n.label=label;n.location=(x,y);return n
def connect(tree,src,dst):tree.links.new(src,dst)
def ramp(t,name,x,y,stops,interpolation='LINEAR'):
    n=node(t,'ValToRGB',name,x,y)
    r=n.color_ramp;r.interpolation=interpolation
    r.elements.remove(r.elements[1])
    for j,(at,rgb) in enumerate(stops):
        el=r.elements.new(at) if j else r.elements[0]
        el.position=at;el.color=(*rgb,1)
    return n
def sky(sc,studio):
    t=sc.world.node_tree;t.nodes.clear()
    uv=node(t,'TexCoord','Sky direction',-1010,40)
    axis=node(t,'SeparateXYZ','Horizon',-780,40)
    # Orthographic rays are parallel. Window Y gives the studio its vertical falloff.
    connect(t,uv.outputs['Window' if studio else 'Generated'],axis.inputs[0])
    stops=([(0,(.012,.019,.035)),(.55,(.033,.053,.093)),(1,(.081,.117,.187))] if studio else
        [(0,(.67,.303,.125)),(.115,(.37,.19,.21)),(.285,(.155,.125,.275)),(.54,(.05,.062,.218)),(1,(.015,.019,.094))])
    gradient=ramp(t,'Slate sweep' if studio else 'Amber to indigo',-560,60,stops,'EASE')
    connect(t,axis.outputs['Y' if studio else 'Z'],gradient.inputs[0])
    path=node(t,'LightPath','Sky visibility',-485,-300)
    mix=node(t,'MixRGB','Independent sky fill',-210,60)
    mix.inputs[1].default_value=(.152,.198,.285,1) if not studio else (.058,.086,.14,1)
    connect(t,path.outputs['Is Camera Ray'],mix.inputs[0]);connect(t,gradient.outputs[0],mix.inputs[2])
    bg=node(t,'Background','Studio slate' if studio else 'Twilight',50,60)
    connect(t,mix.outputs[0],bg.inputs[0])
    out=node(t,'OutputWorld','World Output',300,60);connect(t,bg.outputs[0],out.inputs['Surface'])
    sc.world['sky']='slate' if studio else 'twilight'

def illuminate(light,manifest,xyz,WEPS,groups,idx):
    amber=(1,.365,.097);honey=(1,.718,.42);ice=(.53,.76,1);pearl=(1,.86,.65)
    light('Open ridge sunset','SUN',(-57,212,-43),1.58,(1,.81,.58),3,(0,0,0))
    for z in [-123,-22,92,210,311]:
        light('Nave bounce','AREA',(-9,126,z),265,honey,4.8,(0,9,z+14))
    for g,(d,n,w) in enumerate(idx['groups']):
        if 'pendant' in n or 'brazier' in n:
            a=xyz[groups==g].mean((0,1))
            if 'pendant' in n:
                light(n,'POINT',(a[0],84,a[2]),12,ice if d.startswith('Alabaster') else amber,.33)
            else:
                color=next(idx['finishes'][j] for j in np.flatnonzero(groups==g) if idx['finishes'][j])
                light(n,'POINT',(a[0],46,a[2]),15,TINT[color],.30,pulse=True)
    for m in manifest['flame_cores']:
        light(m['id']+' spill','POINT',(m['x_bb'],m['y_bb']+17,m['z_bb']+6),3.2,JETS[m['id']],.24,pulse=True)
    light('Receiver brass return','AREA',(-17,70,-104),43,pearl,1.65,(-44,51,-154))
    light('Afterburner violet spill','POINT',(-63,83,-145),5,(.54,.16,1),.29)
    # Reflection of the altar camera about the +Z mirror face, tall narrow strip.
    glint=light('37 Mercury catchlight','AREA',(65,70,-101),36,(.85,.93,1),.33,(44,57,-156))
    glint.data.shape='RECTANGLE';glint.data.size_y=2.7
    glint.data.spread=math.radians(55)
    for x in [-183,-309,-426]:
        light('Porcelain skylight','AREA',(x,118,-18),175,(.82,.915,1),4.2,(x-13,15,4))
        light('Ivory return','AREA',(x,55,89),46,(.72,.84,1),2.8,(x,26,0))
    for x in [189,307,423,548,674]:
        light('Indigo vent','AREA',(x,128,0),180,(.445,.66,1),3.6,(x-7,35,0))
    for x in [-320,320]:
        for z in [-186,-312]:
            light('Transept skylight','AREA',(x,120,z),235,ice if x<0 else honey,4.3,(x,10,z-10))
    for j,c in enumerate(('flame','impact','thunder','ice','poison')):
        light('Artian '+c,'POINT',(704,51,(j-2)*23),7,TINT[c],.33)
    for m in manifest['weapons']:
        w=m['id'];a=math.radians(m['yaw_deg'])
        P=xyz[WEPS[w]]
        target=.5*(P.min((0,1))+P.max((0,1)))
        forward=np.array([math.sin(a),0,math.cos(a)]);right=np.array([math.cos(a),0,-math.sin(a)])
        def offset(dx,dy,dz):return target+right*dx+forward*dz+[0,dy,0]
        if m['wing']=='Gogmazios_Vault' or w in ('30','31'):
            light(w+' Amber rim','SPOT',offset(24,29,-13),101,(1,.46,.14),.24,target,75)
            light(w+' Steel rim','SPOT',offset(-25,22,30),141,(.53,.77,1),.28,target,68)
            light(w+' Silver edge','AREA',offset(21,15,29),56,(.64,.81,1),1.75,target)
        elif m['wing']=='Alabaster_Frost':
            light(w+' Ivory rim','AREA',offset(19,24,-21),45,pearl,1.25,target)
            light(w+' Porcelain','SPOT',offset(-13,33,30),53,ice,.36,target,60)
        else:
            light(w+' Gallery key','AREA',offset(-16,29,33),48,(1,.83,.63),1.45,target)
            light(w+' Tempered edge','AREA',offset(18,22,-16),36,ice,1.3,target)
    fills=[]
    for name,x,z,size,power in [('East',440,45,14,1560),('NW',-330,-240,8,780)]:
        ob=light('Diorama '+name,'AREA',(x,192,z),power,(.63,.77,1),size,(x,22,z-45))
        ob.hide_render=ob.hide_viewport=True
        fills.append(ob)
    return fills
