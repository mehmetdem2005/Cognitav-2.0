"""Bind the specified character before executing generated scene code."""
from pathlib import Path
import hashlib
import json
import struct

MODEL = Path("assets/characters/Ada-Fethi-Notr-Dokulu.glb")
DIGEST = "eb2f051949691d4ef294798e54d4309f8fadcb4eb67780d0410d744aef9ecd66"


def describe():
    if not MODEL.is_file():
        raise ValueError(f"CHARACTER_REQUIRED: {MODEL} bulunamadı. Başka karakter üretilmeyecek.")
    data = MODEL.read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("CHARACTER_REQUIRED: GLB kimliği eşleşmedi.")
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+size])
    return [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]


START = "# COGNITAV_ACTOR_BEGIN"
END = "# COGNITAV_ACTOR_END"
IMPORT = f"""{START}
bpy.ops.import_scene.gltf(filepath={str(MODEL)!r})
actor = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
actor_mesh = next(o for o in bpy.context.scene.objects if o.type == 'MESH' and o.find_armature() == actor)
_original_character = (actor, actor_mesh)
{END}
"""
CHECK = f"""{START}
_rig, _skin = _original_character
if (_skin.name not in bpy.context.scene.objects or _skin.hide_render or
        _skin.find_armature() != _rig or len(_rig.pose.bones) != 55 or
        len(_skin.data.vertices) != 15945 or not _skin.data.materials):
    raise ValueError("CHARACTER_CHANGED: restore original visible skinned character")
{END}
"""
VIDEO_CHECK = f"""{START}
if not _rig.animation_data or not _rig.animation_data.action or not any(
        curve.data_path.startswith('pose.bones[') and len(curve.keyframe_points) >= 2
        for curve in _rig.animation_data.action.fcurves):
    raise ValueError("CHARACTER_STATIC: animate actor.pose.bones with keyframes")
{END}
"""
