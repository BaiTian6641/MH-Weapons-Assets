"""Build review sheets or encode the returned RayFlock PNG sequence. No 3D render scene is opened."""
import sys,os,subprocess,argparse,math
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *
PREVIEW=ROOT/'Preview'
FILM=OUTPUT/'Grand_Armory_V4_Walkthrough_24fps.mp4'
BLENDER='/Applications/Blender.app/Contents/MacOS/Blender'
def inputs(key,pilot):
    q=request_for(key,pilot)
    files=[]
    for j in range(1,q['frame_end']+1,q['frame_step']):
        p=artifact_path(key,j,pilot)
        if not p.is_file():raise FileNotFoundError('Missing RayFlock artifact '+str(p))
        files.append(p)
    return files
def verified(key,pilot):
    from PIL import Image
    files=inputs(key,pilot)
    q=request_for(key,pilot)
    report=ROOT/'Reviews/RayFlock'/('Pilot' if pilot else 'Production')/(key+'.json')
    if report.exists():
        record=read(report)
        if record['job']['state']!='COMPLETED' or record['request']!=q:raise ValueError('Incomplete or changed job '+key)
        if record['source_sha256']!=read(BATCH/(key+'.json'))['file_sha256']:raise ValueError('Stale batch '+key)
        digests={row['frame']:row['sha256'] for row in record['outputs']}
    for j,p in zip(range(1,q['frame_end']+1,q['frame_step']),files):
        if report.exists() and sha(p)!=digests[j]:raise ValueError('Bad digest '+p.name)
        with Image.open(p) as im:
            if im.format!='PNG' or im.size!=(q['width'],q['height']):raise ValueError('Bad frame '+str(p))
            im.verify()
    return files
def vse():
    import bpy
    if bpy.app.version!=(5,3,1):raise RuntimeError('Expected 5.3.1')
    files=inputs(MOVIE,False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    r=sc.render
    r.engine='BLENDER_WORKBENCH'
    r.use_sequencer=True;r.use_compositing=False
    r.resolution_x=1920;r.resolution_y=1080;r.resolution_percentage=100
    r.fps=24;r.fps_base=1
    sc.frame_start=1;sc.frame_end=300;sc.frame_step=1
    sc.view_settings.view_transform='Standard';sc.view_settings.look='None'
    sc.view_settings.exposure=0;sc.view_settings.gamma=1
    sq=sc.sequence_editor_create()
    seq=sq.strips.new_image('RayFlock • received PNGs',str(files[0]),1,1)
    seq.colorspace_settings.name='sRGB'
    for f in files[1:]:seq.elements.append(f.name)
    if seq.duration!=300 or len(seq.elements)!=300 or sc.camera or list(sc.objects):
        raise RuntimeError('Expected image strip only')
    r.image_settings.media_type='VIDEO';r.image_settings.file_format='FFMPEG'
    r.image_settings.color_mode='RGB'
    r.ffmpeg.format='MPEG4';r.ffmpeg.codec='H264'
    r.ffmpeg.constant_rate_factor='PERC_LOSSLESS';r.ffmpeg.ffmpeg_preset='GOOD'
    r.ffmpeg.audio_codec='NONE'
    r.filepath=str(TEMP/'Encode/Armory_')
    r.use_file_extension=True
def encode():
    folder=TEMP/'Encode';folder.mkdir(exist_ok=True,parents=True)
    temp=TEMP
    env=dict(os.environ,HOME=str(temp/'home'),TMPDIR=str(temp),BLENDER_USER_RESOURCES=str(temp/'resources'),
             BLENDER_USER_EXTENSIONS=str(temp/'extensions'),XDG_CACHE_HOME=str(temp/'cache'),PYTHONDONTWRITEBYTECODE='1')
    # -a runs only after the empty VSE scene and its complete image strip pass inspection.
    subprocess.run([BLENDER,'--background','--factory-startup','-Y','-noaudio','--python-exit-code','1',
                    '-P',str(Path(__file__).resolve()),'-a'],env=env,check=True,cwd=ROOT)
    mp4=folder/'Armory_0001-0300.mp4'
    if not mp4.is_file():
        matches=list(folder.glob('Armory_*.mp4'))
        if len(matches)!=1:raise RuntimeError('Unexpected VSE filename')
        mp4=matches[0]
    with mp4.open('rb') as stream:
        if stream.read(8)[4:]!=b'ftyp' or mp4.stat().st_size<4096:raise RuntimeError('Missing MPEG-4 header')
    mp4.replace(FILM)
def sheet(title,entries,cols,width,out):
    from PIL import Image,ImageDraw,ImageFont
    fonts=Path('/System/Library/Fonts/Supplemental')
    def font(name,n):
        try:return ImageFont.truetype(str(fonts/(name+'.ttf')),n)
        except OSError:return ImageFont.load_default(size=n)
    h=width*9//16;gap=22;rows=math.ceil(len(entries)/cols)
    page=Image.new('RGB',(cols*(width+gap)+gap,110+rows*(h+68)),(15,20,29))
    draw=ImageDraw.Draw(page)
    draw.text((gap,22),'Grand Armory IV',font=font('Georgia',48),fill='#f6ebd3')
    draw.text((page.width-gap,51),title.upper(),font=font('Arial Bold',26),anchor='rm',fill='#edbb73')
    draw.line((gap,90,page.width-gap,90),'#a8875d',2)
    for j,(p,label) in enumerate(entries):
        x=gap+(j%cols)*(width+gap);y=110+(j//cols)*(h+68)
        with Image.open(p) as source:
            page.paste(source.convert('RGB').resize((width,h),Image.Resampling.LANCZOS),(x,y))
        draw.text((x,y+h+10),label,font=font('Arial Bold',22),fill='#e4e9ee')
    page.save(PREVIEW/out)
def webp(paths):
    from PIL import Image
    def source():
        for p in paths[::2]:
            with Image.open(p) as im:yield im.convert('RGB').resize((768,432),Image.Resampling.LANCZOS)
    frames=source();first=next(frames)
    delays=[round(1000*(i+1)/12)-round(1000*i/12) for i in range(150)]
    path=PREVIEW/'walkthrough_preview_12fps.webp'
    first.save(path,save_all=True,append_images=frames,loop=0,duration=delays,quality=77,method=4)
    with Image.open(path) as im:
        if im.size!=(768,432) or not im.is_animated or im.n_frames!=150:raise ValueError('Bad WebP')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['pilot','stills','film','final'],default='pilot',nargs='?')
    a=ap.parse_args();pilot=a.action=='pilot'
    OUTPUT.mkdir(exist_ok=True);PREVIEW.mkdir(exist_ok=True)
    if a.action!='film':
        stills=[(verified(k,pilot)[0],k.replace('_',' ')) for k in SHOTS]
        if pilot:
            film=verified(MOVIE,True)
            sheet('Pilot  /  10 stills',stills,2,1152,'pilot_contact_sheet.png')
            sheet('Pilot  /  12 walkthrough samples',[(p,'Walkthrough   /   F'+p.stem) for p in film],3,896,'pilot_walkthrough_strip.png')
            return
        sheet('Still gallery  /  4K masters',stills,2,1600,'final_stills_gallery.png')
    if a.action in ('film','final'):
        film=verified(MOVIE,False)
        picks=[1,24,44,55,74,92,101,129,138,177,209,220,233,261,288,300]
        sheet('Walkthrough  /  24 fps',[(film[j-1],f'F{j:03d}     {(j-1)/24:.2f} s') for j in picks],4,800,'walkthrough_keyframes_sheet.png')
        encode();webp(film)
if __name__=='__main__':
    if 'bpy' in sys.modules:vse()
    else:main()
