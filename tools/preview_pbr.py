"""Optional NumPy material proof for the static Emberwatch showcase.

Use the supplied previewer's cube winding and UVs. Rasterize orthographic
quads into a depth buffer, then shade in linear light with GGX and shadow
maps. The studio environment and lamp spill are approximations.
"""
import importlib.util
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


def dot(a, b):
    return (a*b).sum(-1, keepdims=True).clip(0, 1)


def camera(direction, quads, width, height, margin):
    gaze = unit(np.array(direction, float))
    right = unit(np.cross([0,1,0], gaze))
    basis = np.array([right, np.cross(right, gaze), gaze]).T
    p = np.vstack([q[0] for q in quads]) @ basis
    center = (p.max(axis=0)+p.min(axis=0))/2
    scale = min(np.array([width,height])/np.ptp(p[:,:2],axis=0))/margin
    matrix = basis * [scale,scale,1]
    offset = [width/2,height/2,0] - center*[scale,scale,1]
    return matrix, offset


def raster(quads, view, width, height, depth_only=False):
    matrix, offset = view
    depth = np.full((height,width), -np.inf)
    if not depth_only:
        hit = np.zeros((height,width,14), np.float32)
    for verts, uv, _ in quads:
        p = verts @ matrix + offset
        dv, du = p[1]-p[0], p[3]-p[0]
        det = du[0]*dv[1]-du[1]*dv[0]
        if det <= 1e-7:
            continue
        x0,y0 = np.maximum(0, np.floor(p[:,:2].min(0)).astype(int))
        x1,y1 = np.minimum([width,height], np.ceil(p[:,:2].max(0)).astype(int))
        y,x = np.ogrid[y0:y1,x0:x1]
        x, y = x+.5-p[0,0], y+.5-p[0,1]
        a, b = (dv[1]*x-dv[0]*y)/det, (du[0]*y-du[1]*x)/det
        z = p[0,2] + a*du[2] + b*dv[2]
        rect = depth[y0:y1,x0:x1]
        mask = (a>=0) & (b>=0) & (a<=1) & (b<=1) & (z>rect)
        rect[mask] = z[mask]
        if depth_only or not mask.any():
            continue
        a,b = a[mask,None],b[mask,None]
        u,v = verts[3]-verts[0],verts[1]-verts[0]
        pixels = np.array(uv[0]) + np.minimum(.999999,np.hstack([a,b]))*(np.subtract(uv[2],uv[0]))
        hit[y0:y1,x0:x1][mask] = np.hstack([verts[0]+u*a+v*b,np.floor(pixels),
            np.broadcast_to(np.r_[unit(u),-unit(v),unit(np.cross(v,u))], (len(a),9))])
    if depth_only:
        return depth
    mask = np.isfinite(depth)
    return mask, hit[mask]


def visibility(quads, points, geo, direction):
    size = 1024
    matrix, offset = camera(direction, quads, size, size, 1.07)
    depth = raster(quads, (matrix,offset), size, size, True)
    p = (points+geo*.14) @ matrix + offset
    # Four depth comparisons keep thin shadow edges stable.
    xy = p[:,:2]-.5
    x, y = xy.astype(int).T
    u, v = xy.T - [x,y]
    light = np.zeros(len(points))
    for i,wx in enumerate((1-u,u)):
        for j,wy in enumerate((1-v,v)):
            light += wx*wy*(p[:,2] >= depth[y+j,x+i]-.065)
    return light[:,None]


def shade(quads, data, view, maps, lamp):
    p = data[:,:3]
    x,y = data[:,3:5].astype(int).T
    frame = data[:,5:].reshape(-1,3,3)
    geo = frame[:,2]
    def sample(k):
        return maps[k][y,x].astype(np.float32)/255
    normal = unit(np.einsum('ni,nij->nj',2*sample('normal')-1,frame))
    def linear(c):
        return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
    base = linear(sample('albedo')[:,:3])
    r = sample('roughness')[:,None]
    metal = sample('metallic')[:,None]
    emission = linear(sample('emissive'))
    sky = .5+.5*normal[:,1:2]
    f0 = .04*(1-metal) + metal*base
    diffuse = (1-metal)*base
    nv = dot(normal, view).clip(.03)
    k = (r+1)**2/8
    alpha2 = r**4
    def direct(light):
        half = unit(light+view)
        nl = dot(normal,light)
        fresnel = f0 + (1-f0)*(1-dot(half,view))**5
        distribution = alpha2 / (dot(normal,half)**2*(alpha2-1)+1)**2
        geometry = 1/(4*(nv*(1-k)+k)*(nl*(1-k)+k))
        spec = fresnel*distribution*geometry
        return nl*(diffuse*(1-fresnel)+spec)
    key = unit(np.array([-.62,.98,.72]))
    rim = unit(np.array([.7,.76,-.58]))
    sun = visibility(quads,p,geo,key)
    edge = visibility(quads,p,geo,rim)
    light = direct(key)*sun*[1.26,1.06,.83] + direct(rim)*edge*[.59,.81,1.16]
    # Sky / warm ground reflection and diffuse fill.
    environment = .37+.56*sky+.24*sun+.13*edge
    light += diffuse*(.34+.18*sky)*[.83,.92,1.25]
    light += metal*base*environment*[1.02,.99,1.08]
    vector = lamp-p
    distance2 = (vector*vector).sum(1,keepdims=True)
    spill = (np.minimum(.45,direct(unit(vector)))+.06*base)*[1,.40,.08]*213/(distance2+36)
    return light+spill+emission*1.55, emission


def render():
    path = ROOT/'Model/MC_Material_Diorama.bbmodel'
    spec = importlib.util.spec_from_file_location('fast',ROOT/'_inputs/preview_bbmodel_fast.py')
    fast = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fast)
    scene = fast.BBScene(path)
    quads, _ = scene.collect_quads()
    lamp = np.array(next(e['origin'] for e in scene.elements.values() if e['name']=='Amber'))
    maps = {k:np.asarray(Image.open(ROOT/'Textures'/(k+'.png'))) for k in
            ('albedo','normal','roughness','metallic','emissive')}
    W,H = 1360,1080
    view = camera([.31,.41,1], quads,W,H,1.13)
    mask,hits = raster(quads,view,W,H)
    color, emission = shade(quads,hits,view[0][:,2],maps,lamp)
    # A soft studio backdrop and a contact shadow beneath the four feet.
    y,x = np.ogrid[:H,:W]
    u,v = x/W,y/H
    field = np.exp(-3.8*((u-.43)**2+(v-.40)**2))
    backdrop = np.array([22,19,33])+field[...,None]*[39,39,52]
    ground = np.exp(-((u-.5)/.36)**4 - ((v-.884)/.062)**2)
    rgb = (backdrop*(1-.53*ground[...,None])/255)**2.2
    rgb[mask] = color
    glow = np.zeros((H,W),np.uint8)
    glow[mask] = (emission[:,0]*255).astype(np.uint8)
    for radius, gain in [(12,.26),(47,.23)]:
        blur = Image.fromarray(glow).filter(ImageFilter.GaussianBlur(radius))
        rgb += (np.asarray(blur)/255*gain)[...,None]*[1,.33,.04]
    # Soft highlight roll-off, preserving the texture's chroma.
    upper = np.maximum(rgb-.64,0)
    mapped = np.minimum(.64,rgb)+.36*upper/(upper+.36)
    encoded = np.where(mapped <= .0031308, 12.92*mapped, 1.055*mapped**(1/2.4)-.055)
    image = Image.fromarray(np.rint(255*encoded).astype(np.uint8))
    image.save(ROOT/'Preview/pbr_hero.png')


if __name__ == '__main__':
    render()
