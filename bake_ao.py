"""Bakes ambient occlusion for Bassline into addon\\materials\\bassline\\bassline_ao.png.

Run after make_bassline.py, headless:
    blender -b --factory-startup --python bake_ao.py

Soft contact shadow under the chest, in the armpits, round the collar and
cuffs, which Deadlock's NPR shader multiplies into the lighting.
"""
import bpy
from pathlib import Path

root = Path(r"C:\Repos\Mods\Deadlock")
blend = root / "tools/bassline-dynamo/bassline_dynamo.blend"
target = root / "deadlock-mr-wobble-dynamo/addon/materials/bassline/bassline_ao.png"
SIZE = 2048

bpy.ops.wm.open_mainfile(filepath=str(blend))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 96
scene.world = scene.world or bpy.data.worlds.new("World")
scene.world.light_settings.distance = 0.35   # only nearby surfaces darken (metres)

image = bpy.data.images.new("bassline_ao", SIZE, SIZE, alpha=False)
image.colorspace_settings.name = "Non-Color"
meshes = [obj for obj in scene.objects if obj.type == "MESH"]
for obj in meshes:
    for slot in obj.material_slots:
        tree = slot.material.node_tree
        node = tree.nodes.get("AO target") or tree.nodes.new("ShaderNodeTexImage")
        node.name = "AO target"
        node.image = image
        tree.nodes.active = node

bpy.ops.object.select_all(action="DESELECT")
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.bake(type="AO", margin=12, use_clear=True)

# Soften: lift the floor so creases read as shade, not black ink.
pixels = list(image.pixels)
for i in range(0, len(pixels), 4):
    v = 0.35 + 0.65 * pixels[i]
    pixels[i] = pixels[i + 1] = pixels[i + 2] = v
image.pixels = pixels
image.filepath_raw = str(target)
image.file_format = "PNG"
image.save()
print(f"Saved {target}")
