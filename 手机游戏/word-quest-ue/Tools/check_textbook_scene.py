"""C7 quality gate: all-set structural audit and every-shot 2K QHD evidence.
A successful capture is not a visual PASS. Missing final assets / people / surfaces fail quality.
"""
import os,sys,json,argparse,hashlib,time,subprocess,math,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from textbook_scene_contract import ROOT,read_unit,level_path,prop_tags,props_for,read_asset_map,asset_spec,world_cm,shot_camera,shot_fov,scene_fog_density,move_camera_outside_bounds,move_camera_to_minimum_subject_distance,article_source_tag
from textbook_environment import scene_hdri_path,spawn_hdri_sky
from acceptance_resolution import SCENE_SIZE

CAPTURE_TASK_TIMEOUT_SECONDS = 240
EXPOSURE_RECAPTURE_LOW = 60.0
EXPOSURE_RECAPTURE_HIGH = 140.0
MAX_EXPOSURE_ATTEMPTS = 6

def exposure_needs_calibration(mean_luma, attempts):
 return mean_luma > 0.1 and (mean_luma < EXPOSURE_RECAPTURE_LOW or mean_luma > EXPOSURE_RECAPTURE_HIGH) and attempts < MAX_EXPOSURE_ATTEMPTS

def capture_task_expired(started, now):
 return now - started > CAPTURE_TASK_TIMEOUT_SECONDS

def run_non_reentrant(state, callback, *args):
 if state.get('tick_busy'):return False
 state['tick_busy']=True
 try:callback(*args)
 finally:state['tick_busy']=False
 return True

def load_capture_level(level_editor, path, discard_policy):
 if not level_editor.load_level(path, discard_policy):
  raise RuntimeError('Could not load textbook capture level: '+path)

from textbook_character_staging import refresh_scene_characters

def camera_obstacle_bounds(u, focus, scene_id, actors, inactive_layer):
 focus_point=[float(focus.x),float(focus.y),float(focus.z)];obstacles=[]
 for actor in actors:
  if not actor.actor_has_tag('set:'+scene_id) or actor.actor_has_tag('environment:sky') or actor.actor_has_tag('layer:'+inactive_layer):continue
  if not (isinstance(actor,u.StaticMeshActor) or actor.actor_has_tag('memory_face')
          or any(str(tag).startswith('actor:') for tag in actor.tags)):continue
  center,extent=actor.get_actor_bounds(False)
  center_values=[float(center.x),float(center.y),float(center.z)]
  extent_values=[max(0.,float(extent.x)),max(0.,float(extent.y)),max(0.,float(extent.z))]
  # Large or target meshes are subjects/shells, not useful camera collision surfaces.
  if max(extent_values)>2000.0:continue
  if all(abs(focus_point[i]-center_values[i])<=extent_values[i] for i in range(3)):continue
  obstacles.append((actor,center_values,extent_values))
 return obstacles

def resolve_camera_bounds(u, position, focus, scene_id, actors, inactive_layer):
 current=[float(position.x),float(position.y),float(position.z)];adjustments=[]
 geometry=camera_obstacle_bounds(u,focus,scene_id,actors,inactive_layer)
 # A basket or phone insert is deliberately closer than a portrait.
 # Keep the intended framing distance if an obstacle moves the camera.
 clearance_distance=min(190.0,(position-focus).length())
 clearance_extended=False
 for _ in range(len(geometry)+2):
  changed=False
  for actor,center,extent in geometry:
   before=current
   current=move_camera_outside_bounds(current,center,extent,margin=12.0)
   if current!=before:
    adjustments.append({'actor':actor.get_actor_label(),'from_cm':before,'to_cm':current})
    changed=True
  if adjustments and not clearance_extended:
   before=current
   current=move_camera_to_minimum_subject_distance(current,[focus.x,focus.y,focus.z],clearance_distance)
   if current!=before:
    adjustments.append({'actor':'camera_clearance_standoff','from_cm':before,'to_cm':current})
    clearance_extended=True
    changed=True
  if not changed:break
 return u.Vector(*current),adjustments

def expected_scene_props(scene):
 replaced=set(scene.get('room',{}).get('replaces',[]))
 return [(index,prop) for index,prop in enumerate(props_for(scene)) if prop['kit'] not in replaced]

class CharacterMaterialAudit:
 """Report missing MetaHuman texture packages referenced by visible character materials."""
 def __init__(self,u):
  self.u=u
  self.registry=u.AssetRegistryHelpers.get_asset_registry()
  self.dependencies=u.AssetRegistryDependencyOptions(
   include_soft_package_references=False,include_hard_package_references=True)
  self.checked={}

 def missing_by_material(self, actors):
  missing={}
  for actor in actors:
   if not (actor.actor_has_tag('memory_face') or any(str(tag).startswith('actor:') for tag in actor.tags)):
    continue
   for mesh in actor.get_components_by_class(self.u.SkeletalMeshComponent):
    for material in mesh.get_materials():
     if not material:continue
     path=str(material.get_path_name()).rsplit('.',1)[0]
     if path not in self.checked:
      dependencies=self.registry.get_dependencies(path,self.dependencies) or []
      self.checked[path]=sorted(str(dep) for dep in dependencies
       if str(dep).startswith('/MetaHumanCharacter/Optional/BodyTextures/')
       and not self.registry.get_assets_by_package_name(dep,True))
     if self.checked[path]:missing[path]=self.checked[path]
  return dict(sorted(missing.items()))

def editor_main(u):
 data=read_unit(int(os.environ.get('WQ_TEXTBOOK_UNIT','1')),os.environ.get('WQ_TEXTBOOK_SOURCE')); mapping=read_asset_map()
 mapping_doc=json.loads((ROOT/'Content/Data/memory/kit_assets.json').read_text())
 les=u.get_editor_subsystem(u.LevelEditorSubsystem);eas=u.get_editor_subsystem(u.EditorActorSubsystem)
 material_audit=CharacterMaterialAudit(u)
 jobs=[(a,s,shot) for a in data['articles'] for s in a['scenes'] for shot in s['shots']]
 if os.environ.get('WQ_TEXTBOOK_SECTION'):jobs=[job for job in jobs if job[0]['section']==os.environ['WQ_TEXTBOOK_SECTION']]
 if os.environ.get('WQ_TEXTBOOK_SHOT'):jobs=[job for job in jobs if job[1]['id']+'/'+job[2]['name']==os.environ['WQ_TEXTBOOK_SHOT']]
 focused=os.environ.get('WQ_FIRST_ROOM_REVIEW_DIR')
 if focused:
  from first_room_finish import SCENE,review_shots
  article,scene,_=next(job for job in jobs if job[1]['id']==SCENE)
  jobs=[(article,scene,shot) for shot in review_shots(scene)]
  focused=Path(focused).resolve()
  focused.relative_to(ROOT/'Saved/QA/image-review')
 run_id=str(time.time_ns());qa_python=os.environ.get('WQ_QA_PYTHON',sys.executable)
 results=[];state={'index':0,'task':None,'loaded':None,'posed_scene':None};u.EditorPythonScripting.set_keep_python_script_alive(True)
 def audit(article,scene,actors):
  selected=[a for a in actors if a.actor_has_tag('set:'+scene['id'])]; props=[a for a in selected if any(str(t).startswith('prop:') for t in a.tags)]; expected=expected_scene_props(scene)
  assert len(props)==len(expected),(scene['id'],len(props),len(expected))
  for i,p in expected:
   found=[a for a in props if a.actor_has_tag('prop:'+str(i))];assert len(found)==1
   assert all(found[0].actor_has_tag(t) for t in prop_tags(scene,p,i))
  for shot in scene['shots']:assert sum(a.get_actor_label()=='CAM_'+scene['id']+'_'+shot['name'] for a in selected)==1
  for person in scene.get('people',[]):assert any(a.actor_has_tag('actor:'+person['role']) for a in selected)
  issues=[];unfinished=sum(a.actor_has_tag('needs_final_asset') for a in selected);placeholders=sum(a.actor_has_tag('placeholder') for a in selected)
  if unfinished:issues.append(f'{unfinished} actors need final assets')
  if placeholders:issues.append(f'{placeholders} placeholders (including people)')
  missing_material_packages=material_audit.missing_by_material(selected)
  if missing_material_packages:
   packages=sorted({package for paths in missing_material_packages.values() for package in paths})
   issues.append('缺少 MetaHuman 人物皮肤纹理：'+', '.join(packages))
  missing_kits=sorted({p['kit'] for _,p in expected if not asset_spec(mapping,p['kit']).get('asset') or not u.EditorAssetLibrary.does_asset_exist(asset_spec(mapping,p['kit']).get('asset',''))})
  if missing_kits:issues.append('kits missing final assets: '+', '.join(missing_kits))
  for tag in ['environment:ppv','environment:fog','environment:sky']:
   if not any(a.actor_has_tag(tag) for a in selected):issues.append('missing '+tag)
  decals=[a for a in selected if a.actor_has_tag('decal') and not a.actor_has_tag('needs_final_asset')]
  if len(decals)<10:issues.append(f'decals {len(decals)}/10')
  if not any(a.actor_has_tag('clutter') for a in selected):issues.append('no CC0 clutter scatter')
  for _,p in expected:
   spec=asset_spec(mapping,p['kit'])
   if spec.get('asset') and spec.get('source')=='polyhaven' and not spec.get('quality_verified',False):issues.append('Poly Haven scan needs PBR/bevel/triangle visual review: '+p['kit'])
   elif spec.get('asset') and spec.get('source') not in ('fab','megascans','scan','polyhaven') and not spec.get('quality_verified',False):issues.append('non-scan asset needs PBR/bevel/triangle verification: '+p['kit'])
  return {'scene':scene['id'],'props':len(props),'cameras':len(scene['shots']),'decals':len(decals),'needs_final_asset':unfinished,'placeholders':placeholders,'unmapped_kits':missing_kits,'missing_character_material_packages':missing_material_packages,'quality':'FAIL' if issues else 'REVIEW_REQUIRED','issues':issues,'shots':[],'captures':[]}
 def request_screenshot(camera,path):
  task=u.AutomationLibrary.take_high_res_screenshot(*SCENE_SIZE,str(path),camera=camera,delay=3.0,force_game_view=True)
  if not task.is_valid_task():raise RuntimeError('UE high-resolution screenshot request was rejected: '+str(path))
  state.update(task=task,started=time.monotonic())
  print('WQ_C7_REQUEST_SHOT '+str(path.relative_to(ROOT)),flush=True)
 def capture_tick(dt):
  try:
   if state['task'] is None:
    if state['index']>=len(jobs):
     report=focused/'验收报告.md' if focused else ROOT/f"Saved/QA/textbook-scenes-unit{data['unit']:02d}.md"
     report.parent.mkdir(parents=True,exist_ok=True)
     failures=sum(c['capture_quality']=='FAIL' for r in results for c in r['captures'])
     report.write_text('# Textbook scene quality gate\n\n'+f'Run {run_id}; {len(jobs)} 2K QHD tiled viewport captures, {failures} pixel failures. Visual acceptance remains separate.\n\n'+ '\n'.join(f"- {r['quality']} `{r['scene']}`: {r['props']} props, {r['cameras']} cameras; "+'; '.join(r['issues']) for r in results)+'\n',encoding='utf-8')
     (report.with_suffix('.json')).write_text(json.dumps({'run_id':run_id,'capture_quality':'FAIL' if failures else 'PASS','capture_failures':failures,'resolution':list(SCENE_SIZE),'scene_source_sha256':hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest(),'scenes':results},ensure_ascii=False,indent=2));print('WQ_C7_CAPTURE_COMPLETE pixel_failures='+str(failures));sys.stdout.flush();os._exit(0)
    article,scene,shot=jobs[state['index']];path=level_path(data,article)
    if state['loaded']!=path:
     load_capture_level(les,path,u.LevelEditorUnsavedChangesPolicy.DISCARD);state['loaded']=path
    actors=list(eas.get_all_level_actors())
    # Older generated levels have a cubemap SkyLight but no visible sky.
    # Recreate the same builder backdrop transiently for P0 diagnosis; the
    # source level remains untouched until its regular rebuild is validated.
    if not any(x.actor_has_tag('set:'+scene['id']) and x.actor_has_tag('environment:hdri_backdrop') for x in actors):
     sky_path=scene_hdri_path(scene,mapping_doc)
     if sky_path and u.EditorAssetLibrary.does_asset_exist(sky_path):
      def temp_spawn(cls,label,loc,tags):
       x=eas.spawn_actor_from_class(cls,u.Vector(*loc));x.set_actor_label(label);x.set_actor_location(u.Vector(*loc),False,True);x.set_editor_property('tags',[u.Name(t) for t in ['textbook_generated']+tags]);return x
      spawn_hdri_sky(u,temp_spawn,scene,u.load_asset(sky_path));actors=list(eas.get_all_level_actors())
    legacy='source:'+hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    current=article_source_tag(data, article)
    assert any(a.get_actor_label()=='TEXTBOOK_SOURCE_METADATA'
               and (a.actor_has_tag(current) or a.actor_has_tag(legacy)) for a in actors), '篇章场景数据已变化，需要重建'
    if not any(r['scene']==scene['id'] for r in results):results.append(audit(article,scene,actors))
    inactive_layer='then' if scene.get('initial_layer')=='now' else 'now'
    for a in actors:
     is_set=any(str(t).startswith('set:') for t in a.tags)
     if is_set:
      active=a.actor_has_tag('set:'+scene['id'])
      # Match the game's initial period on each set. Showing the two
      # periods together makes coincident meshes (e.g. the boards) overlap.
      visible=active and not a.actor_has_tag('layer:'+inactive_layer)
      a.set_is_temporarily_hidden_in_editor(not visible)
      a.set_actor_hidden_in_game(not visible)
      if isinstance(a,u.PostProcessVolume):a.set_editor_property('enabled',active)
      for light in a.get_components_by_class(u.LightComponent):light.set_visibility(active)
      if not focused and active and a.actor_has_tag('environment:fog'):
       local_fog=a.get_component_by_class(u.LocalFogVolumeComponent)
       local_fog.set_editor_property('radial_fog_extinction',scene_fog_density(scene))
     if isinstance(a,u.ExponentialHeightFog):
      fog_component=a.get_component_by_class(u.ExponentialHeightFogComponent)
      fog_component.set_editor_property('fog_density',0.0015)
    if state['posed_scene']!=scene['id']:
     state['head_anchors']=refresh_scene_characters(u,actors,scene['id']);state['posed_scene']=scene['id']
    camera_label='CAM_'+scene['id']+'_'+shot['name']
    cam=next((a for a in actors if a.get_actor_label()==camera_label),None)
    if cam is None:
     if not focused: raise RuntimeError('关卡缺少拍摄机位：'+camera_label)
     cam=eas.spawn_actor_from_class(u.CineCameraActor,u.Vector(*world_cm(scene,shot['pos'])))
     cam.set_actor_label(camera_label)
    state['camera']=cam
    saved_camera_location=cam.get_actor_location();saved_camera_rotation=cam.get_actor_rotation()
    # Use the engine's high-resolution viewport capture: it renders in tiles
    # and stitches them, avoiding a large SceneCapture render target.
    camera_position,camera_look=shot_camera(scene,shot)
    requested_location=u.Vector(*world_cm(scene,camera_position));look=u.Vector(*world_cm(scene,camera_look))
    location,camera_adjustments=resolve_camera_bounds(u,requested_location,look,scene['id'],actors,inactive_layer)
    rotation=u.MathLibrary.find_look_at_rotation(location,look)
    cam.set_actor_location(location,False,True);cam.set_actor_rotation(rotation,False)
    cine=cam.get_cine_camera_component(); filmback=cine.get_editor_property('filmback')
    if not shot.get('focal_length'):
     cine.set_editor_property('current_focal_length',filmback.sensor_width/(2*math.tan(math.radians(shot_fov(scene,shot))*.5)))
    if focused:
     focus=cine.get_editor_property('focus_settings')
     focus.set_editor_property('focus_method',u.CameraFocusMethod.MANUAL)
     focus.set_editor_property('manual_focus_distance',(look-location).length())
     cine.set_editor_property('focus_settings',focus)
     cine.set_editor_property('current_aperture',16.)
    volumes=[a for a in actors if isinstance(a,u.PostProcessVolume) and a.get_editor_property('enabled')];assert len(volumes)==1,'Exactly one set PPV must be active'
    volume=volumes[0];volume.set_editor_property('unbound',True);volume.set_editor_property('blend_weight',1.)
    settings=volume.get_editor_property('settings')
    for name,value in [('auto_exposure_method',u.AutoExposureMethod.AEM_MANUAL),('auto_exposure_apply_physical_camera_exposure',False),('motion_blur_amount',0.),('depth_of_field_fstop',16. if focused else 11.),('depth_of_field_focal_distance',(look-location).length())]:
     settings.set_editor_property('override_'+name,True);settings.set_editor_property(name,value)
    settings.set_editor_property('override_auto_exposure_bias',True);volume.set_editor_property('settings',settings)
    cine.set_editor_property('post_process_settings',settings);cine.set_editor_property('post_process_blend_weight',1.)
    u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(location,rotation)
    intersections=[];lights=[]
    for actor,center,extent in camera_obstacle_bounds(u,look,scene['id'],actors,inactive_layer):
     if all(abs([location.x,location.y,location.z][i]-center[i])<extent[i] for i in range(3)):
      intersections.append(actor.get_actor_label())
    for a in actors:
     if not a.actor_has_tag('set:'+scene['id']):continue
     for lc in a.get_components_by_class(u.LocalLightComponent):lights.append({'actor':a.get_actor_label(),'intensity':lc.intensity,'attenuation_radius_cm':lc.attenuation_radius,'distance_to_subject_cm':(a.get_actor_location()-look).length()})
    folder=focused if focused else ROOT/'Saved/QA/scenes'/scene['id']
    folder.mkdir(parents=True,exist_ok=True)
    name=(f"{state['index']+1:02d}-" if focused else '')+shot['name']
    path=folder/(name+'.png')
    if state.get('attempts') is None and path.exists():
     archive=ROOT/'Saved/Textbook/CaptureHistory'/run_id/scene['id'];archive.mkdir(parents=True,exist_ok=True);shutil.copy2(path,archive/path.name)
    state.update(scene=scene,shot=shot,path=path,volume=volume,cine=cine,attempts=[],metadata={'saved_camera':str(saved_camera_location),'saved_rotation':str(saved_camera_rotation),'schema_camera':world_cm(scene,shot['pos']),'capture_camera':str(location),'camera_adjustments':camera_adjustments,'active_ppv':volume.get_actor_label(),'camera_bounds_intersections':intersections,'head_anchors':state['head_anchors'],'local_lights':lights})
    request_screenshot(cam,path)
    return
   if capture_task_expired(state['started'],time.monotonic()):raise TimeoutError('UE high-resolution screenshot timed out: '+str(state['path']))
   if not state['task'].is_task_done():return
   path=state['path']
   if not path.is_file():raise RuntimeError('UE screenshot task completed without producing an image: '+str(path))
   audit_process=subprocess.run([qa_python,str(ROOT/'Tools/textbook_capture_quality.py'),str(path)],capture_output=True,text=True,timeout=120)
   if audit_process.returncode:raise RuntimeError('Pixel gate unavailable: '+audit_process.stderr)
   metrics=json.loads(audit_process.stdout);settings=state['volume'].get_editor_property('settings');bias=float(settings.auto_exposure_bias)
   state['attempts'].append({'mean_luma':metrics['mean_luma'],'exposure_bias':bias,'capture_seconds':round(time.monotonic()-state['started'],3)})
   mean=metrics['mean_luma']
   if exposure_needs_calibration(mean,len(state['attempts'])):
    # Calibrate exposure only for a rendered image with substantial visible content.
    change=max(-2.,min(2.,math.log2(100./mean)*1.4));settings.set_editor_property('auto_exposure_bias',max(-10.,min(8.,bias+change)));state['volume'].set_editor_property('settings',settings);state['cine'].set_editor_property('post_process_settings',settings);request_screenshot(state['camera'],path);return
   metrics.update(state['metadata']);metrics.update(run_id=run_id,exposure_bias=bias,capture_method='ue_automation_high_res_tiled_viewport',attempts=state['attempts']);metrics['path']=str(path.relative_to(ROOT))
   results[-1]['captures'].append(metrics);results[-1]['shots'].append(str(path.relative_to(ROOT)))
   if metrics['capture_quality']=='FAIL':results[-1]['quality']='FAIL';results[-1]['issues'].append('capture '+path.name+': '+', '.join(metrics['issues']))
   if metrics.get('camera_bounds_intersections'):
    results[-1]['quality']='FAIL';results[-1]['issues'].append('camera remains inside geometry: '+path.name+': '+', '.join(metrics['camera_bounds_intersections']))
   print('WQ_C7_SHOT '+json.dumps(metrics),flush=True);state.update(index=state['index']+1,task=None,attempts=None)
  except Exception:
   import traceback;traceback.print_exc();sys.stderr.flush();os._exit(1)
 def tick(dt):
  run_non_reentrant(state,capture_tick,dt)
 u.register_slate_post_tick_callback(tick)

def cli():
 from ue_character_common import run_locked_editor
 p=argparse.ArgumentParser();p.add_argument('--unit',type=int,default=1);p.add_argument('--source');p.add_argument('--section');p.add_argument('--shot');p.add_argument('--first-room-review',action='store_true');a=p.parse_args();read_unit(a.unit,a.source)
 if a.first_room_review and (a.unit!=1 or a.section or a.shot or a.source):
  p.error('--first-room-review 只适用于第一单元完整客厅机位')
 from PIL import Image
 env={'WQ_TEXTBOOK_UNIT':str(a.unit),'WQ_QA_PYTHON':sys.executable}
 if a.source:env['WQ_TEXTBOOK_SOURCE']=str(Path(a.source).resolve())
 if a.section:env['WQ_TEXTBOOK_SECTION']=a.section
 if a.shot:env['WQ_TEXTBOOK_SHOT']=a.shot
 folder=None
 if a.first_room_review:
  folder=ROOT/'Saved/QA/image-review'/f'unit01-first-room-{time.time_ns()}'
  env['WQ_FIRST_ROOM_REVIEW_DIR']=str(folder)
 log=ROOT/'Saved/Textbook/unit01-first-room-review.log' if folder else ROOT/f'Saved/Textbook/unit{a.unit:02d}-check.log'
 r=run_locked_editor(__file__,env,log,total_timeout=3600)
 if r.returncode or 'WQ_C7_CAPTURE_COMPLETE' not in log.read_text(errors='replace'):raise SystemExit('Scene validation failed: '+str(log))
 report_path=folder/'验收报告.json' if folder else ROOT/f'Saved/QA/textbook-scenes-unit{a.unit:02d}.json'
 report=json.loads(report_path.read_text())
 print('像素检查：',report['capture_quality'],'；美术未通过场景数：',sum(s['quality']=='FAIL' for s in report['scenes']))
 if folder:
  from make_textbook_grids import make_grids
  pages=make_grids(report_path,folder,unit=1)
  if len(pages)!=1 or len(report['scenes'][0]['captures'])!=9:
   raise RuntimeError('客厅验收必须包含九个机位')
  print('客厅九宫格：',pages[0])
 elif not a.section and not a.shot:
  from package_textbook_images import package_images
  print('图片验收文件夹：',package_images(a.unit,a.source))
 if report['capture_failures']:raise SystemExit(2)
if __name__=='__main__':
 try:import unreal
 except ImportError:cli()
 else:
  try:editor_main(unreal)
  except Exception:
   import traceback;traceback.print_exc();sys.stderr.flush();os._exit(1)
