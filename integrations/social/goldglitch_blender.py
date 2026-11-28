"""Escenas 3D de Blender para el gancho de los videos (gratis, en tu PC con la RTX 3050).

Se ejecuta con Blender en modo fondo:
    blender -b -P goldglitch_blender.py -- '{"escena":"numero","texto":"88%","seg":4,"out":"C:/.../clip.mp4"}'
o importando bpy (pip install bpy, Python 3.11).

Escenas (rotan, para que ningún video se vea igual):
  numero   el dato en oro 3D cae del cielo y aterriza en un piso de espejo, con el estadio de fondo
  balon    un balón real rueda por el césped del estadio y sale disparado en cámara lenta
  reloj    un reloj flota y gira sobre la cancha (para ganchos de minutos/tiempo)
  orbita   la cámara orbita el balón suspendido en el aire, con el dato flotando detrás
Recursos gratis (CC0) de Poly Haven: estadios en 360° y modelos (balón, reloj); se descargan solos la primera vez.
Motor: EEVEE en la GPU (rápido); CYCLES si no hay GPU. Salida: PNG por cuadro + MP4 (ffmpeg).
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import urllib.request

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.environ.get("EGG_ASSETS", os.path.join(HERE, "redes_3d"))
HDRIS = ("stadium_01", "orlando_stadium", "ushaka_dolphin_stadium")
GOLD = (1.0, 0.76, 0.32, 1)


# ------------------------------------------------------------------ assets (Poly Haven, CC0)
def _get(url: str, path: str) -> str:
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        urllib.request.urlretrieve(url, path)
    return path


def hdri(name: str) -> str:
    return _get(f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/{name}_2k.hdr", os.path.join(ASSETS, f"{name}.hdr"))


def model(name: str) -> str:
    d = os.path.join(ASSETS, name)
    g = os.path.join(d, f"{name}.gltf")
    if not os.path.exists(g):
        info = json.load(urllib.request.urlopen(f"https://api.polyhaven.com/files/{name}"))["gltf"]["1k"]["gltf"]
        _get(info["url"], g)
        for rel, f in info.get("include", {}).items():
            _get(f["url"], os.path.join(d, rel))
    return g


# ------------------------------------------------------------------ scene setup
def reset(w: int, h: int, fps: int, frames: int, engine: str) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, frames
    sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    sc.view_settings.look = "AgX - Punchy" if sc.view_settings.view_transform == "AgX" else "None"
    sc.render.use_motion_blur = True
    if engine == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.samples = int(os.environ.get("EGG_SAMPLES", "24"))
        sc.cycles.use_denoising = True
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "CUDA"
            prefs.get_devices()
            for d in prefs.devices:
                d.use = True
            sc.cycles.device = "GPU" if any(d.type == "CUDA" for d in prefs.devices) else "CPU"
        except Exception:
            sc.cycles.device = "CPU"
    else:
        sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
        ee = sc.eevee
        for attr, val in (("taa_render_samples", 32), ("use_raytracing", True), ("use_shadows", True)):
            if hasattr(ee, attr):
                setattr(ee, attr, val)
    # glow on bright golds and lights (compositor); Blender 4.x uses scene.node_tree, 5.x a compositing node group
    try:
        glare(sc)
    except Exception as e:
        print("sin glow:", e)


def glare(sc) -> None:
    if hasattr(sc, "node_tree") or not hasattr(sc, "compositing_node_group"):
        sc.use_nodes = True
        nt = sc.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("CompositorNodeComposite")
        out_in = out.inputs["Image"]
    else:
        nt = bpy.data.node_groups.new("EGG_Comp", "CompositorNodeTree")
        nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        out = nt.nodes.new("NodeGroupOutput")
        out_in = out.inputs[0]
        sc.compositing_node_group = nt
    rl = nt.nodes.new("CompositorNodeRLayers")
    gl = nt.nodes.new("CompositorNodeGlare")
    for attr, val in (("glare_type", "FOG_GLOW"), ("quality", "HIGH"), ("threshold", 0.8), ("size", 8)):
        if hasattr(gl, attr):
            try:
                setattr(gl, attr, val)
            except Exception:
                pass
    for name, val in (("Type", "Fog Glow"), ("Threshold", 0.8), ("Size", 0.6), ("Strength", 0.6)):
        if name in gl.inputs:
            try:
                gl.inputs[name].default_value = val
            except Exception:
                pass
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
    nt.links.new(gl.outputs["Image"], out_in)


def world(name: str, strength: float = 1.0, blur: float = 0.0, rot: float = 0.0) -> None:
    w = bpy.data.worlds.new("W")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out, bg, env = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(hdri(name))
    mp, tc = nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexCoord")
    mp.inputs["Rotation"].default_value[2] = rot
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    bg.inputs["Strength"].default_value = strength
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def mat(name: str, color, metal: float = 0.0, rough: float = 0.5, emit: float = 0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        key = "Emission Color" if "Emission Color" in b.inputs else "Emission"
        b.inputs[key].default_value = color
        b.inputs["Emission Strength"].default_value = emit
    return m


def grass_mat():
    """Mowed stripes + fine noise bump: reads as a real pitch from low angles."""
    m = bpy.data.materials.new("Grass")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    wave, ramp, noise, bump, mix = (nt.nodes.new(t) for t in ("ShaderNodeTexWave", "ShaderNodeValToRGB", "ShaderNodeTexNoise",
                                                                  "ShaderNodeBump", "ShaderNodeMixRGB"))
    wave.wave_type, wave.inputs["Scale"].default_value, wave.inputs["Distortion"].default_value = "BANDS", 18.0, 0.0
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = (0.006, 0.045, 0.006, 1)
    ramp.color_ramp.elements[1].position = 0.5
    ramp.color_ramp.elements[1].color = (0.012, 0.075, 0.01, 1)
    noise.inputs["Scale"].default_value = 2500
    noise.inputs["Detail"].default_value = 8
    mix.blend_type, mix.inputs["Fac"].default_value = "MULTIPLY", 0.25
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs[1])
    nt.links.new(noise.outputs["Color"], mix.inputs[2])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    bump.inputs["Strength"].default_value = 0.9
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.85
    return m


def camera(loc, look, lens: float = 50, fstop: float = 2.8, focus=None):
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.data.lens = lens
    cam.location = loc
    target = bpy.data.objects.new("Target", None)
    bpy.context.collection.objects.link(target)
    target.location = look
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    cam.data.dof.focus_object = focus or target
    return cam, target


def key(obj, frame: int, **props) -> None:
    for k, v in props.items():
        setattr(obj, k, v)
        obj.keyframe_insert(data_path=k, frame=frame)


def ease_all() -> None:
    for a in bpy.data.actions:
        for fc in getattr(a, "fcurves", []):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "AUTO"


def area(loc, energy: float, size: float = 4, color=(1, 0.95, 0.85)):
    l = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA"))
    bpy.context.collection.objects.link(l)
    l.location = loc
    l.data.energy, l.data.size, l.data.color = energy, size, color
    t = l.constraints.new("TRACK_TO")
    tgt = bpy.data.objects.new("LT", None)
    bpy.context.collection.objects.link(tgt)
    t.target, t.track_axis, t.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    return l


def import_model(name: str, scale: float = 1.0, keep: str = ""):
    """Import a Poly Haven model, centred at the origin. keep: only the meshes whose name has it (e.g. the inflated ball)."""
    bpy.ops.import_scene.gltf(filepath=model(name))
    objs = list(bpy.context.selected_objects)
    if keep:
        for o in [o for o in objs if o.type == "MESH" and keep not in o.name]:
            objs.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)
    for o in objs:
        if o.parent is None and o.type == "MESH":
            o.location = (0, 0, 0)
    root = bpy.data.objects.new(name + "_root", None)
    bpy.context.collection.objects.link(root)
    for o in objs:
        if o.parent is None:
            o.parent = root
    root.scale = (scale, scale, scale)
    return root


def gold_text(txt: str, size: float = 1.0):
    cu = bpy.data.curves.new("T", "FONT")
    cu.body = txt
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = 0.12, 0.025, 4
    cu.size = size
    o = bpy.data.objects.new("Txt", cu)
    bpy.context.collection.objects.link(o)
    o.rotation_euler = (math.radians(90), 0, 0)
    o.data.materials.append(mat("Gold", GOLD, metal=1.0, rough=0.18))
    return o


# ------------------------------------------------------------------ scenes
def scene_numero(p: dict, F: int, rng: random.Random) -> None:
    world(rng.choice(HDRIS), strength=0.55, rot=rng.uniform(0, 6.28))
    bpy.ops.mesh.primitive_plane_add(size=60)
    fl = bpy.context.active_object
    fl.data.materials.append(mat("Mirror", (0.02, 0.02, 0.025, 1), metal=0.6, rough=0.08))
    t = gold_text(p.get("texto") or "88%", size=1.6)
    t.location = (0, 0, 9)
    key(t, 1, location=Vector((0, 0, 9)), rotation_euler=Euler((math.radians(60), math.radians(-25), math.radians(40))))
    land = int(F * 0.45)
    key(t, land, location=Vector((0, 0, 0.75)), rotation_euler=Euler((math.radians(90), 0, 0)))
    key(t, land + 4, location=Vector((0, 0, 0.95)))
    key(t, land + 9, location=Vector((0, 0, 0.75)))
    key(t, F, location=Vector((0, 0, 0.8)), rotation_euler=Euler((math.radians(90), 0, math.radians(rng.choice((-8, 8))))))
    area((3, -4, 5), 900, 3)
    area((-4, -2, 3), 300, 6, (0.75, 0.85, 1))
    cam, tgt = camera((0, -9, 1.6), (0, 0, 1.2), lens=45, fstop=2.0)
    key(cam, 1, location=Vector((rng.uniform(-2, 2), -10, 3.2)))
    key(cam, F, location=Vector((rng.uniform(-1, 1), -6.2, 1.2)))
    ease_all()


def scene_balon(p: dict, F: int, rng: random.Random) -> None:
    world(rng.choice(HDRIS), strength=0.9, rot=rng.uniform(0, 6.28))
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.context.active_object.data.materials.append(grass_mat())
    ball = import_model("football", 1.0, keep="inflated")
    r = 0.11
    ball.location = (0, 6, r)
    area((1.5, -1, 3), 250, 2)
    hit = int(F * 0.55)
    key(ball, 1, location=Vector((0, 6, r)), rotation_euler=Euler((0, 0, 0)))
    key(ball, hit, location=Vector((0, 0.4, r)), rotation_euler=Euler((math.radians(-520), 0, 0)))
    key(ball, F, location=Vector((rng.uniform(-0.15, 0.15), -0.55, 0.75)), rotation_euler=Euler((math.radians(-900), math.radians(90), 0)))
    cam, tgt = camera((0.35, -1.3, 0.18), (0, 1.5, 0.15), lens=28, fstop=1.6, focus=ball)
    key(tgt, 1, location=Vector((0, 4, 0.14)))
    key(tgt, hit, location=Vector((0, 0.4, 0.14)))
    key(tgt, F, location=Vector((0, -0.55, 0.72)))
    key(cam, F, location=Vector((0.55, -1.8, 0.45)))
    ease_all()


def scene_reloj(p: dict, F: int, rng: random.Random) -> None:
    world(rng.choice(HDRIS), strength=0.7, rot=rng.uniform(0, 6.28))
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.context.active_object.data.materials.append(grass_mat())
    clk = import_model("alarm_clock_01", 9.0)
    key(clk, 1, location=Vector((0, 0, 3.5)), rotation_euler=Euler((0, 0, math.radians(-40))))
    key(clk, F, location=Vector((0, 0, 2.6)), rotation_euler=Euler((math.radians(8), 0, math.radians(40))))
    area((2, -3, 6), 600, 4)
    cam, tgt = camera((0, -7, 1.0), (0, 0, 2.6), lens=35, fstop=2.8)
    key(cam, 1, location=Vector((-3, -7.5, 0.6)))
    key(cam, F, location=Vector((2, -5.5, 1.8)))
    ease_all()


def scene_orbita(p: dict, F: int, rng: random.Random) -> None:
    world(rng.choice(HDRIS), strength=0.8, rot=rng.uniform(0, 6.28))
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.context.active_object.data.materials.append(grass_mat())
    ball = import_model("football", 4.0, keep="inflated")
    ball.location = (0, 0, 1.4)
    key(ball, 1, rotation_euler=Euler((0, 0, 0)))
    key(ball, F, rotation_euler=Euler((math.radians(120), math.radians(40), math.radians(200))))
    t = gold_text(p.get("texto") or "88%", size=1.3)
    t.location = (0, 3.5, 2.4)
    cam, tgt = camera((0, -4, 1.6), (0, 0, 1.5), lens=32, fstop=2.2, focus=ball)
    steps = 6
    for i in range(steps + 1):
        a = -0.9 + 1.8 * i / steps
        key(cam, 1 + int((F - 1) * i / steps), location=Vector((math.sin(a) * 3.6, -math.cos(a) * 3.6, 1.2 + 0.6 * i / steps)))
    area((2, -3, 5), 500, 3)
    ease_all()


SCENES = {"numero": scene_numero, "balon": scene_balon, "reloj": scene_reloj, "orbita": scene_orbita}


def render(p: dict) -> str:
    fps = int(p.get("fps", 24))
    F = max(24, int(float(p.get("seg", 4)) * fps))
    w, h = int(p.get("w", 1080)), int(p.get("h", 1920))
    reset(w, h, fps, F, p.get("motor", os.environ.get("EGG_MOTOR", "EEVEE")).upper())
    rng = random.Random(p.get("semilla", 1))
    SCENES[p.get("escena", "numero")](p, F, rng)
    sc = bpy.context.scene
    out = p["out"]
    frames_dir = os.path.splitext(out)[0] + "_frames"
    os.makedirs(frames_dir, exist_ok=True)
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    sc.render.filepath = os.path.join(frames_dir, "f_")
    if p.get("solo_cuadros"):
        for f in p["solo_cuadros"]:
            sc.frame_set(int(f))
            sc.render.filepath = os.path.join(frames_dir, f"still_{int(f):04d}")
            bpy.ops.render.render(write_still=True)
        return frames_dir
    bpy.ops.render.render(animation=True)
    import subprocess
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = "ffmpeg"
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(frames_dir, "f_%04d.jpg"),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out], check=True)
    return out


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    print(render(json.loads(args[0]) if args else {"escena": "numero", "out": os.path.join(HERE, "prueba.mp4")}))
