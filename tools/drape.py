"""Cloth draping with Blender's solver (headless)."""
import bpy, numpy as np

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def obj(name, V, F):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(map(float, (x, -z, y))) for x, y, z in V], [], [tuple(map(int, dict.fromkeys(f))) for f in F]); m.update()
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o)
    for p in m.polygons: p.use_smooth = True
    return o

def read(o):
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); m = e.to_mesh()
    V = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
    F = [list(p.vertices) for p in m.polygons]; F = np.array([f if len(f) == 4 else f + f[-1:] for f in F]); e.to_mesh_clear()
    return np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1).astype(float), F

def subdivide(V, F, levels):
    reset(); o = obj('s', V, F); md = o.modifiers.new('s', 'SUBSURF'); md.levels = levels; md.boundary_smooth = 'ALL'
    return read(o)

def drape(V, F, pin, colliders, expand=0.08, frames=34, bend=0.6, tension=14, mass=0.25, dist=0.004, friction=12):
    """pin: 0..1 per vertex. colliders: [(V,F)]. Returns settled vertex positions."""
    reset(); sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = frames + 2
    for i, (cv, cf) in enumerate(colliders):
        c = obj(f'c{i}', cv, cf); c.modifiers.new('c', 'COLLISION'); c.collision.thickness_outer = 0.003; c.collision.thickness_inner = 0.05; c.collision.cloth_friction = friction
    o = obj('g', V, F); g = o.vertex_groups.new(name='pin')
    for w in np.unique(np.round(pin, 2)):
        if w > 0: g.add(np.nonzero(np.round(pin, 2) == w)[0].tolist(), float(w), 'REPLACE')
    md = o.modifiers.new('cl', 'CLOTH'); s = md.settings; s.quality = 6; s.mass = mass; s.tension_stiffness = s.compression_stiffness = tension; s.shear_stiffness = 5
    s.bending_stiffness = bend; s.vertex_group_mass = 'pin'; s.shrink_min = -expand; s.shrink_max = -expand; s.air_damping = 3; s.tension_damping = s.compression_damping = 8
    k = md.collision_settings; k.collision_quality = 3; k.distance_min = dist; k.use_self_collision = False
    md.point_cache.frame_start = 1; md.point_cache.frame_end = frames + 2
    for f in range(1, frames + 1): sc.frame_set(f)
    return read(o)
