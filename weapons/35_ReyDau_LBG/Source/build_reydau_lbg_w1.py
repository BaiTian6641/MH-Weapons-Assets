#!/usr/bin/python3
"""Szelatya Clairgun | W1. Build the Free model and render its audit sheet.
Run with Python 3, NumPy and Pillow from any directory. +Z points downrange.
"""
import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'Model/ReyDau_LBG_W1.bbmodel'
SHEET = ROOT / 'Preview/w1_silhouette_sheet.png'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / '_inputs'))
from preview_bbmodel_fast import BBScene, FACES, matrix_zyx, rasterize_scene

GOLD, RUST, IRON, BRASS, STONE, COIL = range(6)
COLORS = ('#E2AF48', '#B35B33', '#464B57', '#F7D580', '#B3A37C', '#197E9D')
SIDES = ((-1, 'L'), (1, 'R'))
ZERO = (0, 0, 0)
groups, elements, clips = [], [], []
nodes = {'scene': []}


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, '35/szelatya/' + key))


def vec(v):
    return [round(float(x), 5) for x in v]


def bone(name, parent, pivot):
    groups.append(dict(uuid=uid(name), name=name, origin=vec(pivot), rotation=ZERO,
                       export=True, visibility=True, isOpen=False))
    nodes[name] = []
    nodes[parent].append(dict(uuid=uid(name), children=nodes[name], isOpen=False))
    return name


def cube(group, name, mat, center, size, rotation=ZERO):
    c, r = np.array(center), np.array(size) / 2
    key = uid(f'{group}/{name}/{len(nodes[group])}')
    u = 4 * mat + 1
    faces = {f: dict(texture=0, uv=[u, 1, u+2, 3]) for f in FACES}
    elements.append(dict(name=name, uuid=key, type='cube', origin=vec(c),
                         to=vec(c+r), rotation=vec(rotation), faces=faces,
                         box_uv=False, autouv=0, color=mat, **{'from': vec(c-r)}))
    nodes[group].append(key)


def euler(m):
    return np.degrees([math.atan2(m[2, 1], m[2, 2]), math.asin(-m[2, 0]),
                       math.atan2(m[1, 0], m[0, 0])])


def span(g, name, mat, x, w, h, z0, y0, z1, y1, yaw=0, roll=0):
    """Sweep a block between side-profile stations, then bank its cross section."""
    pitch = math.degrees(math.atan2(y0-y1, z1-z0))
    rotation = (pitch, yaw, 0)
    if roll:
        rotation = euler(matrix_zyx(*rotation) @ matrix_zyx(0, 0, roll))
    cube(g, name, mat, (x, (y0+y1)/2, (z0+z1)/2),
         (w, h, math.hypot(z1-z0, y1-y0)), rotation)


def pivot_cap(g, name, mat, center, depth, diameter):
    # Four intersecting slabs give an octagonal axle head.
    for a in range(0, 180, 45):
        cube(g, name, mat, center, (depth, diameter, .414214*diameter), (a, 0, 0))


gun = bone('clairgun', 'scene', (0, -2, -19))
frame = bone('receiver', gun, (0, 0, -5))
stock = bone('horn_stock', gun, (0, 1.4, -20))
furniture = bone('grip_and_guard', gun, (0, -2, -19))
trigger = bone('trigger', furniture, (0, -2.33, -17.25))
fore = bone('fore_end', frame, (0, -4.5, -4.7))
crown = bone('dorsal_crown', frame, (0, 4, -3))
slide = bone('barrel_slide', gun, (0, 0, 0))
mag_origin = np.array([0, -5.05, -.48])
mag = bone('canister_45', fore, mag_origin)


def shoulder():
    # Taper from a broad, high cheek to a slightly hooked point.
    profile = [(-40.55, 1.28, .42), (-39.1, 1.68, .92), (-37, 1.84, 1.41),
               (-34.6, 2.03, 1.93), (-31.9, 2.18, 2.42), (-28.8, 2.27, 2.98),
               (-25.3, 2.48, 3.62), (-21.0, 2.65, 4.32)]
    for i, ((a, y, d), (b, v, e)) in enumerate(zip(profile, profile[1:])):
        size = (d+e)*.5
        span(stock, 'horn heart', GOLD, 0, size*.82, size*.76, a, y, b+.24, v)
        span(stock, 'dorsal scute', GOLD, 0, size*.61, .44*size+.14,
             a+.12, y+.28*d, b+.22, v+.29*e)
        for s, _ in SIDES:
            span(stock, 'overlapping cheek', GOLD, s*.389*size, .34*size+.14, size*.55+.1,
                 a+.05, y-.13*d, b+.38, v+.19*e, 3*s, -s*23)
        if i > 1:
            span(stock, 'amber seam', RUST, 0, size*.67, size*.22, a, y-.31*d, b, v-.33*e)
    span(stock, 'shoulder shoe', IRON, 0, 2.18, 2.36, -32.37, -.45, -20.4, -.46)
    span(stock, 'recoil bed', IRON, 0, 2.78, 2.22, -32.72, .38, -20, .45)
    span(stock, 'heel', IRON, 0, 2.32, 1.12, -35.1, -2.06, -31.7, -.26)
    span(stock, 'contact pad', IRON, 0, 1.85, 1.1, -34.6, -1.7, -24.4, -2.15)
    span(stock, 'horn bed', IRON, 0, 1.53, 1.18, -37.34, 1.67, -31.75, -.58)
    span(stock, 'stock throat', IRON, 0, 1.77, 1.64, -35.05, .64, -31.28, .5)
    for i, z in enumerate((-30.4, -25.92, -21.55)):
        cube(stock, 'stock band', BRASS if i<2 else IRON, (0, -.06, z),
             (3.04+i*.27, 2.63, .63), (8, 0, 0))
        cube(stock, 'pad lug', IRON, (0, -1.68, z-.2), (2.46, 1.1, 1.26))
    for s, _ in SIDES:
        span(stock, 'lower rail', IRON, s*1.18, .55, .8, -33.8, -1.92, -21, -1.81)
        span(stock, 'cheek rest', GOLD, s*1.39, .82, 1.06, -29.2, 1.06, -20.3, 1.44, 5*s)
    cube(stock, 'heel ferrule', IRON, (0, 2.16, -20.94), (4.85, 5.72, 1.34))
    cube(stock, 'joint tongue', IRON, (0, 1.21, -19.87), (3.54, 3.35, 3.5))
    # Deep six-port brass grille on both sides of the same dark receiver.
    collar = bone('six_port_collar', frame, (0, 2, -17.98))
    cube(collar, 'plenum', IRON, (0, .98, -18.08), (3.77, 6.03, 5.26))
    for z in (-20.2, -15.7):
        cube(collar, 'collar rib', GOLD, (0, 1.25, z), (4.53, 5.96, .53))
    for y in (.05, 2.02, 3.99):
        cube(collar, 'brass web', BRASS, (0, y, -17.95), (5.03, .66, 4.96))
    for z in (-20.2, -18.7, -17.2, -15.7):
        cube(collar, 'brass mullion', BRASS, (0, 2.02, z), (5.03, 3.28, .46))
    cube(collar, 'breech step', IRON, (0, -1.29, -17.81), (4.55, 1.95, 4.32))
    span(collar, 'comb', GOLD, 0, 3.58, 1.47, -20.02, 4.01, -11.6, 5.67)
    for s, _ in SIDES:
        span(collar, 'comb bevel', GOLD, 1.68*s, .85, 1.02, -20.1, 4.13, -11.46, 5.67, s*2, -s*28)


def controls():
    # The palm slopes back 19 degrees. A separate hooked trigger sits in open space.
    def palm(name, mat, x, w, h, start, end, inset=0):
        a = math.radians(19)
        def point(t):
            return -19.65-t*math.sin(a)+inset*math.cos(a), -2-t*math.cos(a)-inset*math.sin(a)
        span(furniture, name, mat, x, w, h, *point(end), *point(start))
    palm('tang', IRON, 0, 2.28, 2.48, -.83, 6.82)
    palm('backstrap', IRON, 0, 1.74, 1.13, .06, 6.31, -1)
    palm('heel flare', IRON, 0, 2.7, 3.2, 6.07, 7.15, -.1)
    palm('heel inlay', BRASS, 0, 2.43, 2.78, 5.75, 6.14)
    for s, _ in SIDES:
        palm('palm swell', IRON, s*1.09, .54, 1.85, .5, 5.6, -.16)
        palm('thumb ledge', IRON, s*1.18, .67, 2.2, .22, 1.58)
        palm('grip spine', RUST, s*1.24, .4, .36, 1.52, 5.58, -.64)
    for z0,y0,z1,y1 in [(-20.72,-6.42,-17.26,-6.92),(-17.54,-6.88,-14.67,-6.78),
                        (-14.98,-6.91,-13.51,-5.26),(-13.75,-5.5,-13.97,-3.12)]:
        span(furniture, 'knuckle guard', IRON, 0, 1.46, .8, z0,y0,z1,y1)
    cube(furniture, 'bow stop', IRON, (0,-3.23,-14.48), (2.14,1.15,2.25))
    span(trigger, 'finger lever', IRON, 0, .92, .78, -17.5,-2.16,-17.42,-4.15)
    span(trigger, 'hook', IRON, 0, .96, .56, -17.68,-3.96,-16.48,-4.72)
    cube(furniture, 'sear pin', BRASS, (0,-1.45,-17.36), (4.82,.64,.64), (45,0,0))


def receiver():
    cube(frame, 'action', IRON, (0,.48,-7.54), (4.96,6.4,16.68))
    span(frame, 'lower block', IRON, 0, 4.45, 3.83, -15.84,-1.41,-5,-3.03)
    span(frame, 'breech slope', IRON, 0, 4.78, 3.64, -14.48,2.37,-5.18,5.17)
    span(frame, 'crown bed', IRON, 0, 5.64, 3.8, -6.43,4.61,-3.36,4.08)
    cube(frame, 'bolt', IRON, (0,.12,1.36), (4.22,4.41,8.64))
    for s, _ in SIDES:
        span(frame, 'upper cheek', GOLD, 2.27*s, 1.06, 1.44, -15.4,3.72,-5.73,5.46, 2*s, -s*18)
        span(frame, 'cheek edge', GOLD, 2.7*s, .81, .97, -15.4,1.46,-5.2,3.87)
        span(frame, 'action bevel', IRON, 2.41*s, 1.14, 1.53, -15, .33,-4.6,1.77, 1*s, -s*32)
        span(frame, 'lock bar', BRASS, 2.94*s, .53,.53, -15.51,-.43,-5.69,1.18)
        span(frame, 'breech catch', IRON, 3.12*s, .61, 1.24, -11.61,-.78,-6.15,1.23)
        span(frame, 'catch bevel', GOLD, 3.26*s, .47, .43, -11.93,-.39,-6.52,1.64)
        span(frame, 'return way', IRON, 2.6*s, .98, 1.14, -12.51,-1.13,1.02,-.15)
        span(frame, 'receiver skirt', GOLD, 2.57*s, 1.38, 2.77, -14.16,-3.04,-6.84,-5.68, 2*s)
        span(frame, 'swept arch', GOLD, 2.75*s, 1.26, 1.92, -12.92,-3.21,-3.1,-2.17, 2*s, s*12)
        span(frame, 'lower arris', BRASS, 3.07*s, .65, .64, -14.58,-4.26,-6.81,-7.18, s*2, s*23)
        span(frame, 'outer ridge', GOLD, 3.18*s, .64, .67, -13.67,-2.59,-6.37,-4.92, s*2, -s*24)
        span(frame, 'flank scale', GOLD, 2.95*s, 1.4, 3.47, -7.5,-5.53,-2.51,-4.57, 1*s, s*9)
        span(frame, 'chin', GOLD, 3.02*s, 1.03, 1, -7.43,-7.07,-2.49,-5.94)
        span(frame, 'catch', IRON, s*3.02, .68, .78, -14.8,.64,-12.05,1.12)
    span(frame, 'belly', IRON, 0, 4.49, 2.54, -13.96,-3.1,-6.51,-5.78)
    cube(frame, 'feed block', IRON, (0,-4.65,-4.46), (5.5,3.83,5.65))
    pivot_cap(fore, 'forearm pivot rim', BRASS, (0,-4.73,-4.65), 7.75, 2.94)
    pivot_cap(fore, 'forearm pivot', IRON, (0,-4.73,-4.65), 8.08, 2.26)
    cube(fore, 'slotted pin', GOLD, (0,-4.73,-4.65), (8.35,1.69,.49), (36,0,0))
    # A shallow saddle leaves the support hand room ahead of the magazine.
    span(fore, 'handguard', IRON, 0, 3.35, 2.25, -3.6,-3.89,10.33,-3.53)
    span(fore, 'palm rest', IRON, 0, 2.76, 1.26, 1.75,-4.84,8.5,-4.31)
    span(fore, 'stop', GOLD, 0, 3.62, 1.18, 8.1,-4.78,11.2,-3.1)
    for s, _ in SIDES:
        span(fore, 'jaw hinge', GOLD, s*2.91, 1.66, 3.14, -4.12,-4.52,-1.58,-2.27, -s*4)
        span(fore, 'mandible', GOLD, s*2.3, 1.29, 1.89, -2.6,-3.37,8.9,-3.7, -s*4, s*18)
        span(fore, 'lower fang', GOLD, s*1.93, .92, 1.24, 7.55,-4.11,13.64,-2.31, -s*2)
        span(fore, 'chin bevel', BRASS, s*2.12, .59, .67, -2.25,-4.74,8.54,-4.37, -s*5, s*31)
        span(fore, 'vent sill', IRON, s*2.89, .74, .75, -2.5,-1.74,5.64,-2.43, -s*3)


def hood():
    span(crown, 'sloped hood', IRON, 0, 4.41, 2.51, -12.52,5.58,-6.81,7.42)
    cube(crown, 'mantle', IRON, (0,6.59,-5.41), (5.29,3.96,4.92))
    span(crown, 'dorsal plate', GOLD, 0, 2.83, 1.31, -12.53,6.24,-7.78,8.21)
    span(crown, 'nape', GOLD, 0, 3.14, .94, -8.14,8.47,-4,8.54)
    for s, _ in SIDES:
        span(crown, 'hood chamfer', IRON, 2.21*s, 1.6, 1.95, -12.26,5.69,-6.37,7.29, 3*s, -s*33)
        span(crown, 'brow', IRON, 2.51*s, 1.52, 2.37, -8.69,6.9,-3.48,6.74)
        span(crown, 'temple', GOLD, 2.5*s, 1.34, 1.09, -11.47,5.18,-5.21,5.32, 5*s, s*30)
        span(crown, 'visor seam', BRASS, 3.13*s, .44, .48, -8.86,6.31,-5.55,6.25)
        span(crown, 'back sight ear', IRON, .93*s, .55, .87, -8.91,9.23,-7.74,9.24)
    cube(crown, 'sight bed', IRON, (0,8.88,-8.37), (2.57,.55,1.67))
    cube(crown, 'crest socket', IRON, (0,5.51,-3.75), (6.32,7.11,1.77), (-5,0,0))
    cube(crown, 'crown rim', GOLD, (0,5.52,-2.73), (7.37,6.37,1.22), (-5,0,0))
    cube(crown, 'crown face', IRON, (0,5.49,-2.14), (6.35,5.41,.79), (-5,0,0))
    cube(crown, 'dorsal bridge', GOLD, (0,10.48,-2.45), (3.44,1.29,1.41), (-5,0,0))
    for s, _ in SIDES:
        cube(crown, 'crown bevel', GOLD, (s*2.37,9.08,-2.58), (1.49,3.44,1.44), (-5,0,s*42))
        cube(crown, 'aperture cheek', IRON, (s*1.84,8.79,-3.13), (1.73,3.22,1.42), (-5,0,s*32))
        cube(crown, 'crown foot', GOLD, (s*2.85,2.68,-2.93), (1.78,2.11,1.46), (-5,0,-s*40))
        span(crown, 'fluted cheek', GOLD, 2.12*s, 1.26, 1.35, -2.18,4.37,1.89,3.07, s*3, s*23)
    # Three distinct heights and pitches leave two triangular windows in profile.
    for i,(base,tip,z,w) in enumerate([(11.02,8.23,5.66,1.68),(7.22,6.48,6.16,2.14),
                                       (3.86,5.11,5.63,2.67)]):
        spine = bone(f'crown_horn_{i+1}', crown, (0,base,-2.57))
        for j,(u,v,k) in enumerate([(0,.38,1.0),(.33,.62,.76),(.58,.84,.5),(.78,1,.235)]):
            a,b = -3.17+(z+3.17)*u, -3.17+(z+3.17)*v
            def bend(p):
                return base+(tip-base)*p + (.19 if i!=2 else .07)*math.sin(p*math.pi)
            y,t = bend(u), bend(v)
            span(spine, 'forward tine', GOLD, 0, w*k, 1.94*k, a,y,b,t)
            if j < 3:
                span(spine, 'diamond bevel', GOLD, 0, w*k*.87, 1.52*k, a+.3,y-.21*k,b+.43,t+.04*k, 0,45)


def magazine():
    # All sections share one 45-degree extraction axis. The socket stays on the fore-end.
    axis = matrix_zyx(45, 0, 0)
    def ring(group, name, mat, a, b, d):
        center = mag_origin + axis[:, 2] * ((a+b)/2)
        for angle in (0,45,90,135):
            cube(group, name, mat, center, (d,d*.414214,b-a),
                 euler(axis @ matrix_zyx(0,0,angle)))
    ring(fore, 'socket', IRON, -1.7,1.2,4.01)
    ring(fore, 'magazine lip', GOLD, .95,1.74,4.51)
    ring(mag, 'feed stem', IRON, -.48,2.61,2.47)
    ring(mag, 'breech band', BRASS, 1.85,2.67,3.76)
    ring(mag, 'fulgurite', STONE, 2.64,10.16,3.23)
    ring(mag, 'neck', IRON, 2.67,3.22,3.38)
    ring(mag, 'foot band', RUST, 9.27,9.93,3.42)
    ring(mag, 'cap', BRASS, 9.91,10.76,3.79)
    ring(mag, 'cap plug', IRON, 10.75,11.26,2.52)
    cube(mag, 'cap key', BRASS, mag_origin + axis[:,2]*11.24,
         (.94,.94,.37), euler(axis @ matrix_zyx(0,0,45)))
    for s, _ in SIDES:
        span(fore, 'locking jaw', GOLD, s*1.75, 1.05, 1, -2.4,-6.84,2.84,-5.42, -s*3)
        for angle in (-43, 10, 63):
            turn = axis @ matrix_zyx(0,0,angle)
            center = mag_origin + turn @ [s*1.57,0,6.23]
            cube(mag, 'mineral flute', GOLD if angle==10 else RUST, center, (.42,.79,6.13),
                 euler(turn @ matrix_zyx(8*s,0,0)))


def rail_pair():
    # The fixed dorsal horns carry the bridges. Paired lower vanes seat against
    # their shoes and sweep out from the breech without widening the bore.
    # Recessed end of the channel behind the open bore.
    cube(slide, 'coil throat', COIL, (0,0,5.7), (1.38,1.02,.49))
    for s, _ in SIDES:
        cube(slide, 'coil throat bevel', IRON, (s*.84,0,5.85), (.6,1.65,.84))
    for i, z in enumerate((9.86, 18.55, 26.45, 33.58)):
        cube(slide, f'bridge {i+1}', IRON, (0,.27,z), (3.32,.88,.94))
        for s, _ in SIDES:
            cube(slide, 'contact shoe', IRON, (s*1.45,-.02,z), (1.02,1.84,1.15))
    for s, side in SIDES:
        horn = bone('horn_rail_'+side, slide, (s*1.58,1.65,.35))
        wing = bone('rail_wing_'+side, slide, (s*1.82,-1.55,2.35))
        vent = bone('coil_vent_'+side, slide, (s*2.63,2.76,-.22))
        span(horn, 'barrel root', IRON, s*1.8, 2.3, 2.74, -3.74,1.67,7.61,1.92)
        span(horn, 'rail shoulder', GOLD, s*1.73, 2.35, 2.14, -2.57,3.26,5.1,3.04, -s*4)
        span(horn, 'coil recess', IRON, s*2.6, .82, 1.83, -2.0,1.24,7.84,1.39)
        span(horn, 'coil core', COIL, s*2.99, .41, 1.24, -1.91,1.28,7.26,1.39)
        for z in (-.9,1.45,3.8,6.15):
            cube(horn, 'coil yoke', IRON, (s*3.06,1.31,z), (.63,1.79,.48), (-22,0,0))
        span(vent, 'vent door', GOLD, s*3.56, .75, 2.37, -2.18,1.44,7.52,1.6)
        span(vent, 'trailing lip', GOLD, s*3.53, .99, 1.26, 6.42,1.62,10.5,2.32,-s*14,-s*16)
        span(vent, 'vent hinge', GOLD, s*2.94, 1.71, .9, -2.32,2.91,7.08,2.76,0,-s*18)
        span(vent, 'lower welt', RUST, s*3.7, .74, .43, -1.87,.43,7.14,.83)
        for z in (.25,3.14):
            span(vent, 'vent scale', GOLD, s*3.87, .53, 1.38, z-1.92,1.4,z+1.43,2.4, -s*5)
        span(wing, 'swing arm', IRON, s*1.98, 2.15, 1.71, -.48,-1.23,7.8,-1.46)
        span(wing, 'wing root', GOLD, s*2.03, 2.37, 1.45, 1.62,-1.35,11.4,-1.56,-s*3)
        span(wing, 'shoulder ridge', GOLD, s*2.19, 1.06, .81, 3.04,-1.05,10.79,-1.21, -s*7,s*33)
        span(wing, 'root bevel', GOLD, s*2.86, 1.17, 1.21, 1.72,-1.7,9.14,-1.57,-s*4,s*24)
        # Long inboard channels under the diagonal scutes.
        for group, sign, cuts in (
                (horn, 1, (4.2,8.24,12.42,16.86,21.21,25.4,29.22,32.83,36.12)),
                (wing,-1, (5.7,9.9,14.5,19.08,23.37,27.28,30.96,34.12,36.91))):
            def gauge(z):
                return (2.16-.016*z + max(0,11-z)*.105) if sign>0 else (1.84-.012*z)
            for j, (a,b) in enumerate(zip(cuts,cuts[1:])):
                h = gauge((a+b)/2)
                w = 1.84-.015*(a+b)/2
                x = s*(.79+w*.5 + (.18 if sign<0 else 0))
                y = sign*(.6+h*.46)
                span(group, 'horn shaft', GOLD, x, w, h*.91, a-.13,y,b+.18,y)
                span(group, 'swept scale', GOLD, x+s*w*.38, .64, h*.71,
                     a-.37,y-sign*h*.1,b+.28,y+sign*h*.22, -3.6*s, -sign*s*18)
                span(group, 'keel', GOLD if sign>0 else RUST, x, .8*w, .49*h,
                     a-.05,y+sign*h*.24,b+.19,y+sign*h*.37, 0,-s*sign*12)
                if j in (0, 2, 4, 6):
                    span(group, 'channel bed', IRON, x-s*(w*.5-.06), .42, .56,
                         a,y-sign*h*.25,cuts[j+2],y-sign*h*.28)
                    span(group, 'induction slot', COIL, x-s*(w*.5+.04), .41, .35,
                         a+.25,y-sign*h*.22,cuts[j+2]-.22,y-sign*h*.26)
            for a,b,x,y,w,h in [(cuts[-1]-.43,38.35,1.46,1.34,1.22,1.21),
                               (37.8,39.64,1.44,1.32,.91,.81),
                               (39.11,40.72,1.39,1.32,.51,.47)]:
                offset = 0 if sign>0 else .16
                span(group, 'lance tip', GOLD, s*(x+offset), w,h,
                     a,y*sign,b,(y-.14)*sign,-s*3, -sign*s*19)
            span(group, 'tip facet', GOLD if sign>0 else RUST,
                 1.69*s, .79,.61, cuts[-1]-.66,sign*1.85,39.68,sign*1.49,-s*6,-sign*s*17)


def save():
    palette = Image.new('RGB', (32, 8), COLORS[0])
    for i, color in enumerate(COLORS):
        palette.paste(color, (4*i, 0, 4*i+4, 8))
    data = io.BytesIO()
    palette.save(data, 'PNG')
    tex = dict(name='W1_flat_palette.png', uuid=uid('palette'), id='0', internal=True,
               path='', width=32, height=8, uv_width=32, uv_height=8, visible=True,
               render_mode='default', file_format='png',
               source='data:image/png;base64,'+base64.b64encode(data.getvalue()).decode())
    project = dict(meta=dict(format_version='5.0', model_format='free', box_uv=False),
                   name='ReyDau_LBG_W1', model_identifier='szelatya_clairgun',
                   resolution=dict(width=32, height=8), elements=elements, groups=groups,
                   outliner=nodes['scene'], textures=[tex], animations=clips)
    MODEL.parent.mkdir(exist_ok=True)
    MODEL.write_text(json.dumps(project, separators=(',', ':')), encoding='utf-8')
    print(MODEL.name, len(elements), 'cubes,', len(groups), 'bones,', len(clips), 'clips')


def sculpt():
    shoulder()
    controls()
    receiver()
    hood()
    magazine()
    rail_pair()


def clip(name, length, channels, loop='hold'):
    animators = {}
    for group, channel, keys in channels:
        tr = animators.setdefault(uid(group), dict(name=group, type='bone', keyframes=[]))
        for t, point in keys:
            tr['keyframes'].append(dict(uuid=uid(f'{name}/{group}/{channel}/{t}'),
                channel=channel, time=t, interpolation='linear',
                data_points=[dict(zip('xyz', map(str, vec(point))))]))
    clips.append(dict(name=name, uuid=uid(name), loop=loop, length=length, snapping=20,
                      override=False, animators=animators))


def poses():
    clip('idle_drawn', 1, [(gun, 'position', [(0,ZERO),(1,ZERO)])], 'loop')
    # Short travel in the breech and at the stock joint for a closed back carry.
    stowed = [(gun,'rotation',(-32,0,0)), (stock,'rotation',(5,0,0)),
              (stock,'position',(0,0,1.38)), (slide,'position',(0,0,-2.3))]
    for s, side in SIDES:
        stowed.append(('rail_wing_'+side,'position',(-s*.17,.31,0)))
    clip('stowed_compact', .6, [(g,ch,[(0,ZERO),(.6,v)]) for g,ch,v in stowed])
    clip('draw', .6, [(g,ch,[(0,v),(.6,ZERO)]) for g,ch,v in stowed])

    charge, fire = [], []
    for s, side in SIDES:
        open_wing = euler(matrix_zyx(-3,17*s,0) @ matrix_zyx(0,0,34*s))
        for g, p, delay in [('rail_wing_'+side,open_wing,.1),
                            ('coil_vent_'+side,(0,0,66*s),.0)]:
            charge.append((g,'rotation',[(0,ZERO),(.45-delay,p),(.65,p)]))
            fire.append((g,'rotation',[(0,p),(.15+delay,p),(.5,ZERO)]))
    clip('rail_charge_expanded', .65, charge)
    fire.extend([
        (trigger, 'rotation', [(0,ZERO),(.05,(17,0,0)),(.25,ZERO)]),
        (gun, 'rotation', [(0,ZERO),(.1,(-4,0,0)),(.3,(-1,0,0)),(.5,ZERO)]),
        (gun, 'position', [(0,ZERO),(.1,(0,.45,-1.38)),(.35,ZERO)]),
        (slide, 'position', [(0,ZERO),(.05,(0,0,-2.14)),(.15,(0,0,-1.36)),(.3,ZERO)])])
    clip('recoil_fire', .5, fire)
    path = matrix_zyx(45, 0, 0)[:, 2]
    clip('reload_canister', 1.1, [
        (mag, 'position', [(t,path*d) for t,d in
                           [(0,0),(.1,.57),(.4,7.8),(.65,7.8),(.95,.72),(1,0),(1.1,0)]])
    ])


def font(size, index=2):
    family = Path('/System/Library/Fonts/Avenir Next.ttc')
    if family.exists():
        return ImageFont.truetype(str(family), size, index=index)
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if index < 5 else 'DejaVuSans.ttf', size)


def audit_sheet():
    """Render only the saved project, including the moving poses on the sheet."""
    scene = BBScene(MODEL)
    ink, bronze, rule = '#1C2832', '#94581F', '#A7B2B2'
    paper, mist = (244,244,239), (223,230,229)
    sheet = Image.new('RGB', (4400,3520), paper)
    pen = ImageDraw.Draw(sheet)
    pen.rectangle((0,0,4400,203), fill=ink)
    pen.text((64,99), '35', font=font(95,0), fill=COLORS[GOLD], anchor='lm')
    pen.text((225,99), 'Szelatya Clairgun', font=font(92,2), fill=paper, anchor='lm')
    pen.text((1115,108), 'REY DAU    /    LIGHT BOWGUN', font=font(40), fill=mist, anchor='lm')
    pen.text((3790,77), 'W1    /    PURE SCULPT', font=font(45,0), fill=paper, anchor='rm')
    pen.text((3790,139), f'{len(scene.elements)} CUBES     0 MESHES', font=font(32,5),
             fill=mist, anchor='rm')
    for i, color in enumerate(COLORS):
        x = 3856 + 81*i
        pen.rectangle((x,65,x+70,137), fill=color)

    def panel(rect, label, title, view, clip='idle_drawn', time=0, roll=0, bg=paper):
        x,y,w,h = rect
        pen.rectangle((x,y,x+w-1,y+h-1), fill=bg)
        q,p = scene.collect_quads(clip,time)
        # Render oversize, roll the print to fit the page, then downsample once.
        rw,rh = 2*w,2*(h-88)
        if roll == -90:
            rw,rh = rh,rw
        shot = dict(res=[rw,rh], view=view, margin=1.025, t=time, ortho=True)
        im = rasterize_scene(scene,q,p,shot,bg_rgb=bg)
        if roll:
            im = im.rotate(roll, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=bg)
        bounds = ImageChops.difference(im, Image.new('RGB',im.size,bg)).getbbox()
        im = im.crop(bounds)
        im.thumbnail((w-114,h-134), Image.Resampling.LANCZOS)
        sheet.paste(im,(x+(w-im.width)//2, y+42+(h-im.height)//2))
        pen.text((x+52,y+53), label, font=font(36,0), fill=bronze, anchor='lm')
        pen.text((x+147,y+53), title, font=font(39,2), fill=ink, anchor='lm')

    panel((0,204,2200,1160), '01', 'Hero ¾   /   Drawn', [-1,.2,.46], roll=30, bg=mist)
    panel((2200,204,2200,1160), '02', 'Charge   /   Wings expanded',
          [1,.84,.71], 'rail_charge_expanded', .55, bg=mist)
    panel((0,1364,2200,815), '−X', 'Broadside', 'west')
    panel((2200,1364,2200,815), '+X', 'Broadside', 'east')
    panel((0,2179,2200,392), '+Y', 'Top plan', [0,1,0], roll=-90)
    panel((0,2571,2200,949), '03', 'Reload   /   Canister released', [-1,.11,.2],
          'reload_canister', .5)
    panel((2200,2179,560,1341), '+Z', 'Muzzle', 'south')
    panel((2760,2179,560,1341), '−Z', 'Stock', 'north')
    panel((3320,2179,1080,560), '04', 'Recoil', [1,-.23,.58], 'recoil_fire', .05)
    panel((3320,2739,1080,781), '05', 'Stowed   /   Rear ¾', [1,.21,-.56],
          'stowed_compact', .6)
    for a,b in [((0,1364),(4400,1364)), ((0,2179),(4400,2179)),
                ((2200,204),(2200,3520)), ((2760,2179),(2760,3520)),
                ((3320,2179),(3320,3520)), ((3320,2739),(4400,2739)),
                ((0,2571),(2200,2571))]:
        pen.line((a,b),fill=rule,width=2)
    SHEET.parent.mkdir(exist_ok=True)
    sheet.save(SHEET)
    print(SHEET.name, sheet.size)


if __name__ == '__main__':
    sculpt()
    poses()
    save()
    audit_sheet()
