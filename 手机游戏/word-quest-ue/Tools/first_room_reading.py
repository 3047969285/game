"""Stage Paul's held book and author its original printed pages."""
import math
from pathlib import Path

from first_room_furnishings import _finish, _photo
from first_room_tea import _mesh, _surface

BOOK_ART = Path(__file__).resolve().parents[1] / 'SourceArt/Props/OfflineDay'
PRINT = 'T_OfflineDayReadingBook'
BOOK_SOCKET = 'OfflineDayReadingBook'
PAGES = (
    (
        'A Quiet Morning',
        'The light moved across the floor long before anyone spoke. It caught the rim of a cup and went on toward the window. Outside, a branch touched the glass once and fell still.',
        'He had read the same paragraph the day before. This time he stopped at the line about a road that vanished beyond a ridge. He put his thumb there to hold the place.',
        'In the next room a chair scraped against the boards. From the table came the soft sound of a chess piece being set down.',
    ),
    (
        'The Road Home',
        'They left the main road where the stone wall ended and followed the path between the fields. The wind had turned, carrying the smell of rain from the far side of the valley.',
        'At the bend the house came into view. One window was open. She could hear a kettle inside and see the curtains move in the draft.',
        'For a while they stood at the gate listening. Then he took the key from his coat pocket and they walked in together.',
    ),
)


def write_book_art():
    from PIL import Image, ImageDraw, ImageFont
    from random import Random
    from textwrap import wrap

    size = 2048
    rand = Random(331)
    grain = bytes(rand.randrange(237, 247) for _ in range(size*size))
    stock = Image.frombytes('L', (size,size), grain)
    image = Image.merge('RGB', (stock, stock.point(lambda p:p-5), stock.point(lambda p:p-17)))
    draw = ImageDraw.Draw(image)
    fonts = Path('/System/Library/Fonts/Supplemental')
    body = ImageFont.truetype(str(fonts/'Georgia.ttf'), 45)
    title = ImageFont.truetype(str(fonts/'Georgia Bold.ttf'), 66)
    detail = ImageFont.truetype(str(fonts/'Georgia Italic.ttf'), 32)
    ink = (54,46,36)
    for index, (heading, *paragraphs) in enumerate(PAGES):
        x = index*1024+108
        draw.text((x,170), 'CHAPTER ' + ('IV' if not index else 'V'), font=detail, fill=ink)
        draw.text((x,253), heading, font=title, fill=ink)
        draw.line((x,355,x+796,355), fill=(127,111,89), width=3)
        y = 457
        for paragraph in paragraphs:
            for line in wrap(paragraph, width=34):
                draw.text((x,y), line, font=body, fill=ink)
                y += 61
            y += 42
        draw.text((index*1024+512,1852),str(48+index),font=detail,fill=ink,anchor='mt')
    BOOK_ART.mkdir(parents=True,exist_ok=True)
    image.save(BOOK_ART/(PRINT+'.jpg'),quality=92,subsampling=0)


def pose_book(u, eas, actor, scene_id):
    body, = (component for component in actor.get_components_by_class(u.SkeletalMeshComponent)
             if component.get_name() == 'Body')
    for bone in ('hand_l', 'hand_r', 'pelvis'):
        if body.get_bone_index(bone) < 0:
            raise RuntimeError(f'客厅读书动作缺少骨骼：{bone}')
    left = body.get_socket_location('hand_l')
    right = body.get_socket_location('hand_r')
    midpoint = (left + right)*.5
    across = left-right
    span = across.length()
    if not 24. < span < 34.5:
        raise RuntimeError(f'阅读托手距离不合理：{span:.2f} cm')
    across = across / span
    ahead = midpoint-body.get_socket_location('pelvis')
    ahead.z = 0.
    ahead = ahead-across*(ahead.x*across.x+ahead.y*across.y+ahead.z*across.z)
    if ahead.length() < 12.:
        raise RuntimeError('无法确定书页朝向')
    ahead = ahead / ahead.length()
    up = u.Vector(0.,0.,1.)
    tilt = math.radians(25.)
    depth = ahead*math.cos(tilt)+up*math.sin(tilt)
    # The mesh opens towards the reader, with its top face facing the ceiling.
    normal = u.MathLibrary.cross_vector_vector(across,depth)
    if normal.z < .70:
        raise RuntimeError(f'阅读书页朝上校验失败：{normal}')
    normal=normal/normal.length()
    scale=span/27.8
    center = midpoint + depth*(8.8*scale) + normal*(1.25*scale)
    rotation = u.MathLibrary.make_rot_from_xy(across, depth)
    book = eas.spawn_actor_from_class(u.StaticMeshActor, center, rotation)
    if not book:
        raise RuntimeError('无法创建 Paul 手中的书')
    book.set_actor_label('FINISH_'+scene_id+'_paul_open_book')
    book.set_editor_property('tags', list(map(u.Name, ('textbook_generated','set:'+scene_id,'layer:always',
                           'first_room_finish','clutter','source:authored','prop_visual:held_book'))))
    mp = u.MaterialProperty
    print_mat = _finish(u,'M_OfflineDayReadingPrint',_photo(u,PRINT),.84,.15)
    binding_mat = _surface(u,'M_OfflineDayBookBinding',(.055,.095,.073),
                           ((.75,mp.MP_ROUGHNESS),(.19,mp.MP_SPECULAR)))
    edges = _surface(u,'M_OfflineDayBookPaperEdge',(.71,.625,.474),
                     ((.86,mp.MP_ROUGHNESS),(.14,mp.MP_SPECULAR)))
    mesh = _mesh(u,'reading_book',28.8,{'Binding':binding_mat,'Print':print_mat,'PaperEdges':edges})
    component=book.static_mesh_component
    component.set_mobility(u.ComponentMobility.MOVABLE)
    component.set_static_mesh(mesh)
    component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    book.set_actor_location_and_rotation(center, rotation, False, True)
    if ((book.get_actor_location() - center).length() > .1
            or (book.get_actor_forward_vector() - across).length() > .01
            or (book.get_actor_up_vector() - normal).length() > .01):
        raise RuntimeError('书的世界位置或纸面朝向与阅读姿势不一致')
    book.set_actor_scale3d(u.Vector(scale, scale, scale))
    hand = u.Name('hand_l')
    local = u.MathLibrary.make_relative_transform(book.get_actor_transform(), body.get_socket_transform(hand))
    reader_mesh = body.get_skeletal_mesh_asset()
    socket = u.find_object(reader_mesh, BOOK_SOCKET)
    if socket is None:
        socket = u.new_object(u.SkeletalMeshSocket, outer=reader_mesh, name=BOOK_SOCKET)
        socket.set_socket_parent(reader_mesh, hand)
        reader_mesh.add_socket(socket, False)
        previous = socket.get_editor_property('socket_name')
        editor = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        if not editor.rename_socket(reader_mesh, previous, u.Name(BOOK_SOCKET)):
            raise RuntimeError('无法创建 Paul 专用阅读挂点')
    socket.modify()
    socket.set_socket_local_transform(local)
    if not body.does_socket_exist(BOOK_SOCKET) or not u.EditorAssetLibrary.save_loaded_asset(reader_mesh, False):
        raise RuntimeError('无法保存 Paul 专用阅读挂点')
    # Blueprint reconstruction snaps child actors back to their attachment socket.
    snap = u.AttachmentRule.SNAP_TO_TARGET
    if not book.attach_to_component(body, u.Name(BOOK_SOCKET), snap, snap, snap, False):
        raise RuntimeError('无法把书挂到 Paul 的托书手骨')
    if ((book.get_actor_location() - center).length() > .1
            or book.get_actor_up_vector().z < .70):
        raise RuntimeError('书在托手上的位置或纸面方向异常')
    return {'grip_width_cm': round(span,3), 'page_normal_z': round(normal.z,3),
            'body_socket': BOOK_SOCKET}


if __name__ == '__main__':
    write_book_art()
