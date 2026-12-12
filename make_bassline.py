"""Builds Bassline around Dynamo's skeleton, paints his texture and rigs him.

Run headless:
    blender -b --factory-startup --python make_bassline.py

Outputs:
    ..\\tools\\bassline-dynamo\\bassline_dynamo.blend / .fbx   (rigged mesh)
    addon\\materials\\bassline\\bassline_color.png / _glow.png  (painted texture)

The body is modelled directly on Dynamo's rest-pose joints (shoulders, elbows,
wrists, fingers, hips, knees, ankles), so hands, feet and head sit exactly where
the animations expect them. Blender coordinates: Z up, -Y is the front, Dynamo's
_L bones are on +X.
"""
import bpy
import bmesh
import math
import numpy as np
from mathutils import Matrix, Vector
from pathlib import Path

root = Path(r"C:\Repos\Mods\Deadlock")
repository = root / "deadlock-mr-wobble-dynamo"
# The live Dynamo (models/heroes_wip/dynamo), exported from the game with Source 2 Viewer.
reference = root / "tools/dynamo-wip-reference/dynamo.glb"
output = root / "tools/bassline-dynamo"
textures = repository / "addon/materials/bassline"
output.mkdir(parents=True, exist_ok=True)
textures.mkdir(parents=True, exist_ok=True)
TEXTURE_SIZE = 2048

if not reference.is_file():
    raise FileNotFoundError(f"Missing local Dynamo reference: {reference}")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(reference), bone_heuristic="BLENDER")
armature = next((obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"), None)
if armature is None:
    raise RuntimeError("The Dynamo GLB did not contain an armature")
for obj in list(bpy.context.scene.objects):
    if obj != armature:
        bpy.data.objects.remove(obj, do_unlink=True)


def joint(name):
    return armature.matrix_world @ armature.data.bones[name].head_local


def mirror(point):
    return Vector((-point.x, point.y, point.z))


# ---------------------------------------------------------------- modelling

def add_ellipsoid(bm, centre, radii, rotation=None):
    verts = bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=1.0)["verts"]
    matrix = Matrix.Translation(centre) @ (rotation or Matrix.Identity(4)) @ Matrix.Diagonal((*radii, 1.0))
    bmesh.ops.transform(bm, matrix=matrix, verts=verts)


def add_cone(bm, start, start_radius, end, end_radius):
    axis = Vector(end) - Vector(start)
    if axis.length < 1e-5:
        return
    verts = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=start_radius,
                                  radius2=end_radius, depth=axis.length)["verts"]
    matrix = Matrix.Translation((Vector(start) + Vector(end)) / 2) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=matrix, verts=verts)


def add_chain(bm, points, radii, closed=False):
    """A tube through the points: a ball at each point, a tapered cone between them."""
    for point, radius in zip(points, radii):
        add_ellipsoid(bm, point, (radius, radius, radius))
    count = len(points)
    for i in range(count if closed else count - 1):
        j = (i + 1) % count
        add_cone(bm, points[i], radii[i], points[j], radii[j])


def add_ring(bm, centre, axis, radius, thickness, squash=1.0):
    """A torus (collar or cuff) around the axis. squash < 1 flattens it front to back."""
    frame = Vector(axis).normalized().to_track_quat("Z", "Y").to_matrix()
    points = []
    for i in range(20):
        angle = 2 * math.pi * i / 20
        points.append(Vector(centre) + frame @ Vector((radius * math.cos(angle), radius * squash * math.sin(angle), 0.0)))
    add_chain(bm, points, [thickness] * len(points), closed=True)


def finish(bm, name, voxel, smooth, triangles):
    """Fuse the overlapping primitives into one smooth skin with about `triangles` faces."""
    data = bpy.data.meshes.new(name)
    bm.to_mesh(data)
    bm.free()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    remesh = obj.modifiers.new(name="Fuse", type="REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = voxel
    remesh.adaptivity = 0.0
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    if smooth:
        soften = obj.modifiers.new(name="Soften", type="SMOOTH")
        soften.factor = 0.5
        soften.iterations = smooth
        bpy.ops.object.modifier_apply(modifier=soften.name)
    current = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    decimate = obj.modifiers.new(name="Lighten", type="DECIMATE")
    decimate.ratio = min(1.0, triangles / current)
    decimate.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


shoulder, elbow, wrist = joint("arm_upper_L"), joint("arm_lower_L"), joint("hand_L")
hip, knee, ankle = joint("leg_upper_L"), joint("leg_lower_L"), joint("ankle_L")
ball, toe = joint("ball_L"), joint("ball_end_L")
head_top = joint("head_end").z

# Where the sleeve and the trouser leg end.
sleeve_end = elbow.lerp(wrist, 0.90)
trouser_end = knee.lerp(ankle, 0.80)
# How stout he is. 1.0 was 0.8.0; smaller keeps his height and joints but
# narrows the belly, hips and chest front to back and side to side.
GIRTH = 0.88
BELLY = 1.08   # the belly shrinks this much more on top of GIRTH
ARM_RADII = tuple(r * 0.97 for r in (0.235, 0.190, 0.145))
LEG_RADII = tuple(r * 1.0 for r in (0.30, 0.225, 0.165))


def body(centre, radii, extra=1.0):
    """A torso ellipsoid, scaled in towards the spine by GIRTH."""
    x, y, z = centre
    rx, ry, rz = radii
    g = GIRTH * extra
    return (x, y * g, z), (rx * g, ry * g, rz * (0.5 + 0.5 * g))

# Suit: one huge pear-shaped belly that hangs over the legs, a softer chest
# resting on top of it, sloping shoulders that run straight into fat arms.
bm = bmesh.new()
add_ellipsoid(bm, *body((0.0, -0.14, 1.02), (0.78, 0.64, 0.60), BELLY))        # belly
add_ellipsoid(bm, *body((0.0, -0.22, 0.88), (0.68, 0.58, 0.48), BELLY))        # lower belly, hangs forward
# Upper belly: not slimmed by GIRTH, because Dynamo's belly bones sit here and must stay inside him.
add_ellipsoid(bm, (0.0, -0.24, 1.25), (0.42, 0.34, 0.36))
add_ellipsoid(bm, *body((0.0, 0.03, 0.86), (0.64, 0.46, 0.42)))         # hips and seat
add_ellipsoid(bm, *body((0.0, 0.00, 1.60), (0.54, 0.42, 0.36)))         # ribcage
add_ellipsoid(bm, *body((0.0, 0.10, 1.45), (0.56, 0.36, 0.42)))         # back
add_ellipsoid(bm, (0.0, -0.08, 1.87), (0.37, 0.34, 0.13))        # neck base
add_ellipsoid(bm, *body((0.0, -0.23, 1.60), (0.50, 0.24, 0.23)))        # chest, overhangs the belly
for side in (1, -1):
    flip = (lambda p: Vector(p)) if side > 0 else (lambda p: mirror(Vector(p)))
    tilt = Matrix.Rotation(math.radians(-24 * side), 4, "Y")
    add_ellipsoid(bm, flip((0.27, 0.03, 1.87)), (0.31, 0.27, 0.17), tilt)     # sloping shoulder
    add_chain(bm, [flip(shoulder), flip(elbow), flip(sleeve_end)], ARM_RADII)
    add_ring(bm, flip(sleeve_end), flip(wrist) - flip(elbow), 0.135, 0.046)   # sleeve cuff
    add_chain(bm, [flip(hip), flip(knee), flip(trouser_end)], LEG_RADII)
    add_ring(bm, flip(trouser_end), flip(ankle) - flip(knee), 0.150, 0.052)   # trouser cuff
add_ring(bm, (0.0, -0.12, 1.955), (0.0, 0.0, 1.0), 0.275, 0.05)               # collar round the mask
suit = finish(bm, "suit", voxel=0.014, smooth=18, triangles=32000)   # dense enough to bend smoothly

# Iron out the dents where the torso shapes meet, so the belly reads as one smooth
# plush mass like the toy. Laplacian smoothing keeps the volume; the limbs, cuffs
# and collar are left alone.
relax = suit.vertex_groups.new(name="relax")
for vertex in suit.data.vertices:
    x, y, z = vertex.co
    ramp = lambda a, b, v: min(max((v - a) / (b - a), 0.0), 1.0) ** 2 * (3 - 2 * min(max((v - a) / (b - a), 0.0), 1.0))
    w = ramp(0.50, 0.70, z) * (1.0 - ramp(1.70, 1.84, z)) * (1.0 - ramp(0.42, 0.60, abs(x)))
    if w > 0.0:
        relax.add([vertex.index], w, "REPLACE")
bpy.ops.object.select_all(action="DESELECT")
suit.select_set(True)
bpy.context.view_layer.objects.active = suit
iron = suit.modifiers.new(name="Iron", type="LAPLACIANSMOOTH")
iron.vertex_group = "relax"
iron.iterations = 12
iron.lambda_factor = 1.2
iron.lambda_border = 0.0
iron.use_volume_preserve = True
iron.use_normalized = True
bpy.ops.object.modifier_apply(modifier=iron.name)
suit.vertex_groups.remove(suit.vertex_groups["relax"])

# Gloves: a palm and five fat fingers, each along Dynamo's own finger bones so
# they curl round the gun with the animation.
gloves = []
for side, suffix in ((1, "L"), (-1, "R")):
    bm = bmesh.new()
    hand, hand_end = joint(f"hand_{suffix}"), joint(f"hand_end_{suffix}")
    forearm = (hand - joint(f"arm_lower_{suffix}")).normalized()
    add_chain(bm, [hand - forearm * 0.07, hand, hand.lerp(hand_end, 0.55)], [0.085, 0.092, 0.088])
    knuckles = [joint(f"finger_{f}_0_{suffix}") for f in ("index", "middle", "ring", "pinky")]
    add_chain(bm, [hand.lerp(k, 0.75) for k in knuckles], [0.058] * 4)        # the knuckle pad
    for finger, radius in (("index", 0.036), ("middle", 0.037), ("ring", 0.035), ("pinky", 0.032)):
        points = [joint(f"finger_{finger}_{part}_{suffix}") for part in ("meta", "0", "1", "2", "end")]
        points[-1] = points[-2].lerp(points[-1], 0.7)
        add_chain(bm, points, [0.05, radius, radius, radius * 0.95, radius * 0.88])
    points = [hand.lerp(joint(f"finger_thumb_0_{suffix}"), 0.4)] + \
        [joint(f"finger_thumb_{part}_{suffix}") for part in ("0", "1", "2", "end")]
    points[-1] = points[-2].lerp(points[-1], 0.7)
    add_chain(bm, points, [0.055, 0.043, 0.041, 0.039, 0.035])
    gloves.append(finish(bm, f"glove_{suffix}", voxel=0.006, smooth=6, triangles=3600))

# Boots: chunky rounded sneakers with a flat sole.
boots = []
for side, suffix in ((1, "L"), (-1, "R")):
    bm = bmesh.new()
    a, b, t = joint(f"ankle_{suffix}"), joint(f"ball_{suffix}"), joint(f"ball_end_{suffix}")
    add_chain(bm, [Vector((a.x, a.y, 0.20)), Vector((a.x, a.y + 0.03, 0.13))], [0.112, 0.14])   # ankle and heel
    add_chain(bm, [Vector((a.x, a.y + 0.03, 0.12)), Vector((b.x, b.y, 0.115)), Vector((t.x, t.y, 0.10))],
              [0.14, 0.145, 0.125])
    boot = finish(bm, f"boot_{suffix}", voxel=0.011, smooth=6, triangles=2400)
    for vertex in boot.data.vertices:
        vertex.co.z = max(vertex.co.z, 0.004)
    boots.append(boot)

# Mask: a drum-shaped cowl with a soft rounded rim, sunk into the collar.
MASK_CENTRE = Vector((0.0, -0.12, 0.0))
MASK_RADIUS = 0.235
MASK_BOTTOM, MASK_TOP = 1.90, head_top + 0.03
profile = [(0.0, MASK_BOTTOM), (MASK_RADIUS * 0.98, MASK_BOTTOM), (MASK_RADIUS, MASK_BOTTOM + 0.08)]
profile += [(MASK_RADIUS, MASK_BOTTOM + 0.08 + (MASK_TOP - 0.075 - MASK_BOTTOM - 0.08) * i / 6) for i in range(1, 7)]
for i in range(1, 9):   # rounded rim
    angle = math.pi / 2 * i / 8
    profile.append((MASK_RADIUS - 0.075 + 0.075 * math.cos(angle), MASK_TOP - 0.075 + 0.075 * math.sin(angle)))
profile += [(MASK_RADIUS * 0.4, MASK_TOP + 0.006), (0.0, MASK_TOP + 0.008)]
bm = bmesh.new()
SEGMENTS = 56
rings = []
for radius, height in profile:
    if radius == 0.0:
        rings.append([bm.verts.new((MASK_CENTRE.x, MASK_CENTRE.y, height))])
    else:
        rings.append([bm.verts.new((MASK_CENTRE.x + radius * math.cos(2 * math.pi * s / SEGMENTS),
                                    MASK_CENTRE.y + radius * math.sin(2 * math.pi * s / SEGMENTS), height))
                      for s in range(SEGMENTS)])
for lower, upper in zip(rings, rings[1:]):
    for s in range(SEGMENTS):
        n = (s + 1) % SEGMENTS
        if len(lower) == 1:
            bm.faces.new((lower[0], upper[n], upper[s]))
        elif len(upper) == 1:
            bm.faces.new((lower[s], lower[n], upper[0]))
        else:
            bm.faces.new((lower[s], lower[n], upper[n], upper[s]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bmesh.ops.triangulate(bm, faces=bm.faces[:])
data = bpy.data.meshes.new("mask")
bm.to_mesh(data)
bm.free()
mask = bpy.data.objects.new("mask", data)
bpy.context.scene.collection.objects.link(mask)
for polygon in mask.data.polygons:
    polygon.use_smooth = True

# ------------------------------------------------------------------ texture
# Every part is unwrapped into its own rectangle of one texture. The colour of
# each texel is then worked out from where it sits on the body, so stripes,
# zip and glyph are sharp and independent of how the unwrap cut the mesh.
SUIT, GLOVE, BOOT, MASK = 0, 1, 2, 3
layout = [  # object, part, (u0, v0, u1, v1)
    (suit, SUIT, (0.004, 0.004, 0.996, 0.640)),
    (mask, MASK, (0.004, 0.648, 0.470, 0.996)),
    (gloves[0], GLOVE, (0.478, 0.648, 0.730, 0.818)),
    (gloves[1], GLOVE, (0.478, 0.826, 0.730, 0.996)),
    (boots[0], BOOT, (0.738, 0.648, 0.996, 0.818)),
    (boots[1], BOOT, (0.738, 0.826, 0.996, 0.996)),
]

size = TEXTURE_SIZE
position_map = np.zeros((size, size, 3), np.float32)
normal_map = np.zeros((size, size, 3), np.float32)
part_map = np.full((size, size), -1, np.int8)

for obj, part, (u0, v0, u1, v1) in layout:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    obj.data.uv_layers[0].name = "UVMap"
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh = obj.data
    uv = np.zeros(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    uv[:, 0] = u0 + uv[:, 0] * (u1 - u0)
    uv[:, 1] = v0 + uv[:, 1] * (v1 - v0)
    mesh.uv_layers[0].data.foreach_set("uv", uv.ravel())

    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    tri_loops = np.zeros(count * 3, np.int32)
    tri_verts = np.zeros(count * 3, np.int32)
    mesh.loop_triangles.foreach_get("loops", tri_loops)
    mesh.loop_triangles.foreach_get("vertices", tri_verts)
    coords = np.zeros(len(mesh.vertices) * 3, np.float32)
    normals = np.zeros(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", coords)
    mesh.vertices.foreach_get("normal", normals)
    coords, normals = coords.reshape(-1, 3), normals.reshape(-1, 3)
    tri_uv = (uv[tri_loops] * size).reshape(count, 3, 2)
    tri_pos = coords[tri_verts].reshape(count, 3, 3)
    tri_nrm = normals[tri_verts].reshape(count, 3, 3)
    for t in range(count):
        a, b, c = tri_uv[t]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9:
            continue
        x0, x1 = max(int(min(a[0], b[0], c[0])) - 1, 0), min(int(max(a[0], b[0], c[0])) + 1, size - 1)
        y0, y1 = max(int(min(a[1], b[1], c[1])) - 1, 0), min(int(max(a[1], b[1], c[1])) + 1, size - 1)
        px, py = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        w0 = ((b[0] - px) * (c[1] - py) - (b[1] - py) * (c[0] - px)) / area
        w1 = ((c[0] - px) * (a[1] - py) - (c[1] - py) * (a[0] - px)) / area
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.35) & (w1 >= -0.35) & (w2 >= -0.35)   # a little overdraw pads the seams
        inside &= (part_map[y0:y1 + 1, x0:x1 + 1] < 0) | ((w0 >= 0) & (w1 >= 0) & (w2 >= 0))
        if not inside.any():
            continue
        weights = np.stack((w0[inside], w1[inside], w2[inside]), axis=1)
        ys, xs = np.nonzero(inside)
        position_map[ys + y0, xs + x0] = weights @ tri_pos[t]
        normal_map[ys + y0, xs + x0] = weights @ tri_nrm[t]
        part_map[ys + y0, xs + x0] = part


def smoothstep(edge0, edge1, value):
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def mix(colour_a, colour_b, amount):
    return colour_a + (np.asarray(colour_b, np.float32) - colour_a) * amount[:, None]


def polyline(points_xyz, path, radii):
    """Nearest point on a path: returns offset from the path, its direction there and the tube radius there."""
    best = np.full(len(points_xyz), 1e9, np.float32)
    offset = np.zeros_like(points_xyz)
    direction = np.zeros_like(points_xyz)
    radius = np.zeros(len(points_xyz), np.float32)
    for (start, end), (r0, r1) in zip(zip(path, path[1:]), zip(radii, radii[1:])):
        start, end = np.array(start, np.float32), np.array(end, np.float32)
        segment = end - start
        t = np.clip(((points_xyz - start) @ segment) / (segment @ segment), 0.0, 1.0)
        delta = points_xyz - (start + t[:, None] * segment)
        distance = np.linalg.norm(delta, axis=1)
        closer = distance < best
        best[closer] = distance[closer]
        offset[closer] = delta[closer]
        direction[closer] = segment / np.linalg.norm(segment)
        radius[closer] = (r0 + (r1 - r0) * t)[closer]
    return best, offset, direction, radius


def stripe(points_xyz, path, radii, toward, half_width):
    """1 inside a band that runs along the path on the side of the tube facing `toward`."""
    distance, offset, direction, radius = polyline(points_xyz, path, radii)
    toward = np.array(toward, np.float32)
    facing = toward[None, :] - direction * (direction @ toward)[:, None]
    facing /= np.linalg.norm(facing, axis=1)[:, None]
    # Measure round the limb with the surface normal, which turns smoothly through
    # elbows and knees, so the stripe runs on without kinks where segments meet.
    normal = Nm - direction * np.einsum("ij,ij->i", Nm, direction)[:, None]
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-6)[:, None]
    angle = np.arccos(np.clip(np.einsum("ij,ij->i", normal, facing), -1.0, 1.0))
    lateral = angle * np.maximum(distance, radius * 0.8)
    near = distance < radius * 1.22 + 0.03
    band = 1.0 - smoothstep(half_width - 0.003, half_width + 0.003, lateral)
    return band * near, lateral


ORANGE = np.array((0.96, 0.50, 0.04), np.float32)
ORANGE_DEEP = np.array((0.76, 0.31, 0.02), np.float32)
SEAM = np.array((0.42, 0.16, 0.02), np.float32)
ZIP_METAL = np.array((0.78, 0.76, 0.72), np.float32)
WHITE = np.array((0.95, 0.94, 0.92), np.float32)
MINT = np.array((0.47, 0.88, 0.76), np.float32)
SOLE = np.array((0.20, 0.20, 0.24), np.float32)
PURPLE = np.array((0.17, 0.05, 0.27), np.float32)
PURPLE_LIT = np.array((0.50, 0.13, 0.52), np.float32)
NEON = np.array((1.00, 0.16, 0.60), np.float32)
NEON_CORE = np.array((1.00, 0.80, 0.93), np.float32)

filled = part_map >= 0
P = position_map[filled]
N = normal_map[filled]
N /= np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]
part = part_map[filled]
colour = np.zeros((len(P), 3), np.float32)
glow = np.zeros(len(P), np.float32)
X = np.abs(P[:, 0])          # the body is symmetric: paint one side
Pm = np.column_stack((X, P[:, 1], P[:, 2]))
Nm = np.column_stack((N[:, 0] * np.sign(P[:, 0] + 1e-9), N[:, 1], N[:, 2]))

# Suit: orange, a touch deeper underneath, with a zip and white track stripes.
is_suit = part == SUIT
shade = np.clip(-N[:, 2], 0.0, 1.0) * 0.55
suit_colour = mix(np.tile(ORANGE, (len(P), 1)), ORANGE_DEEP, shade)
arm_path = [(0.20, 0.00, 1.99), tuple(shoulder + Vector((0, 0, 0.02))), tuple(elbow), tuple(sleeve_end)]
arm_band, arm_lateral = stripe(Pm, arm_path, (0.30,) + ARM_RADII, (0.0, 0.0, 1.0), 0.050)
arm_band *= X > 0.19
leg_path = [(hip.x + 0.06, hip.y, hip.z), tuple(knee), tuple(trouser_end)]
leg_band, leg_lateral = stripe(Pm, leg_path, LEG_RADII, (1.0, 0.0, 0.0), 0.040)
leg_band *= smoothstep(hip.z - 0.30, hip.z - 0.31, P[:, 2])
band = np.maximum(arm_band, leg_band)
edge = np.maximum(arm_band * smoothstep(0.038, 0.044, arm_lateral), leg_band * smoothstep(0.028, 0.034, leg_lateral))
suit_colour = mix(suit_colour, WHITE, band)
suit_colour = mix(suit_colour, ORANGE_DEEP, edge * 0.9)       # stitched edge of the stripe
front_face = (N[:, 1] < -0.05) & (P[:, 2] > 0.56) & (P[:, 2] < 2.02)

# Fabric folds: soft bunched creases on the inside of the elbows and the backs
# of the knees, where the tracksuit gathers when the limb bends.
def folds(path, radii, inside, count, spacing):
    distance, offset, _, radius = polyline(Pm, path, radii)
    joint_point = np.array(path[1], np.float32)
    to_joint = np.linalg.norm(Pm - joint_point, axis=1)
    on_inside = np.einsum("ij,j->i", offset / np.maximum(distance, 1e-6)[:, None], np.array(inside, np.float32))
    ripple = 0.5 + 0.5 * np.cos(to_joint / spacing * 2 * math.pi)
    reach = 1.0 - smoothstep(spacing * (count - 1), spacing * (count + 0.5), to_joint)
    return ripple * reach * smoothstep(0.0, 0.6, on_inside) * (distance < radius * 1.3)


arm_inside = (Vector(shoulder.lerp(wrist, 0.5)) - elbow).normalized()
leg_back = Vector((0.0, 1.0, 0.0))
crease = np.maximum(folds([tuple(shoulder), tuple(elbow), tuple(sleeve_end)], ARM_RADII, arm_inside, 3, 0.055),
                    folds([tuple(hip), tuple(knee), tuple(trouser_end)], LEG_RADII, leg_back, 3, 0.06))
suit_colour = mix(suit_colour, ORANGE_DEEP, crease * 0.55 * (1.0 - band))

# Side seams from armpit to hip, with stitching either side.
torso_area = (P[:, 2] > 0.62) & (P[:, 2] < 1.40) & (X < 0.82) & (np.abs(N[:, 0]) > 0.8) & (band < 0.5)
side = np.abs(N[:, 1])
seam = (1.0 - smoothstep(0.015, 0.035, side)) * torso_area
stitch = (np.abs(side - 0.075) < 0.012) * (np.sin(P[:, 2] * 2 * math.pi / 0.03) > 0.2) * torso_area
suit_colour = mix(suit_colour, SEAM, np.maximum(seam * 0.8, stitch * 0.45))

# Ribbed cuffs and collar: ribs run along the cuff, darker in the grooves.
def rib(centre, axis, ring_radius, thickness, ribs):
    centre, axis = np.array(centre, np.float32), np.array(axis, np.float32) / np.linalg.norm(axis)
    helper = np.array((1.0, 0.0, 0.0) if abs(axis[0]) < 0.9 else (0.0, 0.0, 1.0), np.float32)
    u = np.cross(axis, helper); u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    d = Pm - centre
    height = d @ axis
    flat = d - height[:, None] * axis
    radial = np.linalg.norm(flat, axis=1)
    on_ring = np.hypot(radial - ring_radius, height) < thickness * 1.45
    angle = np.arctan2(flat @ v, flat @ u)
    return on_ring * (0.5 + 0.5 * np.cos(angle * ribs))


cuffs = np.maximum(rib(sleeve_end, wrist - elbow, 0.135, 0.046, 26), rib(trouser_end, ankle - knee, 0.150, 0.052, 30))
cuffs = np.maximum(cuffs, rib((0.0, -0.12, 1.955), (0.0, 0.0, 1.0), 0.275, 0.05, 48))
suit_colour = mix(suit_colour, ORANGE_DEEP, cuffs * 0.45)

# Zip: a dark tape, interlocking teeth either side and a pull at the top.
zip_tape = (1.0 - smoothstep(0.016, 0.020, X)) * front_face
teeth = (np.sin(P[:, 2] * 2 * math.pi / 0.016 + (P[:, 0] > 0) * math.pi) > 0) * (X > 0.002) * (X < 0.011) * front_face
suit_colour = mix(suit_colour, SEAM, zip_tape)
suit_colour = mix(suit_colour, ZIP_METAL, teeth)
pull = (X < 0.022) * (np.abs(P[:, 2] - 1.86) < 0.045) * (N[:, 1] < -0.05)
suit_colour = mix(suit_colour, ZIP_METAL, pull.astype(np.float32))
colour[is_suit] = suit_colour[is_suit]

# Gloves and boots: white with mint fingers and toes, dark soles.
is_glove = part == GLOVE
knuckle_line = np.array(joint("finger_middle_0_L"), np.float32)
palm = np.array(wrist, np.float32)
along = (Pm - palm) @ ((knuckle_line - palm) / np.linalg.norm(knuckle_line - palm))
glove_colour = mix(np.tile(WHITE, (len(P), 1)), MINT, smoothstep(0.205, 0.213, along))
colour[is_glove] = glove_colour[is_glove]
is_boot = part == BOOT
forward = (ankle.y - P[:, 1])
boot_colour = mix(np.tile(WHITE, (len(P), 1)), MINT, smoothstep(0.150, 0.158, forward - (P[:, 2] - 0.1) * 0.5))
boot_colour = mix(boot_colour, SOLE, 1.0 - smoothstep(0.030, 0.036, P[:, 2]))
colour[is_boot] = boot_colour[is_boot]

# Mask: deep purple, lit at the rim, with the neon glyph on the face.
is_mask = part == MASK
height = (P[:, 2] - MASK_BOTTOM) / (MASK_TOP - MASK_BOTTOM)
mask_colour = mix(np.tile(PURPLE, (len(P), 1)), PURPLE_LIT, np.clip(height, 0, 1) ** 3 * 0.75)
radial = np.hypot(P[:, 0] - MASK_CENTRE.x, P[:, 1] - MASK_CENTRE.y)
on_top = N[:, 2] > 0.75
mask_colour[on_top] = mix(np.tile(PURPLE, (len(P), 1)), PURPLE_LIT, smoothstep(0.05, MASK_RADIUS, radial) * 0.6)[on_top]
# Unroll the face of the drum: `across` is the distance round the mask from the centre line.
across = np.arctan2(P[:, 0] - MASK_CENTRE.x, -(P[:, 1] - MASK_CENTRE.y)) * MASK_RADIUS
face = np.column_stack((np.abs(across), P[:, 2]))
top, bottom = MASK_TOP - 0.085, MASK_BOTTOM + 0.145
middle = bottom + (top - bottom) * 0.46


def segments_distance(points_2d, lines):
    best = np.full(len(points_2d), 1e9, np.float32)
    for start, end in lines:
        start, end = np.array(start, np.float32), np.array(end, np.float32)
        segment = end - start
        t = np.clip(((points_2d - start) @ segment) / (segment @ segment), 0.0, 1.0)
        best = np.minimum(best, np.linalg.norm(points_2d - (start + t[:, None] * segment), axis=1))
    return best


frame = [((0.0, top), (0.150, top)), ((0.150, top), (0.185, top - 0.035)), ((0.185, top - 0.035), (0.185, middle)),
         ((0.185, middle), (0.075, bottom)), ((0.075, bottom), (0.0, bottom))]
fork = [((0.0, bottom + 0.035), (0.0, middle)), ((0.0, middle), (0.125, top - 0.045))]
frame_distance = segments_distance(face, frame) - 0.009
fork_distance = segments_distance(face, fork) - 0.017
glyph_distance = np.minimum(frame_distance, fork_distance)
on_face = (N[:, 2] < 0.75) & (np.abs(across) < MASK_RADIUS * 1.9)
core = (1.0 - smoothstep(-0.002, 0.002, glyph_distance)) * on_face
halo = np.exp(-np.clip(glyph_distance, 0, None) / 0.028) * 0.55 * on_face
hot = (1.0 - smoothstep(-0.012, -0.004, np.minimum(frame_distance + 0.004, fork_distance))) * on_face
mask_colour = mix(mask_colour, NEON, np.clip(halo, 0, 1))
mask_colour = mix(mask_colour, NEON, core)
mask_colour = mix(mask_colour, NEON_CORE, hot)
colour[is_mask] = mask_colour[is_mask]
glow[is_mask] = np.clip(np.maximum(core, halo * 0.6), 0, 1)[is_mask]

colour_image = np.zeros((size, size, 3), np.float32)
glow_image = np.zeros((size, size), np.float32)
colour_image[filled] = colour
glow_image[filled] = glow
# Bleed colours outward into the unused texels so mip-maps don't pull in black.
known = filled.copy()
for _ in range(24):
    if known.all():
        break
    for shift, axis in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
        source_known = np.roll(known, shift, axis=axis)
        take = source_known & ~known
        colour_image[take] = np.roll(colour_image, shift, axis=axis)[take]
        glow_image[take] = np.roll(glow_image, shift, axis=axis)[take]
        known |= take
colour_image[~known] = ORANGE


def save_png(name, rgb):
    image = bpy.data.images.new(name, size, size, alpha=False)
    rgba = np.concatenate((rgb, np.ones((size, size, 1), np.float32)), axis=2)
    image.pixels.foreach_set(np.clip(rgba, 0, 1).ravel())
    image.filepath_raw = str(textures / f"{name}.png")
    image.file_format = "PNG"
    image.save()
    return image


colour_texture = save_png("bassline_color", colour_image)
save_png("bassline_glow", np.repeat(glow_image[:, :, None], 3, axis=2))
print(f"Painted {int(filled.sum())} texels")

material = bpy.data.materials.new("bassline")
material.use_nodes = True
shader = material.node_tree.nodes["Principled BSDF"]
texture_node = material.node_tree.nodes.new("ShaderNodeTexImage")
texture_node.image = colour_texture
material.node_tree.links.new(texture_node.outputs["Color"], shader.inputs["Base Color"])
shader.inputs["Roughness"].default_value = 0.8

# -------------------------------------------------------------------- rig
# Mr. Wobble's own belly bone. Dynamo's animations know nothing about it, so no
# clip (the Singularity included) can drag it about: it simply rides spine_0,
# and build.ps1's cloth chain swings it so the belly wobbles. It sits at the
# middle of the belly and points forward; its tip is the simulated weight.
WOBBLE, WOBBLE_END = "wobble_belly", "wobble_belly_end"
bpy.ops.object.select_all(action="DESELECT")
armature.select_set(True)
bpy.context.view_layer.objects.active = armature
bpy.ops.object.mode_set(mode="EDIT")
to_local = armature.matrix_world.inverted()
belly_centre = Vector((0.0, -0.10 * GIRTH * BELLY, 1.00))
belly_front = Vector((0.0, -0.55 * GIRTH * BELLY, 1.00))
wobble = armature.data.edit_bones.new(WOBBLE)
wobble.head, wobble.tail = to_local @ belly_centre, to_local @ belly_front
wobble.parent = armature.data.edit_bones["spine_0"]
tip = armature.data.edit_bones.new(WOBBLE_END)
tip.head, tip.tail = wobble.tail, to_local @ (belly_front + Vector((0.0, -0.08, 0.0)))
tip.parent = wobble
tip.use_connect = True
bpy.ops.object.mode_set(mode="OBJECT")

parts = [suit, mask] + gloves + boots
for obj in parts:
    obj.data.materials.clear()
    obj.data.materials.append(material)
    tag = obj.vertex_groups.new(name=f"PART__{obj.name}")
    tag.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
bpy.ops.object.select_all(action="DESELECT")
for obj in parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active = suit
bpy.ops.object.join()
mesh = bpy.context.object
mesh.name = "Bassline Dynamo"
mesh.data.name = "Bassline Dynamo Mesh"
part_of = {}
for group in [g for g in mesh.vertex_groups if g.name.startswith("PART__")]:
    name = group.name[len("PART__"):]
    for vertex in mesh.data.vertices:
        if any(g.group == group.index for g in vertex.groups):
            part_of[vertex.index] = name
    mesh.vertex_groups.remove(group)

FINGERS = ("thumb", "index", "middle", "ring", "pinky")
# Not Dynamo's belly chain (belly_0..5): the Singularity clip (ability_vacuum_*)
# drags those away from his chest and apart, which tore and smeared the belly
# ("melting slime") whenever it was weighted to them. Our own wobble bone instead.
# Off for now: the wobble looked buggy in the walk cycle (see README, TODO).
# The bone is still added; with this False nothing is weighted to it.
USE_WOBBLE = False
BELLY_BONES = (WOBBLE,) if USE_WOBBLE else ()
deform = {"pelvis", "spine_0", "main_sphere", "collar", "neck_0", "head", *BELLY_BONES}
for s in ("L", "R"):
    deform |= {f"clavicle_{s}", f"hand_{s}", f"ankle_{s}", f"ball_{s}"}
    for limb in ("arm_upper", "arm_lower", "leg_upper", "leg_lower"):
        deform |= {f"{limb}_{s}", f"{limb}_{s}_TWIST", f"{limb}_{s}_TWIST1"}
    deform -= {f"leg_lower_{s}_TWIST", f"leg_lower_{s}_TWIST1"}
    for finger in FINGERS:
        deform |= {f"finger_{finger}_{part}_{s}" for part in ("meta", "0", "1", "2")}
deform = {name for name in deform if name in armature.data.bones}
original_deform = {bone.name: bone.use_deform for bone in armature.data.bones}
for bone in armature.data.bones:
    bone.use_deform = bone.name in deform

bpy.ops.object.select_all(action="DESELECT")
mesh.select_set(True)
armature.select_set(True)
bpy.context.view_layer.objects.active = armature
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
for bone in armature.data.bones:
    bone.use_deform = original_deform[bone.name]

# Automatic weights are a starting point. They are tidied per part below, so a
# glove never follows a leg, the mask never bends and the belly stays one lump.
bone_names = sorted(deform)
column = {name: i for i, name in enumerate(bone_names)}
group_column = {group.index: column[group.name] for group in mesh.vertex_groups if group.name in column}
vertex_count = len(mesh.data.vertices)
W = np.zeros((vertex_count, len(bone_names)), np.float32)
for vertex in mesh.data.vertices:
    for g in vertex.groups:
        if g.group in group_column:
            W[vertex.index, group_column[g.group]] = g.weight
co = np.zeros(vertex_count * 3, np.float32)
mesh.data.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
part_names = np.array([part_of.get(i, "suit") for i in range(vertex_count)])
left = co[:, 0] > 0
segments = {name: (armature.matrix_world @ armature.data.bones[name].head_local,
                   armature.matrix_world @ armature.data.bones[name].tail_local) for name in deform}


def columns(test):
    return np.array([test(name) for name in bone_names])


def is_side(name, side):
    return name.endswith(f"_{side}") or f"_{side}_" in name


def restrict(rows, allowed_columns):
    """Keep only the allowed bones for these vertices; fall back to the nearest allowed bones."""
    block = W[rows] * allowed_columns[None, :]
    empty = block.sum(axis=1) < 1e-4
    names = [name for name, ok in zip(bone_names, allowed_columns) if ok]
    for local_index in np.nonzero(empty)[0]:
        point = Vector(co[np.nonzero(rows)[0][local_index]])
        scored = []
        for name in names:
            start, end = segments[name]
            segment = end - start
            t = 0.0 if segment.length_squared < 1e-10 else max(0.0, min(1.0, (point - start).dot(segment) / segment.length_squared))
            scored.append(((point - (start + t * segment)).length, name))
        for distance, name in sorted(scored)[:2]:
            block[local_index, column[name]] = 1.0 / ((distance + 0.05) ** 2)
    W[rows] = block / block.sum(axis=1, keepdims=True)
    return int(empty.sum())


fallbacks = 0
W[part_names == "mask"] = 0.0
W[part_names == "mask", column["head"]] = 1.0
for side, on_side in (("L", left), ("R", ~left)):
    fallbacks += restrict(np.char.startswith(part_names, "glove") & on_side,
                          columns(lambda n: is_side(n, side) and n.startswith(("hand_", "finger_", "arm_lower_"))))
    fallbacks += restrict(np.char.startswith(part_names, "boot") & on_side,
                          columns(lambda n: is_side(n, side) and n.startswith(("ankle_", "ball_", "leg_lower_"))))

# Suit. Automatic weights are patchy on a body this fat (a belly vertex can
# end up on an arm), so the suit is weighted from where each vertex is: which
# limb it is on, and how far along that limb.
is_suit_vertex = part_names == "suit"
points = co[is_suit_vertex]
mirrored = np.column_stack((np.abs(points[:, 0]), points[:, 1], points[:, 2]))
suit_left = points[:, 0] > 0


def along_limb(start, middle, end):
    """0 at the first joint, 1 at the second, 2 at the third, for the nearest point on the limb."""
    best = np.full(len(mirrored), 1e9, np.float32)
    result = np.zeros(len(mirrored), np.float32)
    for index, (a, b) in enumerate(((start, middle), (middle, end))):
        a, b = np.array(a, np.float32), np.array(b, np.float32)
        t = np.clip(((mirrored - a) @ (b - a)) / ((b - a) @ (b - a)), 0.0, 1.0)
        gap = np.linalg.norm(mirrored - (a + t[:, None] * (b - a)), axis=1)
        closer = gap < best
        best[closer] = gap[closer]
        result[closer] = (index + t)[closer]
    return result


def limb_weights(position, limb):
    """Hand the limb over bone by bone: upper, its two twist bones, lower, its two twist bones."""
    chain = [(f"{limb}_upper_{{s}}", None), (f"{limb}_upper_{{s}}_TWIST", (0.15, 0.45)),
             (f"{limb}_upper_{{s}}_TWIST1", (0.50, 0.80)), (f"{limb}_lower_{{s}}", (0.76, 1.24)),
             (f"{limb}_lower_{{s}}_TWIST", (1.25, 1.50)), (f"{limb}_lower_{{s}}_TWIST1", (1.60, 1.85))]
    chain = [(name, span) for name, span in chain if name.format(s="L") in column]
    result = np.zeros((len(position), len(bone_names)), np.float32)
    for side, on_side in (("L", suit_left), ("R", ~suit_left)):
        remaining = np.ones(len(position), np.float32)
        for (name, _), following in zip(chain, chain[1:] + [(None, None)]):
            passed = smoothstep(*following[1], position) if following[1] else np.zeros(len(position), np.float32)
            result[on_side, column[name.format(s=side)]] = (remaining * (1.0 - passed))[on_side]
            remaining = remaining * passed
    return result


arm_weights = limb_weights(along_limb(shoulder, elbow, wrist), "arm")
leg_along = along_limb(hip, knee, ankle)
leg_weights = limb_weights(leg_along, "leg")
distance, _, _, radius = polyline(mirrored, [tuple(shoulder), tuple(elbow), tuple(wrist)], ARM_RADII)
arm_mask = (1.0 - smoothstep(1.10, 1.50, distance / radius)) * smoothstep(0.32, 0.60, mirrored[:, 0])
distance, _, _, radius = polyline(mirrored, [tuple(hip), tuple(knee), tuple(ankle)], LEG_RADII)
# The belly hangs over the thighs. A stride should swing the legs under the
# belly, not drag the belly along with them.
belly_centre, belly_radii = (np.array(v) for v in body((0.0, -0.14, 1.00), (0.78, 0.66, 0.62), BELLY))
depth = np.linalg.norm((points - belly_centre) / belly_radii, axis=1)
leg_mask = (1.0 - smoothstep(1.10, 1.50, distance / radius)) * (1.0 - smoothstep(0.80, 1.05, points[:, 2]))
leg_mask *= smoothstep(0.90, 1.12, depth) * (1.0 - arm_mask)
torso = 1.0 - arm_mask - leg_mask
z = points[:, 2]
block = arm_weights * arm_mask[:, None] + leg_weights * leg_mask[:, None]
# The torso blends up the whole spine, a bone per band with soft overlaps, so
# it bends and twists through its length instead of moving as two blocks.
SPINE = [("pelvis", 0.80), ("spine_0", 1.10), ("main_sphere", 1.40), ("collar", 1.72), ("neck_0", 1.98)]
heights = [h for _, h in SPINE]
for index, (name, _) in enumerate(SPINE):
    if name in column:
        band = np.interp(z, heights, np.eye(len(SPINE))[index])
        block[:, column[name]] += torso * band
# The shoulders ride the collarbones, so they lift and roll with the arms.
shoulder = 0.75 * torso * smoothstep(0.16, 0.42, mirrored[:, 0]) * smoothstep(1.52, 1.78, z)
for side, on_side in (("L", suit_left), ("R", ~suit_left)):
    if f"clavicle_{side}" in column:
        take = shoulder * on_side
        block *= (1.0 - take)[:, None]
        block[:, column[f"clavicle_{side}"]] += take
# The front of the belly rides Dynamo's belly chain, so it bounces with his
# belly bumps and jiggle. Deeper into the belly hands over to bones further
# down the chain; the back and sides stay on the torso.
front = np.clip((-points[:, 1] / (GIRTH * BELLY) + 0.05) / 0.55, 0.0, 1.0)
belly_share = 0.95 * torso * front * smoothstep(0.42, 0.62, z) * (1.0 - smoothstep(1.30, 1.50, z))
if USE_WOBBLE:
    belly_share *= 0.85   # leave some spine in it, so the wobble is a sway, not a slide
    block *= (1.0 - belly_share)[:, None]
    block[:, column[WOBBLE]] += belly_share
block /= np.maximum(block.sum(axis=1, keepdims=True), 1e-6)
W[is_suit_vertex] = block
# Blur the weights over the surface so nothing creases where two bones meet.
edges = np.zeros(len(mesh.data.edges) * 2, np.int32)
mesh.data.edges.foreach_get("vertices", edges)
edges = edges.reshape(-1, 2)
edges = edges[is_suit_vertex[edges[:, 0]] & is_suit_vertex[edges[:, 1]]]
degree = np.zeros(vertex_count, np.float32)
np.add.at(degree, edges[:, 0], 1.0)
np.add.at(degree, edges[:, 1], 1.0)
for _ in range(60):
    total = np.zeros_like(W)
    np.add.at(total, edges[:, 0], W[edges[:, 1]])
    np.add.at(total, edges[:, 1], W[edges[:, 0]])
    average = total / np.maximum(degree, 1.0)[:, None]
    W[is_suit_vertex] = 0.5 * W[is_suit_vertex] + 0.5 * average[is_suit_vertex]

# The lower trouser leg moves rigidly with the shin, exactly like the boot
# inside it; any lag behind the shin lets the sneaker poke through the cuff.
shin = np.zeros(vertex_count, np.float32)
shin[is_suit_vertex] = smoothstep(0.3, 0.6, leg_mask) * smoothstep(1.25, 1.50, leg_along)
for side, on_side in (("L", left), ("R", ~left)):
    rows = on_side & (shin > 0)
    pinned = np.zeros((int(rows.sum()), len(bone_names)), np.float32)
    pinned[:, column[f"leg_lower_{side}"]] = 1.0
    W[rows] = W[rows] * (1.0 - shin[rows, None]) + pinned * shin[rows, None]

# At most four bones per vertex.
order = np.argsort(-W, axis=1)[:, :4]
top = np.take_along_axis(W, order, axis=1)
top /= top.sum(axis=1, keepdims=True)
for group in list(mesh.vertex_groups):
    mesh.vertex_groups.remove(group)
vertex_groups = [mesh.vertex_groups.new(name=name) for name in bone_names]
for index in range(vertex_count):
    for slot in range(4):
        if top[index, slot] > 0.004:
            vertex_groups[order[index, slot]].add([index], float(top[index, slot]), "REPLACE")
for group in [g for g, used in zip(vertex_groups, (W > 0.004).any(axis=0)) if not used]:
    mesh.vertex_groups.remove(group)
print(f"Weighted {vertex_count} vertices to {len(mesh.vertex_groups)} bones ({fallbacks} by nearest-bone fallback)")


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
    target = joints.get(edit_bone.name)
    if target is None:
        continue
    location, rotation, _ = (to_armature @ target).decompose()
    length = edit_bone.length
    # The Source 2 FBX importer reads skin-bound bones rotated -90 degrees about
    # their X axis (the bone direction), so pre-rotate them +90 to compensate.
    edit_bone.matrix = Matrix.Translation(location) @ rotation.to_matrix().to_4x4() @ BIND_FIX
    edit_bone.length = length
    fixed += 1
bpy.ops.object.mode_set(mode="OBJECT")
print(f"Reoriented {fixed} bones to Dynamo's rest pose")

armature.show_in_front = True
armature.display_type = "WIRE"
bpy.ops.object.select_all(action="DESELECT")
mesh.select_set(True)
armature.select_set(True)
bpy.context.view_layer.objects.active = mesh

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
low = [min(v.co[i] for v in mesh.data.vertices) for i in range(3)]
high = [max(v.co[i] for v in mesh.data.vertices) for i in range(3)]
print(f"Bounds {tuple(round(v, 3) for v in low)} .. {tuple(round(v, 3) for v in high)}")
print(f"{sum(len(p.vertices) - 2 for p in mesh.data.polygons)} triangles")
print(f"Saved {blend_path}")
print(f"Saved {fbx_path}")
