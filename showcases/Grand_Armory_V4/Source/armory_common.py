"""V4 control paths, camera compositions and RayFlock overrides. Coordinates in BB."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
OUTPUT=REPO/'renders'/ROOT.name
BATCH=OUTPUT/'Batches'
CACHE=OUTPUT/'Native'
MASTER=OUTPUT/'Grand_Armory_V4_Master.blend'
TEMP=OUTPUT/'Temp'
MOVIE='Walkthrough_24fps'
# Indices follow the manifest (06B at 6, 07 at 7).
SHOTS={
 '01_Grand_Cathedral_Overview':((438,1660,1320),(128,36,-16),0,range(38)),
 '02_Central_Nave_Oblique':((42,84,353),(-22,32,98),63,[0,1,2,3,4,5,6,37]),
 '03_World_x_Wilds_Dual_Altar':((-8,35,-25),(-3,53,-154),48,[0,37]),
 '04_South_Portal_Entrance':((0,26,363),(0,76,-25),70,[0,1,2,3,4,5,6,37]),
 '05_West_Alabaster_Cloister':((-115,44,0),(-353,54,0),70,[8,9,10,11,12,28,33]),
 '06_West_Frost_Apex_Close':((-204,52,-10),(-414,47,10),51,[33,10,11,28]),
 '07_NW_Forbidden_Legends':((-314,34,-108),(-330,47,-345),67,[27,29,30,31,32]),
 '08_NE_Wilds_Frontier':((320,31,-108),(320,51,-339),68,[7,36,34,35]),
 '09_East_14Class_Vault_Wide':((105,49,0),(445,58,0),79,range(13,27)),
 '10_East_Artian_High_Altar':((533,41,-3),(707,58,1),64,[16,17,22,25])}
KEYS=[*SHOTS,MOVIE]
def sha(path):
    val=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):val.update(chunk)
    return val.hexdigest()
def read(path):return json.loads(Path(path).read_bytes())
def write(path,data):
    path=Path(path);path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.writing')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    tmp.replace(path)
def payload(key):
    if key==MOVIE:return dict(name=key,width=1920,height=1080,frames=300,samples=48,mode='ANIMATION_POOL',fidelity='STRICT')
    return dict(name=key,width=3840,height=2160,frames=1,samples=128,mode='STILL_CLUSTER_CYCLES',fidelity='STRICT')
def request_for(key,pilot):
    a=payload(key);movie=key==MOVIE
    if pilot:
        a.update(width=960 if movie else 1280,height=540 if movie else 720,samples=12 if movie else 16)
    a.pop('name')
    a.update(frame_start=1,frame_end=a.pop('frames'),frame_step=25 if pilot and movie else 1,
        seed=173,finalizer='NATIVE' if movie else 'REPLAY_VERIFIED',
        denoise='PRESERVE_SCENE' if movie else 'UNIFIED_OIDN')
    return a
def artifact_path(key,frame,pilot):
    base=OUTPUT/('Pilot' if pilot else 'Production')
    if key==MOVIE:return base/'Frames'/f'{frame:04d}.png'
    return base/'Stills'/(key+'.png')
