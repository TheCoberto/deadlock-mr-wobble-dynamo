import bpy
import math
from mathutils import Matrix, Vector
from pathlib import Path

root = Path(r"C:\Repos\Mods\Deadlock")
repository = root / "deadlock-mr-wobble-dynamo"
reference = root / "tools/dynamo-reference/models/heroes_staging/prof_dynamo/prof_dynamo.glb"
concept = repository / "concept/bassline.obj"
output = root / "tools/bassline-dynamo"
output.mkdir(parents=True, exist_ok=True)

if not reference.is_file():
    raise FileNotFoundError(f"Missing local Dynamo reference: {reference}")
if not concept.is_file():
    raise FileNotFoundError(f"Missing concept OBJ: {concept}")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

bpy.ops.import_scene.gltf(filepath=str(reference))
armature = next((obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"), None)
if armature is None:
    raise RuntimeError("The Dynamo GLB did not contain an armature")

for obj in list(bpy.context.scene.objects):
    if obj != armature:
        bpy.data.objects.remove(obj, do_unlink=True)

before = set(bpy.context.scene.objects)
bpy.ops.wm.obj_import(filepath=str(concept))
concept_objects = [obj for obj in set(bpy.context.scene.objects) - before if obj.type == "MESH"]
if not concept_objects:
    raise RuntimeError("The concept OBJ did not contain any meshes")

# OBJ import uses Y-up; Source 2's exported skeleton is Z-up.
axis_fix = Matrix.Rotation(math.pi / 2, 4, "X")
scale = Vector((1.30, 1.0, 0.91))
offset = Vector((0.0, 0.0, 0.01))
for obj in concept_objects:
    for vertex in obj.data.vertices:
        point = axis_fix @ (obj.matrix_world @ vertex.co)
        vertex.co = Vector((point.x * scale.x, point.y * scale.y, point.z * scale.z)) + offset
    obj.matrix_world = Matrix.Identity(4)
    obj.data.update()

bpy.ops.object.select_all(action="DESELECT")
for obj in concept_objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = concept_objects[0]
bpy.ops.object.join()
mesh = bpy.context.object
mesh.name = "Bassline Dynamo"
mesh.data.name = "Bassline Dynamo Mesh"

deform_prefixes = (
    "spine_",
    "main_sphere",
    "collar",
    "neck_",
    "head",
    "shoulder_0_",
    "clavicle_",
    "arm_upper_",
    "arm_lower_",
    "hand_",
    "leg_upper_",
    "leg_lower_",
    "ankle_",
)
bones = []
for bone in armature.data.bones:
    if bone.name != "pelvis" and not bone.name.startswith(deform_prefixes):
        continue
    start = armature.matrix_world @ bone.head_local
    end = armature.matrix_world @ bone.tail_local
    if (end - start).length_squared > 1e-10:
        group = mesh.vertex_groups.new(name=bone.name)
        bones.append((bone.name, start, end, group))
if not bones:
    raise RuntimeError("No compatible Dynamo deformation bones were found")

for vertex in mesh.data.vertices:
    point = vertex.co
    candidates = []
    for name, start, end, group in bones:
        segment = end - start
        factor = max(0.0, min(1.0, (point - start).dot(segment) / segment.length_squared))
        distance = (point - (start + factor * segment)).length
        candidates.append((distance, group))
    nearest = sorted(candidates, key=lambda item: item[0])[:3]
    weights = [1.0 / ((distance + 0.035) ** 2) for distance, _ in nearest]
    total = sum(weights)
    for (_, group), weight in zip(nearest, weights):
        group.add([vertex.index], weight / total, "REPLACE")

mesh.parent = armature
modifier = mesh.modifiers.new(name="Dynamo Deformation", type="ARMATURE")
modifier.object = armature
armature.show_in_front = True
armature.display_type = "WIRE"

bpy.ops.object.select_all(action="DESELECT")
mesh.select_set(True)
armature.select_set(True)
bpy.context.view_layer.objects.active = mesh

for area in bpy.context.screen.areas:
    if area.type == "CONSOLE":
        area.type = "VIEW_3D"
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_distance = 4.8
        area.spaces.active.region_3d.view_location = (0.0, 0.0, 1.2)
        area.spaces.active.region_3d.view_rotation = Vector((4.0, -7.0, 3.0)).to_track_quat("Z", "Y")
        area.spaces.active.shading.type = "SOLID"
        area.spaces.active.shading.color_type = "MATERIAL"

blend_path = output / "bassline_dynamo.blend"
fbx_path = output / "bassline_dynamo.fbx"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
bpy.ops.export_scene.fbx(
    filepath=str(fbx_path),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    add_leaf_bones=False,
    bake_anim=False,
    use_mesh_modifiers=True,
    path_mode="AUTO",
)
print(f"Rigged concept saved: {blend_path}")
print(f"ModelDoc import FBX saved: {fbx_path}")
print(f"Weighted {len(mesh.data.vertices)} vertices to {len(bones)} Dynamo bones")
