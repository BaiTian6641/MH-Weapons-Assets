"""Individual aisle views for distant, overlapping alcoves in the east overview."""
from views import *
from PIL import ImageFont
from functools import lru_cache

def details():
    for i in range(13,27):
        key='bay_%02d'%i
        if len(sys.argv)>1 and key not in sys.argv:continue
        pts=np.vstack([SCENE.cube_data[u][0] for d,k,u in pieces if k==weps[i]])
        lo,hi=pts.min(0),pts.max(0)
        center=(lo+hi)/2
        # Stand on the centre line, turned toward the broad face of the rack.
        eye=[max(146,round(center[0]-[42,45,44,45,44,42,42,42,44,45,44,45,42,44][i-13])),26,0]
        # Bisect the vertical angles to the top and foot, then fit all corners.
        v=pts-eye
        aim=center-eye
        r=np.linalg.norm(aim[[0,2]])
        angles=np.arctan2(v[:,1],v[:,[0,2]]@(aim[[0,2]]/r))
        aim[1]=r*np.tan((angles.min()+angles.max())/2)
        right,up,d=fast.build_camera_basis(-aim)
        reach=np.maximum(abs(v@right),abs(v@up))/(-v@d)
        fov=math.degrees(2*math.atan(reach.max()*1.20))
        cam=dict(eye=eye,target=(eye+aim).tolist(),fov=fov,res=[768,768],t=.2)
        compose(key,cam,full,[i+1])
    if len(sys.argv)==1 or 'high_altar' in sys.argv:
        compose('high_altar',dict(eye=[632,26,0],target=[722,45,0],fov=83,res=[768,768],t=.2),full,[])
if __name__=='__main__':details()
