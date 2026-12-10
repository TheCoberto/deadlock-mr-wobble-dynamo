import bpy
import math
from mathutils import Matrix, Vector
from pathlib import Path

root = Path(r"C:\Repos\Mods\Deadlock")
repository = root / "deadlock-mr-wobble-dynamo"
# The live Dynamo (models/heroes_wip/dynamo), exported from the game with Source 2 Viewer.
reference = root / "tools/dynamo-wip-reference/dynamo.glb"
concept = repository / "concept/bassline.obj"
output = root / "tools/bassline-dynamo"
output.mkdir(parents=True, exist_ok=True)

if not reference.is_file():
    raise FileNotFoundError(f"Missing local Dynamo reference: {reference}")
if not concept.is_file():
    raise FileNotFoundError(f"Missing concept OBJ: {concept}")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


bpy.ops.import_scene.gltf(filepath=str(reference), bone_heuristic="BLENDER")
armature = next((obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"), None)
if armature is None:
    raise RuntimeError("The Dynamo GLB did not contain an armature")

def world_bounds(objects):
    points = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    if not points:
        raise RuntimeError("No geometry to measure")
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return low, high


def mesh_world_bounds(obj):
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return low, high


# Measure Dynamo's own body so Bassline can be fitted to the same height and ground line.
reference_body = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and "body" in obj.name.lower()]
if not reference_body:
    reference_body = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and "gun" not in obj.name.lower()]
ref_low, ref_high = world_bounds(reference_body)
print(f"Dynamo body bounds: {tuple(round(v, 3) for v in ref_low)} .. {tuple(round(v, 3) for v in ref_high)}")

for obj in list(bpy.context.scene.objects):
    if obj != armature:
        bpy.data.objects.remove(obj, do_unlink=True)

before = set(bpy.context.scene.objects)
bpy.ops.wm.obj_import(filepath=str(concept))
concept_objects = [obj for obj in set(bpy.context.scene.objects) - before if obj.type == "MESH"]
if not concept_objects:
    raise RuntimeError("The concept OBJ did not contain any meshes")

materials_by_name = {}
for obj in concept_objects:
    for slot in obj.material_slots:
        material = slot.material
        if material is None:
            continue
        suffix = material.name.rsplit(".", 1)
        name = suffix[0] if len(suffix) == 2 and suffix[1].isdigit() else material.name
        if name in materials_by_name:
            slot.material = materials_by_name[name]
        else:
            existing = bpy.data.materials.get(name)
            if existing is not None and existing != material:
                existing.name = f"unused_{existing.name}"
            material.name = name
            materials_by_name[name] = material

# Undo Blender's default OBJ axis conversion to restore the concept's Z-up coordinates.
axis_fix = Matrix.Rotation(-math.pi / 2, 4, "X")
scale = Vector((1.30, 1.0, 0.91))
offset = Vector((0.0, 0.0, 0.01))
for obj in concept_objects:
    for vertex in obj.data.vertices:
        point = axis_fix @ (obj.matrix_world @ vertex.co)
        vertex.co = Vector((point.x * scale.x, point.y * scale.y, point.z * scale.z)) + offset
    obj.matrix_world = Matrix.Identity(4)
    obj.data.update()

# Fuse the overlapping orange blobs (belly, chest, hips, arms, legs) into one
# smooth surface, so he reads as one chunky body instead of a stack of puffy
# lumps. Each new vertex keeps the part name of the nearest original vertex.
from mathutils import kdtree

suit_objects = [obj for obj in concept_objects
                if obj.material_slots and obj.material_slots[0].material
                and obj.material_slots[0].material.name == "suit"]
if len(suit_objects) > 1:
    source_points = [(v.co.copy(), obj.name.split(".")[0]) for obj in suit_objects for v in obj.data.vertices]
    tree = kdtree.KDTree(len(source_points))
    for index, (co, _) in enumerate(source_points):
        tree.insert(co, index)
    tree.balance()

    bpy.ops.object.select_all(action="DESELECT")
    for obj in suit_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = suit_objects[0]
    bpy.ops.object.join()
    suit = bpy.context.object
    remesh = suit.modifiers.new(name="Fuse", type="REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = 0.03
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    smooth = suit.modifiers.new(name="Soften", type="SMOOTH")
    smooth.factor = 0.8
    smooth.iterations = 6
    bpy.ops.object.modifier_apply(modifier=smooth.name)
    decimate = suit.modifiers.new(name="Lighten", type="DECIMATE")
    decimate.ratio = 0.35
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    for polygon in suit.data.polygons:
        polygon.use_smooth = True

    groups = {}
    for vertex in suit.data.vertices:
        _, index, _ = tree.find(vertex.co)
        part = source_points[index][1]
        if part not in groups:
            groups[part] = suit.vertex_groups.new(name=f"PART__{part}")
        groups[part].add([vertex.index], 1.0, "REPLACE")
    concept_objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    print(f"Fused {len(suit_objects)} suit parts into one surface ({len(suit.data.vertices)} vertices)")

# Remember which concept part (OBJ object) each vertex came from, so each part
# can be weighted only to its own bones after the parts are joined.
for obj in concept_objects:
    if any(g.name.startswith("PART__") for g in obj.vertex_groups):
        continue
    part = obj.name.split(".")[0]
    tag = obj.vertex_groups.new(name=f"PART__{part}")
    tag.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")

bpy.ops.object.select_all(action="DESELECT")
for obj in concept_objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = concept_objects[0]
bpy.ops.object.join()
mesh = bpy.context.object
mesh.name = "Bassline Dynamo"
mesh.data.name = "Bassline Dynamo Mesh"

# Fit to Dynamo: uniform scale to the same height, centred on Dynamo, feet on Dynamo's ground line.
up = 2  # Blender is Z-up
low, high = mesh_world_bounds(mesh)
fit = (ref_high[up] - ref_low[up]) / (high[up] - low[up])
centre = (low + high) / 2
ref_centre = (ref_low + ref_high) / 2
for vertex in mesh.data.vertices:
    point = (vertex.co - centre) * fit
    point[up] += (ref_low[up] - (low[up] - centre[up]) * fit)
    for axis in range(3):
        if axis != up:
            point[axis] += ref_centre[axis]
    vertex.co = point
mesh.data.update()
low, high = mesh_world_bounds(mesh)
print(f"Fit scale {fit:.3f}; Bassline bounds: {tuple(round(v, 3) for v in low)} .. {tuple(round(v, 3) for v in high)}")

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
bones = {}
for bone in armature.data.bones:
    if bone.name != "pelvis" and not bone.name.startswith(deform_prefixes):
        continue
    start = armature.matrix_world @ bone.head_local
    end = armature.matrix_world @ bone.tail_local
    if (end - start).length_squared < 1e-10:
        end = start + Vector((0.0, 0.0, 1e-4))
    bones[bone.name] = (start, end, mesh.vertex_groups.new(name=bone.name))
if not bones:
    raise RuntimeError("No compatible Dynamo deformation bones were found")

# Which bones may move each concept part. "{s}" is the side: Dynamo's _L bones
# are on +X. A single bone means the part moves rigidly with it.
TORSO = ["pelvis", "spine_0", "main_sphere", "collar"]
PART_BONES = [
    (("belly", "chest", "hips"), TORSO),
    (("mask_", "glyph_"), ["head"]),
    (("_leg",), ["leg_upper_{s}", "leg_upper_{s}_TWIST", "leg_upper_{s}_TWIST1", "leg_lower_{s}"]),  # incl. leg stripes
    (("_shoulder",), ["clavicle_{s}", "arm_upper_{s}", "collar"]),
    (("_upper_arm",), ["arm_upper_{s}", "arm_upper_{s}_TWIST", "arm_upper_{s}_TWIST1"]),
    (("_forearm",), ["arm_lower_{s}", "arm_lower_{s}_TWIST", "arm_lower_{s}_TWIST1"]),
    (("_stripe",), ["arm_upper_{s}", "arm_upper_{s}_TWIST1", "arm_lower_{s}"]),
    (("_glove",), ["hand_{s}"]),
    (("_boot",), ["ankle_{s}"]),
]


def allowed_bones(part, side):
    for keys, names in PART_BONES:
        if any(key in part for key in keys):
            resolved = [name.format(s=side) for name in names]
            return [name for name in resolved if name in bones]
    return list(bones)


part_groups = {g.index: g.name[len("PART__"):] for g in mesh.vertex_groups if g.name.startswith("PART__")}
untagged = 0
for vertex in mesh.data.vertices:
    point = vertex.co
    part = next((part_groups[g.group] for g in vertex.groups if g.group in part_groups), None)
    if part is None:
        untagged += 1
    side = "L" if point.x > 0 else "R"
    names = allowed_bones(part or "", side) or list(bones)
    candidates = []
    for name in names:
        start, end, group = bones[name]
        segment = end - start
        factor = max(0.0, min(1.0, (point - start).dot(segment) / segment.length_squared))
        candidates.append(((point - (start + factor * segment)).length, group))
    nearest = sorted(candidates, key=lambda item: item[0])[:2]
    weights = [1.0 / ((distance + 0.08) ** 2) for distance, _ in nearest]
    total = sum(weights)
    for (_, group), weight in zip(nearest, weights):
        group.add([vertex.index], weight / total, "REPLACE")
for group in [g for g in mesh.vertex_groups if g.name.startswith("PART__")]:
    mesh.vertex_groups.remove(group)
print(f"Part-aware weights applied ({untagged} untagged vertices)")

def gltf_joint_matrices(path):
    """World matrices of every node in the GLB, converted from glTF Y-up to Blender Z-up."""
    import json
    import struct

    data = path.read_bytes()
    gltf = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]].decode())
    nodes = gltf["nodes"]
    parents = {child: index for index, node in enumerate(nodes) for child in node.get("children", [])}

    def local(node):
        if "matrix" in node:
            values = node["matrix"]
            return Matrix([values[i::4] for i in range(4)])
        from mathutils import Quaternion
        x, y, z, w = node.get("rotation", [0, 0, 0, 1])
        sx, sy, sz = node.get("scale", [1, 1, 1])
        return (Matrix.Translation(node.get("translation", [0, 0, 0]))
                @ Quaternion((w, x, y, z)).to_matrix().to_4x4()
                @ Matrix.Diagonal((sx, sy, sz, 1)))

    y_up_to_z_up = Matrix.Rotation(math.pi / 2, 4, "X")
    result = {}
    for index, node in enumerate(nodes):
        world = local(node)
        parent = parents.get(index)
        while parent is not None:
            world = local(nodes[parent]) @ world
            parent = parents.get(parent)
        if "name" in node:
            result[node["name"]] = y_up_to_z_up @ world @ y_up_to_z_up.inverted()
    return result


# Give every bone Dynamo's exact rest orientation. Blender's glTF importer
# re-aims bones; if the FBX bind pose differs from Dynamo's skeleton, the
# Source 2 compiler re-poses the mesh onto Dynamo's skeleton and distorts it.
joints = gltf_joint_matrices(reference)
BIND_FIX = Matrix.Rotation(math.radians(90), 4, "X")
bpy.ops.object.select_all(action="DESELECT")
armature.select_set(True)
bpy.context.view_layer.objects.active = armature
bpy.ops.object.mode_set(mode="EDIT")
to_armature = armature.matrix_world.inverted()
fixed = 0
for edit_bone in armature.data.edit_bones:
    joint = joints.get(edit_bone.name)
    if joint is None:
        continue
    location, rotation, _ = (to_armature @ joint).decompose()
    length = edit_bone.length
    # The Source 2 FBX importer reads skin-bound bones rotated -90 degrees about
    # their X axis (the bone direction), so pre-rotate them +90 to compensate.
    edit_bone.matrix = Matrix.Translation(location) @ rotation.to_matrix().to_4x4() @ BIND_FIX
    edit_bone.length = length
    fixed += 1
bpy.ops.object.mode_set(mode="OBJECT")
print(f"Reoriented {fixed} bones to Dynamo's rest pose")

mesh.parent = armature
# Keep the mesh where it is in world space; without this it inherits the
# armature's object transform and ends up the wrong size and position.
mesh.matrix_parent_inverse = armature.matrix_world.inverted()
modifier = mesh.modifiers.new(name="Dynamo Deformation", type="ARMATURE")
modifier.object = armature
armature.show_in_front = True
armature.display_type = "WIRE"

bpy.ops.object.select_all(action="DESELECT")
mesh.select_set(True)
armature.select_set(True)
bpy.context.view_layer.objects.active = mesh

for area in (bpy.context.screen.areas if bpy.context.screen else []):
    if area.type == "CONSOLE":
        area.type = "VIEW_3D"
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_distance = 4.8
        area.spaces.active.region_3d.view_location = (0.0, 0.0, 1.2)
        area.spaces.active.region_3d.view_rotation = Vector((4.0, -7.0, 3.0)).to_track_quat("Z", "Y")
        area.spaces.active.shading.type = "SOLID"
        area.spaces.active.shading.color_type = "MATERIAL"

# Export the undeformed mesh: the imported armature may carry an animation pose.
armature.data.pose_position = "REST"
armature.animation_data_clear()
for pose_bone in armature.pose.bones:
    pose_bone.matrix_basis = Matrix.Identity(4)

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
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    # Z-up metres, transforms baked in. The Source 2 compiler reads these numbers
    # as inches, so the ModelDoc sets import_scale 39.370079 on this file.
    apply_scale_options="FBX_SCALE_UNITS",
    axis_forward="Y",
    axis_up="Z",
    bake_space_transform=False,
)
print(f"Rigged concept saved: {blend_path}")
print(f"ModelDoc import FBX saved: {fbx_path}")
print(f"Weighted {len(mesh.data.vertices)} vertices to {len(bones)} Dynamo bones")
