"""Production shot list. All coordinates here are Blockbench units."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
BATCH=ROOT/'Work/Batches'
CACHE=ROOT/'Work/Native'
MASTER=ROOT/'Model/Grand_Armory_V3_Master.blend'
MOVIE='Walkthrough_24fps'
SHOTS={
'01_Grand_Overview':((350,1290,1250),(0,32,16),0,range(20)),
'02_Central_Classic_Nave':((2,48,182),(0,43,-79),72,range(8)),
'03_West_ZohShia_Sanctuary':((-122,46,3),(-338,52,0),54,range(8,13)),
'04_East_Gogmazios_Vault':((105,55,0),(339,67,0),86,range(13,20)),
'05_Eye_Entrance_Reveal':((0,26,191),(0,58,-64),78,range(8)),
'06_Eye_Wyvern_And_5Flames':((9,26,-14),(12,35,-96),58,[0]),
'07_Eye_ZohShia_Altar':((-157,26,-1),(-338,49,0),65,range(8,13)),
'08_Eye_Gogmazios_Vault_5Elem':((122,26,0),(340,66,0),91,range(13,20))}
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
    if key==MOVIE:return dict(name=key,width=1920,height=1080,frames=240,samples=48,mode='ANIMATION_POOL',fidelity='STRICT')
    return dict(name=key,width=3840,height=2160,frames=1,samples=128,mode='STILL_CLUSTER_CYCLES',fidelity='VISUAL')
def request_for(key,pilot):
    a=payload(key);movie=key==MOVIE
    if pilot:
        a.update(width=960 if movie else 1280,height=540 if movie else 720,samples=12 if movie else 16)
    a.pop('name')
    a.update(frame_start=1,frame_end=a.pop('frames'),frame_step=24 if pilot and movie else 1,
        seed=173,finalizer='NATIVE' if movie else 'REPLAY_VERIFIED',
        denoise='PRESERVE_SCENE' if movie else 'UNIFIED_OIDN')
    return a
def artifact_path(key,frame,pilot):
    if pilot:
        base=ROOT/'Work/Pilot'
        return base/key/f'{frame:04d}.png' if key==MOVIE else base/(key+'.png')
    if key==MOVIE:return ROOT/'Work/Frames'/key/f'{frame:04d}.png'
    return ROOT/'Renders/Stills'/(key+'.png')
