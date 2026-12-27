"""Twilight camera settings and the optical shift for off-axis shots."""
from armory_common import KEYS
import math
def overview():
    a,b=math.radians(19),math.radians(51)
    target=(-2,43,-6)
    direction=math.sin(a)*math.cos(b),math.sin(b),math.cos(a)*math.cos(b)
    return tuple(j+1800*k for j,k in zip(target,direction)),target,0,range(20)
VIEWS=dict(zip(KEYS,[
 overview(),
 ((30,59,179),(-11,22,-5),88,range(8)),
 ((-153,50,-14),(-336,46,9),65,range(8,13)),
 ((115,64,-10),(339,54,-6),92,range(13,20)),
 ((0,26,191),(0,58,-64),78,range(8)),
 ((15,26,-36),(18,26,-90),77.6,[0,5]),
 ((-234,26,0),(-336,47,0),55,[10,11,12]),
 ((246,26,0),(347,53,0),54,[15,16,17])]))
SHIFTS={KEYS[1]:(.079,-.096),KEYS[5]:(.080,.106)}
OVERVIEW_BB=947
def ease(f,a,b,c,d):
    t=min(1,max(0,(f-a)/(b-a)),max(0,(d-f)/(d-c)))
    return t*t*(3-2*t)
def crossing(f):
    return (3*ease(f,149,161,182,192),13*ease(f,147,159,182,196),
        2.5*ease(f,153,163,183,196)+7*ease(f,170,182,185,195),
        24*ease(f,166,181,185,200),
        3*ease(f,152,162,182,194)+6*ease(f,171,181,184,194))
