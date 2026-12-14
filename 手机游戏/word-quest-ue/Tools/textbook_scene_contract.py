"""Pure schema/coordinate contract for textbook scene generation (no Unreal import)."""
import hashlib
import json
import math
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def read_unit(unit, source=None):
    path = Path(source) if source else ROOT / f'Content/Data/memory/textbook_scenes/unit{unit:02d}.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    validate(data)
    return data

def triple(value, name):
    if not isinstance(value, list) or len(value)!=3 or not all(type(x) in (float,int) and math.isfinite(x) for x in value):
        raise ValueError('Expected finite XYZ: '+name)
    return value

def validate(data):
    if data.get('schema')!='wordquest.textbook_scenes/1': raise ValueError('Unsupported scene schema')
    unit=data['unit']
    if type(unit)!=int or not 1<=unit<=6: raise ValueError('Invalid unit')
    ids=set(); sections=set()
    if not data.get('articles'): raise ValueError('No articles')
    for article in data['articles']:
        section=article['section']
        if section not in ('section_a','section_b','section_c') or section in sections: raise ValueError('Duplicate/invalid section')
        sections.add(section)
        expected=f'L_U{unit:02d}_{section[-1].upper()}'
        if article['level']!=expected: raise ValueError('Invalid level path')
        if not article.get('scenes'): raise ValueError('No scenes')
        for scene in article['scenes']:
            sid=scene['id']
            if not re.fullmatch(r'[A-Za-z0-9_]+',sid) or sid in ids: raise ValueError('Invalid/duplicate scene id')
            ids.add(sid); triple(scene['origin'],'origin')
            if not isinstance(scene.get('paragraphs'),list) or any(type(n)!=int or n<1 for n in scene['paragraphs']): raise ValueError('Invalid paragraph indexes')
            if not scene['paragraphs'] and not scene.get('exercises'):raise ValueError('Empty set must contain an exercise')
            if scene.get('initial_layer', 'then') not in ('then', 'now'):
                raise ValueError('无效的开场时间层：' + sid)
            transition_fields = [key for key in ('now_sentence', 'then_sentence') if key in scene]
            if len(transition_fields)>1 or any(type(scene[key]) is not int or scene[key]<1 for key in transition_fields):
                raise ValueError('无效的今昔切换句：' + sid)
            for prop in scene.get('props',[]):
                if not re.fullmatch(r'[A-Za-z0-9_]+',prop['kit']): raise ValueError('Unsafe kit name')
                triple(prop['pos'],'prop.pos'); triple(prop.get('size',[1,1,1]),'prop.size')
                if any(v<=0 for v in prop.get('size',[1,1,1])): raise ValueError('Nonpositive prop size')
                if 'fit_to_size' in prop and (type(prop['fit_to_size']) is not bool or 'size' not in prop):
                    raise ValueError('fit_to_size requires a Boolean and explicit dimensions: '+sid)
                if prop.get('layer','always') not in ('then','now','always'): raise ValueError('Invalid layer')
            names=set()
            if not scene.get('shots'): raise ValueError('Scene needs a camera')
            for shot in scene['shots']:
                if not re.fullmatch(r'[A-Za-z0-9_]+',shot['name']) or shot['name'] in names: raise ValueError('Duplicate/unsafe shot')
                names.add(shot['name']); triple(shot['pos'],'shot.pos'); triple(shot['look'],'shot.look')
                if shot['pos']==shot['look'] or not 5<=shot.get('fov',40)<=150: raise ValueError('Invalid camera')
            light=scene.get('light',{})
            if 'play_exposure_bias' in light:
                bias = light['play_exposure_bias']
                if type(bias) not in (int, float) or not math.isfinite(bias) or not -3 <= bias <= 3:
                    raise ValueError(f'第一人称曝光补偿超出范围：{scene["id"]}')
            if light.get('type','interior') not in ('sun','interior'): raise ValueError('Invalid light')
    return data

def world_cm(scene, local):
    return [(float(a)+float(b))*100 for a,b in zip(scene['origin'],local)]

def shot_camera(scene, shot, room_margin=0.35):
    """Move an external camera inside only when its authored focus lies inside an enclosed room."""
    position=[float(value) for value in shot['pos']]
    look=[float(value) for value in shot['look']]
    room=scene.get('room')
    if not room:
        return position,look
    x0,x1=map(float,room['x']);y0,y1=map(float,room['y'])
    focus_inside=x0<=look[0]<=x1 and y0<=look[1]<=y1 and 0.0<=look[2]<=float(room['height'])
    position_inside=x0<=position[0]<=x1 and y0<=position[1]<=y1 and 0.0<=position[2]<=float(room['height'])
    if focus_inside and not position_inside:
        position[0]=min(x1-room_margin,max(x0+room_margin,position[0]))
        position[1]=min(y1-room_margin,max(y0+room_margin,position[1]))
        look[2]=min(float(room['height'])-0.35,max(look[2],1.0))
    return position,look

def shot_fov(scene, shot):
    """Widen only exterior room cameras that must be clamped inside the room."""
    room=scene.get('room')
    if not room:
        return float(shot.get('fov',40))
    position=[float(value) for value in shot['pos']]
    look=[float(value) for value in shot['look']]
    x0,x1=map(float,room['x']);y0,y1=map(float,room['y'])
    focus_inside=x0<=look[0]<=x1 and y0<=look[1]<=y1 and 0<=look[2]<=float(room['height'])
    position_inside=x0<=position[0]<=x1 and y0<=position[1]<=y1 and 0<=position[2]<=float(room['height'])
    authored=float(shot.get('fov',40))
    return max(authored,80.) if focus_inside and not position_inside else authored

def scene_fog_density(scene):
    """Use a light local veil by default; only explicit authored values may add density."""
    fog=scene.get('light',{}).get('fog',{})
    value=fog.get('density',0.005) if isinstance(fog,dict) else 0.005
    if type(value) not in (int,float) or not math.isfinite(value) or not 0.0<=value<=0.2:
        raise ValueError('Scene fog density must be finite and between 0 and 0.2')
    return float(value)

def move_camera_outside_bounds(position,center,extent,margin=12.0):
    """Move a camera out through the closest AABB face without changing its target."""
    p=[float(v) for v in position];c=[float(v) for v in center];e=[max(0.,float(v)) for v in extent]
    offset=[a-b for a,b in zip(p,c)]
    if not all(abs(offset[i])<e[i] for i in range(3)):
        return p
    # Prefer moving around furniture/walls at eye level. A vertical nudge can
    # clear the camera point while leaving a chair back in the whole view ray.
    axis=min((0,1),key=lambda i:e[i]-abs(offset[i]))
    side=-1. if offset[axis]<0 else 1.
    p[axis]=c[axis]+side*(e[axis]+float(margin))
    return p

def move_camera_to_minimum_subject_distance(position,focus,distance_cm):
    """Back a camera away horizontally when collision clearance exposed a too-close view."""
    p=[float(v) for v in position];f=[float(v) for v in focus]
    dx=p[0]-f[0];dy=p[1]-f[1];distance=math.hypot(dx,dy)
    minimum=float(distance_cm)
    if distance>=minimum:return p
    if distance<1e-6:dx,dy,distance=1.0,0.0,1.0
    scale=minimum/distance
    p[0]=f[0]+dx*scale;p[1]=f[1]+dy*scale
    p[2]=max(p[2],f[2]+120.0)
    return p

def level_path(data,article): return f"/Game/Memory/Scenes/U{data['unit']:02d}/{article['level']}"

def article_source_tag(data, article):
    source = {**data, 'articles': [article]}
    digest = hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()
    return 'article-source:' + digest


def prop_tags(scene,prop,index):
    tags=['textbook_generated','set:'+scene['id'],'layer:'+prop.get('layer','always'),f'prop:{index}','kit:'+prop['kit']]
    if prop.get('word'): tags.append('word:'+prop['word'])
    return tags

def read_asset_map(source=None):
    path=Path(source) if source else ROOT/'Content/Data/memory/kit_assets.json'
    if not path.is_file(): raise FileNotFoundError(f'Required kit asset map is missing: {path}')
    data=json.loads(path.read_text(encoding='utf-8'))
    return data.get('kits',data.get('assets',data))

def asset_spec(mapping,kit):
    value=mapping.get(kit)
    if isinstance(value,str): return {'asset':value}
    return value if isinstance(value,dict) else {}

def clutter_instances(scene):
    """Deterministic scatter; source data remains immutable. Region bounds are in local metres."""
    import random
    result=[]
    for index,group in enumerate(scene.get('clutter',[])):
        rng=random.Random(group.get('seed',scene['id']+':'+str(index)))
        region=group.get('region',{}); low=region.get('min',group.get('min',[-1,-1,0])); high=region.get('max',group.get('max',[1,1,0]));triple(low,'clutter.min');triple(high,'clutter.max')
        count=group.get('count',1)
        if type(count)!=int or not 0<=count<=2000: raise ValueError('Invalid clutter count')
        for _ in range(count):
            result.append({'kit':group['kit'],'pos':[rng.uniform(a,b) for a,b in zip(low,high)],'yaw':rng.uniform(0,360),'scale':group.get('scale',1.),'size':group.get('size',[.1,.1,.1]),'layer':group.get('layer','always'),'clutter':True})
    return result

def mapped_surface_clutter(scene, clutter_assets):
    """Place deterministic CC0 tabletop objects on authored tables/counters.

    This fills scenes whose authored JSON has no `clutter` entries without
    mutating Claude's source data. Returned positions are local metres; z is
    the tabletop height, and the editor builder compensates for mesh pivots.
    """
    import hashlib
    if not isinstance(clutter_assets, dict):
        return []
    preferred = (
        'office_notepads', 'stationery_supplies', 'book_encyclopedia_set_01',
        'tea_set_01', 'ceramic_vase_01', 'alarm_clock_01', 'jug_01', 'chess_set',
    )
    available = [asset_id for asset_id in preferred if clutter_assets.get(asset_id)]
    if not available:
        return []
    surfaces = {
        'board_table', 'cafe_table', 'coffee_table', 'dining_table',
        'reading_table', 'student_desk', 'office_desk', 'home_desk',
        'kitchen_counter', 'travel_counter', 'checkout_counter', 'bank_counter',
    }
    result = []
    for prop_index, prop in enumerate(props_for(scene)):
        if prop.get('clutter') or prop.get('kit') not in surfaces:
            continue
        size = prop.get('size', [1, 1, 1])
        slots = 2 if size[0] * size[1] >= 0.8 else 1
        slots = min(slots, 2)
        for slot in range(slots):
            token = f"{scene['id']}:{prop_index}:{slot}".encode('utf-8')
            choice = int.from_bytes(hashlib.sha256(token).digest()[:4], 'big') % len(available)
            asset_id = available[choice]
            spread = min(0.18, max(0.035, size[0] * 0.18))
            cross = min(0.12, max(0.025, size[1] * 0.16))
            offset_x = (-spread if slot == 0 else spread)
            offset_y = (cross if (prop_index + slot) % 2 else -cross)
            result.append({
                'asset_id': asset_id,
                'asset': clutter_assets[asset_id],
                'pos': [prop['pos'][0] + offset_x, prop['pos'][1] + offset_y,
                        prop['pos'][2] + size[2] + 0.015],
                'target_max_m': {
                    'office_notepads': 0.18, 'stationery_supplies': 0.15,
                    'book_encyclopedia_set_01': 0.22, 'tea_set_01': 0.18,
                    'ceramic_vase_01': 0.12, 'alarm_clock_01': 0.10,
                    'jug_01': 0.12, 'chess_set': 0.16,
                }[asset_id],
                'yaw': (choice * 47 + prop_index * 31 + slot * 19) % 360,
            })
            if len(result) >= 8:
                return result
    return result

def props_for(scene): return list(scene.get('props',[]))+clutter_instances(scene)

def kit_surface_role(kit):
    """Choose a CC0 material role for unfinished geometry without claiming it is final."""
    return {
        'street':'asphalt',
        'wall':'plaster',
        'window_wall':'plaster',
        'hutong_wall':'brick',
        'rug':'carpet',
        'mall_atrium':'marble',
    }.get(kit)

def scene_surface_role(scene):
    """Choose a conservative scanned ground material from authored set contents."""
    kits={prop.get('kit') for prop in props_for(scene)}
    if 'street' in kits:
        return 'asphalt'
    if 'mall_atrium' in kits:
        return 'marble'
    outdoor={'city_skyline','network_node','storefront','shared_bike','playground','lawn','hutong_wall'}
    if kits & outdoor:
        return 'pavement'
    home={'armchair','sofa','rug','kitchen_counter','dining_table','coffee_table','home_desk'}
    if kits & home:
        return 'wood_floor'
    return 'concrete'
