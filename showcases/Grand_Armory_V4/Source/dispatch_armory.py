"""Offline check validates all files. On the control Mac pilot and production submit, status monitors, pull downloads once and wait monitors and downloads."""
import argparse,os,struct,subprocess,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from armory_common import *
sys.path.insert(0,str(ROOT/'_inputs/rayflock_ref'))
JOBS=ROOT/'Reviews/RayFlock'
LAST=JOBS/'last_queue.json'
END={'COMPLETED','FAILED','CANCELED','CANCELLED'}
def record(key,pilot):
    return JOBS/('Pilot' if pilot else 'Production')/(key+'.json')
def emit(data):
    manager.display(data)
def persist(path,data):
    manager.safe(json.dumps(data))
    write(path,data)
def brief(job):
    if job.get('allow_autoexec'):raise ValueError('autoexec enabled')
    return {k:job[k] for k in ('job_id','state','mode','fidelity_tier','progress_pct',
          'blender_version','completed_samples','completed_frames','error_code') if k in job}
def preflight(key):
    source=BATCH/(key+'.blend')
    meta=read(source.with_suffix('.json'))
    if any(meta.get(k)!=v for k,v in payload(key).items()) or meta.get('drivers')!=0 or sha(source)!=meta['file_sha256']:
        raise ValueError('payload validation failed')
    audit=read(ROOT/'Reviews/stage2_blender_audit.json')
    if not audit['ok'] or audit['batches'][key]['sha256']!=meta['file_sha256']:
        raise ValueError('Payload does not match cold-open audit')
    plan=read(ROOT/'Guide/stage2_manifest.json')['batches'][key]
    if plan['sha256']!=meta['file_sha256'] or plan['pilot']!=request_for(key,True) or plan['production']!=request_for(key,False):
        raise ValueError('Batch or queue settings differ from the verified manifest')
    return source,meta['file_sha256']
def submit(c,key,pilot,source,checksum):
    path=record(key,pilot)
    TEMP.mkdir(exist_ok=True,parents=True)
    req=request_for(key,pilot)
    if path.exists():
        past=read(path)
        state=past['job']['state']
        if state not in END:
            state=retrieve(c,key,pilot,False)
        if state=='COMPLETED' or state not in END:
            if past['source_sha256']==checksum and past['request']==req:
                emit([key,'existing',state]);return
            if state not in END:raise ValueError('previous version is still live')
        path.rename(path.with_name(key+'_'+str(time.time_ns())+'.json'))
    label='Grand Armory V4 '+('Pilot ' if pilot else '')+key
    cmd=['/opt/homebrew/bin/rayflock','render',str(source),'--manager',c.base_url,'--tls-fp',c._expected_fp,
         '--engine','CYCLES','--blender-version','5.3.1','--format','PNG','--no-wait','--json','--name',label]
    for k,v in req.items():cmd.extend(['--'+k.replace('_','-'),str(v)])
    proc=subprocess.run(cmd,env=dict(os.environ,RAYFLOCK_TOKEN=c.token,TMPDIR=str(TEMP)),
                        stdin=subprocess.DEVNULL,capture_output=True,timeout=240)
    if proc.returncode:
        emit([key,'submission failed',proc.returncode]);raise SystemExit(2)
    job=brief(json.loads(proc.stdout)['job'])
    persist(path,dict(label=label,source_sha256=checksum,request=req,job=job))
    emit([key,job['job_id'],job['state'],req['width'],req['height'],req['samples']])
def retrieve(c,key,pilot,pull):
    path=record(key,pilot);row=read(path)
    response=c.get_job(row['job']['job_id'])
    job=brief(response.get('job',response));row['job']=job
    req=row['request']
    expected=set(range(1,req['frame_end']+1,req['frame_step']))
    final=[a for a in response.get('artifacts') or [] if a['kind'] in ('FINAL_OUTPUT','FRAME_OUTPUT') and a['name'].lower().endswith('.png')]
    state=job['state']
    numbers=[a.get('frame_num') or 1 for a in final]
    if len(set(numbers))!=len(numbers) or not set(numbers)<=expected:raise ValueError('invalid frame sequence')
    row['outputs']=[dict(frame=j,sha256=a['blob_sha256']) for j,a in zip(numbers,final)]
    persist(path,row)
    emit([key,state,job.get('progress_pct'),len(final),len(expected),job.get('error_code')])
    if pull:
        if state=='COMPLETED' and set(numbers)!=expected:raise ValueError('missing frames')
        for j,a in zip(numbers,final):
            target=artifact_path(key,j,pilot)
            if target.is_file() and sha(target)==a['blob_sha256']:continue
            raw=c.download_artifact(job['job_id'],a['name'])
            if hashlib.sha256(raw).hexdigest()!=a['blob_sha256'] or not raw.startswith(b'\x89PNG\r\n\x1a\n'):
                raise ValueError('artifact digest or format')
            if struct.unpack_from('>II',raw,16)!=(req['width'],req['height']):raise ValueError('resolution')
            target.parent.mkdir(parents=True,exist_ok=True)
            tmp=target.with_suffix('.part');tmp.write_bytes(raw);tmp.replace(target)
    return state
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['check','pilot','send','production','status','pull','wait'])
    ap.add_argument('keys',nargs='*')
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--pilot',action='store_true');group.add_argument('--production',action='store_true')
    a=ap.parse_args()
    if any(k not in KEYS for k in a.keys):ap.error('Unknown batch name')
    selected=a.keys or KEYS
    if a.action=='check':
        for key in selected:
            preflight(key)
            for pilot in (True,False):
                q=request_for(key,pilot)
                frames=list(range(q['frame_start'],q['frame_end']+1,q['frame_step']))
                print(key,'pilot' if pilot else 'production',q['width'],q['height'],q['samples'],len(frames))
        return
    if a.action in ('pilot','send','production') and (a.pilot or a.production):
        ap.error('Choose the queue with the action itself')
    global manager
    import manager
    if a.action=='production':a.action='send'
    return manager.run(lambda:execute(a,selected))
def execute(a,selected):
    if a.action in ('pilot','send'):
        pilot=a.action=='pilot'
        checked={k:preflight(k) for k in selected}
        c=manager.connect()
        persist(LAST,dict(pilot=pilot))
        for key in selected:submit(c,key,pilot,*checked[key])
        return
    pilot=a.pilot or (not a.production and (not LAST.exists() or read(LAST)['pilot']))
    pending=[k for k in selected if record(k,pilot).exists()]
    if not pending:emit(['No local job records']);return
    c=manager.connect();failed=[]
    while pending:
        for key in pending.copy():
            state=retrieve(c,key,pilot,a.action!='status')
            if state in END:
                pending.remove(key)
                if state!='COMPLETED':failed.append(key)
        if a.action!='wait':break
        if pending:time.sleep(16)
    if failed:emit(['unsuccessful',failed]);raise SystemExit(1)
if __name__=='__main__':main()
