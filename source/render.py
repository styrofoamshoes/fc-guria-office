import bpy, pickle, sys, math, os
from mathutils import Vector
scene_pkl, texdir, outdir, which, res, samples = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
data = pickle.load(open(scene_pkl, 'rb'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def srgb(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

mats = {}
for name, (rgb, tex, su, sv, kind) in data['mats'].items():
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    col = [srgb(v) for v in rgb] + [1]
    p.inputs['Base Color'].default_value = col
    rough = dict(gloss=0.07, brick=0.9, matte=0.85, satin=0.45, metal=0.35, glass=0.0, emit=0.5)[kind]
    p.inputs['Roughness'].default_value = rough
    if tex:
        ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = bpy.data.images.load(os.path.join(texdir, tex))
        if 'brick' in tex:
            hs = nt.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = 0.9; hs.inputs['Value'].default_value = 0.85
            nt.links.new(ti.outputs['Color'], hs.inputs['Color']); nt.links.new(hs.outputs['Color'], p.inputs['Base Color'])
        else:
            nt.links.new(ti.outputs['Color'], p.inputs['Base Color'])
        bumpf = {'brick.jpg': 'brick_bump.jpg', 'brick_vault_aged.jpg': 'brick_bump.jpg', 'floor_wood_glossy.jpg': 'floor_wood_bump.jpg'}.get(tex)
        if bumpf:
            bi = nt.nodes.new('ShaderNodeTexImage'); bi.image = bpy.data.images.load(os.path.join(texdir, bumpf))
            bi.image.colorspace_settings.name = 'Non-Color'
            bn = nt.nodes.new('ShaderNodeBump'); bn.inputs['Strength'].default_value = 0.6 if kind == 'brick' else 0.25
            bn.inputs['Distance'].default_value = 0.01
            nt.links.new(bi.outputs['Color'], bn.inputs['Height']); nt.links.new(bn.outputs['Normal'], p.inputs['Normal'])
    if kind == 'gloss':
        p.inputs['Coat Weight'].default_value = 1.0; p.inputs['Coat Roughness'].default_value = 0.03
        p.inputs['Roughness'].default_value = 0.25
    if kind == 'metal':
        p.inputs['Metallic'].default_value = 1.0
    if kind == 'glass':
        p.inputs['Transmission Weight'].default_value = 1.0; p.inputs['IOR'].default_value = 1.0
        p.inputs['Alpha'].default_value = 1.0
    if kind == 'emit':
        p.inputs['Emission Color'].default_value = col; p.inputs['Emission Strength'].default_value = 25.0 if 'LED' in name else 40.0
    mats[name] = m

hide_layers = set()
if which in ('plan', 'axo'):
    hide_layers = {'05 Ceiling - timber beams', '06 Ceiling - brick vaults', '10 Cable trays & services', '09 Lighting'}
for o in data['objs']:
    if o['layer'] in hide_layers:
        continue
    if which in ('plan', 'axo') and o['name'].startswith('Offices - dark lowered'):
        continue
    me = bpy.data.meshes.new(o['name'])
    me.from_pydata([tuple(v) for v in o['V']], [], [tuple(f) for f in o['F']])
    uvl = me.uv_layers.new()
    for poly in me.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            uvl.data[li].uv = tuple(o['UV'][vi])
    me.materials.append(mats[o['mat']])
    ob = bpy.data.objects.new(o['name'], me); sc.collection.objects.link(ob)

# world
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.75, 0.82, 0.95, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.2 if which not in ('plan', 'axo') else 1.0

def light(kind, loc, energy, size=0.5, rot=(0, 0, 0), color=(1, 0.85, 0.65)):
    ld = bpy.data.lights.new('l', kind); ld.energy = energy; ld.color = color
    if kind == 'AREA': ld.size = size
    else: ld.shadow_soft_size = size
    ob = bpy.data.objects.new('l', ld); ob.location = loc; ob.rotation_euler = rot; sc.collection.objects.link(ob)

if which not in ('plan', 'axo'):
    # daylight through windows: area light just inside each window, facing into the room (-y)
    for x in [2.6, 7.1, 11.6, 16.1, 20.6, 27.3, 31.8, 36.6]:
        ld = bpy.data.lights.new('win', 'AREA'); ld.shape = 'RECTANGLE'; ld.size = 1.6; ld.size_y = 2.4
        ld.energy = 900; ld.color = (0.85, 0.9, 1.0)
        ob = bpy.data.objects.new('win', ld); ob.location = (x, 14.45, 2.1); ob.rotation_euler = (math.radians(90), 0, 0)
        sc.collection.objects.link(ob)
    for o in data['objs']:
        if o['mat'] == 'Light - lamp' and ('bulb' in o['name'] or 'glow' in o['name']):
            c = o['V'].mean(axis=0)
            light('POINT', (c[0], c[1], c[2] - 0.12), 70 if 'glow' in o['name'] else 110, 0.1)
    for x in (4, 10, 16, 22):
        light('POINT', (x, 9.75, 4.05), 120, 0.5)
    for x in (27, 32, 37):
        light('AREA', (x, 9, 3.6), 250, 2.0, color=(1, 0.95, 0.9))
    for x in (14, 18, 22):
        light('AREA', (x, 4.5, 3.45), 80, 1.0, color=(1, 0.95, 0.9))
    light('AREA', (6, 2.5, 3.0), 400, 2.0, color=(1, 0.95, 0.9)); light('AREA', (31, 2.5, 3.2), 300, 2.0, color=(1, 0.95, 0.9)); light('AREA', (36.5, 11, 3.4), 300, 2.0, color=(1, 0.97, 0.95))

cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
VIEWS = {
    'v1_hall_east': ((1.4, 9.0, 1.6), (24, 9.8, 1.9), 15),
    'v2_hall_sign': ((22.5, 8.2, 1.6), (0, 8.7, 1.6), 16),
    'v3_entry_arches': ((31.5, 5.8, 1.6), (24.6, 9.2, 1.8), 15),
    'v4_lounge': ((15.5, 12.8, 1.6), (6, 5.8, 1.3), 16),
    'v5_ceiling': ((10, 6.5, 1.5), (14, 12, 4.2), 14),
    'v6_window_wall': ((11.6, 7.0, 1.6), (11.6, 14, 2.0), 17),
    'v7_kitchen': ((27.6, 7.2, 1.6), (28.0, 14, 1.3), 15),
}
if which == 'plan':
    cam_d.type = 'ORTHO'; cam_d.ortho_scale = 42; cam.location = (20, 7, 30); cam.rotation_euler = (0, 0, 0)
    sc.render.resolution_x, sc.render.resolution_y = res, int(res * 16 / 42)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 3.0
    light('SUN', (0, 0, 10), 4.0, rot=(0.2, 0.1, 0), color=(1, 1, 1))
elif which == 'axo':
    cam.location = (44, -9, 24); d = Vector((19, 7, 0)) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = 30
    sc.render.resolution_x, sc.render.resolution_y = res, int(res * 9 / 16)
    light('SUN', (0, 0, 10), 4.0, rot=(0.6, 0.3, 0.8), color=(1, 0.97, 0.92))
else:
    loc, tgt, lens = VIEWS[which]
    cam.location = loc; d = Vector(tgt) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = res, int(res * 9 / 16)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 0.6 if which not in ('plan', 'axo') else 0
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90
sc.render.filepath = os.path.join(outdir, which + '.jpg')
bpy.ops.render.render(write_still=True)
print('done', which)
