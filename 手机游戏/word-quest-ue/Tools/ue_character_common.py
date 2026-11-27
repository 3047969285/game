"""Shared deterministic contracts; safe to import without Unreal."""
import hashlib
import json
import math
from pathlib import Path
import re
ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT.parent / 'word-quest-game'
VIEWS = ('front', 'q34', 'side', 'back', 'closeup')

def default_engine_root():
    """Return the only supported engine installation for this Mac project."""
    path=Path('/Volumes/Games/Game-Engine/UE_5.9')
    if not (path/'Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor').is_file():
        raise FileNotFoundError(f'未在指定路径找到虚幻引擎 5.9： {path}')
    return path

def character_id(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', value):
        raise ValueError('角色编号格式无效')
    return value

def export_dir(cid):
    return GAME / 'docs/hero-pipeline/export' / character_id(cid)

def character_profile(cid, cast_root=None):
    character_id(cid)
    heroes={'me2026':('male',184.0),'lin':('female',168.0)}
    if cid in heroes:
        who,height=heroes[cid]
        return {'who':who,'height_cm':height,'cast_json':None,'cast_sha256':None}
    root=Path(cast_root) if cast_root else Path.home()/'.local/share/hunyuan3d/work/fit'
    path=root/(cid+'_cast.json');data=json.loads(path.read_text());height=data['height_m']
    if type(height) not in (int,float) or not math.isfinite(height) or not .8<=height<=2.5:
        raise ValueError('角色身高数据 height_m 无效')
    return {'who':cid,'height_cm':height*100,'cast_json':str(path),'cast_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}

def fit_pose(cid, explicit=None):
    who = {'me2026':'male','lin':'female'}.get(cid,character_id(cid))
    path=Path(explicit) if explicit else export_dir(cid) / f'{who}_fit.json'
    if not path.is_file():
        raise FileNotFoundError(f'缺少必需的人物姿势数据： {path}')
    data=json.loads(path.read_text());pose=data.get('pose_q34')
    if not isinstance(pose,list) or len(pose)!=3 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in pose):
        raise ValueError(f'人物四分之三侧面姿势数据无效： {path}')
    return list(pose),str(path),hashlib.sha256(path.read_bytes()).hexdigest()

def inherited_lock(lock_pid, parents, current_pid):
    seen=set()
    while current_pid and current_pid not in seen:
        if current_pid==lock_pid:return True
        seen.add(current_pid);current_pid=parents.get(current_pid,0)
    return False

def run_locked_command(command, env, log_path, total_timeout=None):
    """One lock for UBT, imports, MetaHuman and rendering; safely inherit ancestor lock."""
    import os,subprocess,time
    rows=subprocess.check_output(['ps','-ax','-o','pid=,ppid='],text=True)
    parents={int(a):int(b) for a,b in (row.split() for row in rows.splitlines())}
    try:pid=int((ROOT/'Saved/ue_run.lock/pid').read_text())
    except (FileNotFoundError,ValueError):pid=0
    inherited=bool(pid and inherited_lock(pid,parents,os.getpid()))
    if not inherited:
        command=['bash',str(ROOT/'Tools/run_ue_serial.sh')]+command
    else:print('复用父进程持有的虚幻引擎运行锁，PID='+str(pid),flush=True)
    log_path=Path(log_path);log_path.parent.mkdir(parents=True,exist_ok=True)
    with log_path.open('w') as output:
        # A timeout must stop the whole private process group, not just its lock
        # wrapper, or a stranded editor can keep consuming all 16 GB of RAM.
        import signal
        child_env={**os.environ,**env}
        child_env.setdefault('UE_LOCK_WHO','codex')
        process=subprocess.Popen(command,env=child_env,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            # Waiting for another owner's UE is a separate bounded phase. The
            # execution deadline starts only when our wrapper acquires the lock.
            if total_timeout is not None and not inherited:
                waiting_started=time.monotonic()
                while process.poll() is None:
                    with log_path.open('r',errors='replace') as reader:
                        if 'WQ_LOCK_ACQUIRED '+str(process.pid) in reader.read():break
                    if time.monotonic()-waiting_started>3600:
                        raise subprocess.TimeoutExpired(command,3600)
                    time.sleep(.1)
            code=process.wait(timeout=total_timeout)
        except subprocess.TimeoutExpired:
            output.write('\nWQ_PROCESS_TOTAL_TIMEOUT\n');output.flush()
            try:os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:pass
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            process.wait();code=124
        return subprocess.CompletedProcess(command,code)

def run_locked_editor(script, env, log_path, engine=None, level=None, extra_args=None, total_timeout=None):
    # macOS derives UE's relative root from the executable; a symlinked engine
    # path after an external-drive move resolves project descriptors incorrectly.
    engine_root=Path(engine).expanduser().resolve() if engine else default_engine_root()
    binary=engine_root/'Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor'
    if not binary.is_file():raise FileNotFoundError(f'未找到虚幻引擎编辑器程序： {binary}')
    command=[str(binary),str(ROOT/'WordQuestUE.uproject')]
    if level:command.append(level)
    command += [f'-ExecutePythonScript={Path(script).resolve()}','-RenderOffscreen','-culture=en','-language=en','-unattended','-nosplash','-nosound','-NoEpicPortal','-stdout','-FullStdOutLogOutput']
    command += list(extra_args or [])
    return run_locked_command(command,env,log_path,total_timeout=total_timeout)
