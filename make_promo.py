"""Renders the promo image promo/bassline_promo.png from the rigged .blend.

    blender -b --factory-startup --python make_promo.py

With the environment variable BASSLINE_PROMO_COMPARE=1 it renders
promo/bassline_vs_dynamo.png instead: Bassline beside the original Dynamo, in
the same pose, for a size comparison. That needs Dynamo exported with his
textures (Source 2 Viewer, --gltf_textures_adapt) to
..\tools\dynamo-wip-reference\textured\dynamo.glb, outside this repository.
"""
import bpy
import math
import os
from mathutils import Matrix, Vector
from pathlib import Path

root = Path(r"C:\Repos\Mods\Deadlock")
repository = root / "deadlock-mr-wobble-dynamo"
out = repository / "promo"
out.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(root / "tools/bassline-dynamo/bassline_dynamo.blend"))
scene = bpy.context.scene
armature = next(o for o in scene.objects if o.type == "ARMATURE")
armature.hide_render = True
armature.data.pose_position = "POSE"


COMPARE = os.environ.get("BASSLINE_PROMO_COMPARE") == "1"


def turn(bone, axis, degrees, rig=None):
    rig = rig or armature
    pose_bone = rig.pose.bones[bone]
    head = pose_bone.matrix.to_translation()
    pose_bone.matrix = (Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, axis)
                        @ Matrix.Translation(-head) @ pose_bone.matrix)
    bpy.context.view_layer.update()




def stance(rig=None):
    """A relaxed, slightly swaggering stance."""
    turn("arm_upper_L", "Y", 30, rig); turn("arm_upper_L", "Z", 12, rig); turn("arm_lower_L", "Z", 28, rig)
    turn("arm_upper_R", "Y", -16, rig); turn("arm_upper_R", "Z", -10, rig); turn("arm_lower_R", "Z", -40, rig)
    turn("head", "Z", 14, rig); turn("head", "Y", 5, rig)
    turn("main_sphere", "Y", 3, rig)


stance()
if COMPARE:
    # The original Dynamo on the left, Bassline on the right, same pose and scale.
    armature.location.x = 1.15
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(root / "tools/dynamo-wip-reference/textured/dynamo.glb"))
    imported = [o for o in scene.objects if o not in before]
    for obj in imported:   # full-detail body only (the gun would float)
        if obj.type == "MESH" and any(k in obj.name.lower() for k in ("lod", "physics", "gun")):
            bpy.data.objects.remove(obj, do_unlink=True)
    dynamo = next(o for o in scene.objects if o not in before and o.type == "ARMATURE")
    dynamo.hide_render = True
    dynamo.animation_data_clear()
    for pose_bone in dynamo.pose.bones:
        pose_bone.matrix_basis = Matrix.Identity(4)
    dynamo.location.x = -1.25
    bpy.context.view_layer.update()
    stance(dynamo)

# The glyph glows.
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


def emitter(name, rgb, power):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.remove(m.node_tree.nodes["Principled BSDF"])
    e = m.node_tree.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*rgb, 1)
    e.inputs["Strength"].default_value = power
    m.node_tree.links.new(e.outputs[0], m.node_tree.nodes["Material Output"].inputs["Surface"])
    return m


# Stage: a dark glossy floor, a back wall and a neon sign.
floor_material = bpy.data.materials.new("floor")
floor_material.use_nodes = True
floor_shader = floor_material.node_tree.nodes["Principled BSDF"]
floor_shader.inputs["Base Color"].default_value = (0.012, 0.008, 0.025, 1)
floor_shader.inputs["Roughness"].default_value = 0.22
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
bpy.context.object.data.materials.append(floor_material)
wall_material = bpy.data.materials.new("wall")
wall_material.use_nodes = True
wall_material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.01, 0.045, 1)
wall_material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 4.2, 0), rotation=(math.radians(90), 0, 0))
bpy.context.object.data.materials.append(wall_material)


def sign(text, size, location, material_, extrude=0.03):
    bpy.ops.object.text_add(location=location, rotation=(math.radians(90), 0, 0))
    obj = bpy.context.object
    obj.data.body = text
    obj.data.size = size
    obj.data.align_x = "CENTER"
    obj.data.extrude = extrude
    obj.data.bevel_depth = 0.012
    obj.data.space_character = 1.12
    obj.data.materials.append(material_)
    return obj


sign("BASSLINE", 1.12, (-0.75, 4.0, 2.78), emitter("neon_pink", (1.0, 0.10, 0.50), 2.6))
sign("A  DYNAMO  SKIN", 0.20, (-3.3, 4.0, 2.42), emitter("neon_mint", (0.30, 1.0, 0.80), 2.0))


def light(kind, location, rgb, energy, size=3.0, target=(0, 0, 1.3)):
    data = bpy.data.lights.new(kind, "AREA")
    data.color, data.energy, data.size = rgb, energy, size
    obj = bpy.data.objects.new(kind, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()


light("key", (3.5, -5.0, 4.2), (1.0, 0.93, 0.85), 420, 4.0)
light("fill", (-5.0, -3.5, 1.5), (0.55, 0.45, 1.0), 70, 5.0)
light("rim_pink", (-3.2, 3.0, 3.2), (1.0, 0.15, 0.55), 520, 2.0)
light("rim_mint", (3.6, 2.8, 2.6), (0.25, 1.0, 0.80), 340, 2.0)

world = bpy.data.worlds.new("world")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.002, 0.01, 1)
scene.world = world

camera_data = bpy.data.cameras.new("camera")
camera_data.lens = 50
camera = bpy.data.objects.new("camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
eye, target = Vector((1.6, -8.5, 1.25)), Vector((0.0, 0.0, 1.55))
if COMPARE:
    eye, target = Vector((0.6, -9.6, 1.3)), Vector((0.0, 0.0, 1.45))
camera.location = eye
camera.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.eevee.taa_render_samples = 96
try:
    scene.eevee.use_raytracing = True
except Exception as error:
    print("raytracing not set:", error)
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception as error:
    print("look not set:", error)

# Bloom on the neon.
try:
    scene.use_nodes = True
    tree = scene.node_tree
    layers = next(n for n in tree.nodes if n.type == "R_LAYERS")
    composite = next(n for n in tree.nodes if n.type == "COMPOSITE")
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], composite.inputs["Image"])
except Exception as error:
    print("bloom not set:", error)

scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(out / ("bassline_vs_dynamo.png" if COMPARE else "bassline_promo.png"))
bpy.ops.render.render(write_still=True)
print("Saved", scene.render.filepath)
