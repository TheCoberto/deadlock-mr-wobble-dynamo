"""Renders Mr. Wobble's hero portraits (raw, transparent) for the game's UI.

    blender -b --factory-startup --python make_portraits.py

Writes 2x-size PNGs to ..\\tools\\bassline-dynamo\\portraits_raw\\; make_ui.ps1
then scales them to the game's sizes, adds the cracked and sparkly variants
and puts them under addon\\panorama\\images\\heroes as Dynamo's (sumo_*) files.
"""
import bpy
import math
from mathutils import Matrix, Vector
from pathlib import Path

root = Path(r"C:\Repos\Mods\Deadlock")
repository = root / "deadlock-mr-wobble-dynamo"
out = root / "tools/bassline-dynamo/portraits_raw"
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(root / "tools/bassline-dynamo/bassline_dynamo.blend"))
scene = bpy.context.scene
armature = next(o for o in scene.objects if o.type == "ARMATURE")
armature.hide_render = True
armature.data.pose_position = "POSE"


def turn(bone, axis, degrees):
    pose_bone = armature.pose.bones[bone]
    head = pose_bone.matrix.to_translation()
    pose_bone.matrix = (Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, axis)
                        @ Matrix.Translation(-head) @ pose_bone.matrix)
    bpy.context.view_layer.update()


def reset():
    for pose_bone in armature.pose.bones:
        pose_bone.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


# Glowing glyph, as in the promo.
material = bpy.data.materials["bassline"]
nodes, links = material.node_tree.nodes, material.node_tree.links
shader = nodes["Principled BSDF"]
colour = next(n for n in nodes if n.type == "TEX_IMAGE")
glow = nodes.new("ShaderNodeTexImage")
glow.image = bpy.data.images.load(str(repository / "addon/materials/bassline/bassline_glow.png"))
glow.image.colorspace_settings.name = "Non-Color"
strength = nodes.new("ShaderNodeMath")
strength.operation = "MULTIPLY"
strength.inputs[1].default_value = 5.0
links.new(glow.outputs["Color"], strength.inputs[0])
links.new(colour.outputs["Color"], shader.inputs["Emission Color"])
links.new(strength.outputs[0], shader.inputs["Emission Strength"])
shader.inputs["Roughness"].default_value = 0.62


def light(kind, location, rgb, energy, size, target=(0, 0, 1.9)):
    data = bpy.data.lights.new(kind, "AREA")
    data.color, data.energy, data.size = rgb, energy, size
    obj = bpy.data.objects.new(kind, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()


light("key", (2.5, -4.5, 3.6), (1.0, 0.93, 0.85), 380, 3.0)
light("fill", (-4.0, -3.0, 2.0), (0.55, 0.45, 1.0), 90, 4.0)
light("rim_pink", (-2.6, 2.6, 3.0), (1.0, 0.15, 0.55), 480, 1.6)
light("rim_mint", (2.8, 2.4, 2.6), (0.25, 1.0, 0.80), 320, 1.6)
world = bpy.data.worlds.new("world")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.03, 0.02, 0.05, 1)
scene.world = world

camera_data = bpy.data.cameras.new("camera")
camera_data.sensor_fit = "VERTICAL"
camera = bpy.data.objects.new("camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera

scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 64
scene.render.film_transparent = True
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception as error:
    print("look not set:", error)
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"


def shot(name, size, eye, target, frame_height, glyph=5.0):
    """frame_height: metres of the subject the picture's height covers."""
    scene.render.resolution_x, scene.render.resolution_y = size
    eye, target = Vector(eye), Vector(target)
    camera.location = eye
    camera.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    camera_data.lens = camera_data.sensor_height * (eye - target).length / frame_height
    strength.inputs[1].default_value = glyph
    scene.render.filepath = str(out / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("Saved", scene.render.filepath)


# Card: head and chest, a touch from below and to his left, like Dynamo's.
reset()
turn("head", "Z", 8)
turn("arm_upper_L", "Y", 30); turn("arm_upper_R", "Y", -30)
shot("card", (560, 760), (1.1, -4.6, 1.55), (0.0, -0.1, 2.0), 1.6)

# Critical: knocked about, head lolling, the glyph sputtering.
reset()
turn("head", "Y", -20); turn("head", "X", 12); turn("main_sphere", "Y", 4)
turn("arm_upper_L", "Y", 30); turn("arm_upper_R", "Y", -30)
shot("card_critical", (560, 760), (1.1, -4.6, 1.55), (0.0, -0.1, 2.0), 1.6, glyph=1.6)

# Gloat: three-quarter view, chin up, pleased with himself.
reset()
turn("head", "X", -10); turn("head", "Z", -18); turn("main_sphere", "Z", -12)
turn("arm_upper_L", "Y", 30); turn("arm_upper_R", "Y", -30)
shot("card_gloat", (560, 760), (-2.4, -4.0, 1.6), (0.0, -0.05, 2.0), 1.6, glyph=7.0)

# Small icon: the mask and collar.
reset()
shot("sm", (512, 512), (0.5, -3.2, 2.1), (0.0, -0.12, 2.08), 0.95)

# Vertical: off-centre, mask cropped at the right edge, chest below.
reset()
turn("head", "Z", 10)
turn("arm_upper_L", "Y", 30); turn("arm_upper_R", "Y", -30)
shot("vertical", (360, 600), (1.6, -4.4, 1.7), (0.22, -0.1, 1.82), 1.95)
