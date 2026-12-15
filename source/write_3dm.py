import pickle, sys, os, math
import rhino3dm as r

scene, outpath = sys.argv[1], sys.argv[2]
data = pickle.load(open(scene, 'rb'))
m = r.File3dm()
m.Settings.ModelUnitSystem = r.UnitSystem.Meters
m.Settings.ModelAbsoluteTolerance = 0.001

LAYER_COL = {
    '01 Floor': (98, 50, 30), '02 Brick walls - exterior': (172, 104, 70), '03 Brick walls - interior & arches': (190, 120, 80),
    '04 Partitions - anthracite': (70, 77, 83), '05 Ceiling - timber beams': (78, 58, 42), '06 Ceiling - brick vaults': (150, 95, 70),
    '07 Windows': (120, 170, 200), '08 Doors': (168, 98, 50), '09 Lighting': (240, 200, 60), '10 Cable trays & services': (150, 150, 160),
    '11 Furniture': (120, 120, 120), '12 Signage': (30, 30, 30), '13 Notes': (200, 0, 0)}
lidx = {}
for name, col in LAYER_COL.items():
    L = r.Layer(); L.Name = name; L.Color = col + (255,)
    m.Layers.Add(L); lidx[name] = len(m.Layers) - 1

midx = {}
for name, (rgb, tex, su, sv, kind) in data['mats'].items():
    mt = r.Material(); mt.Name = name
    mt.DiffuseColor = tuple(rgb) + (255,)
    if kind == 'gloss':           # glossy lacquered floor
        mt.Reflectivity = 0.35; mt.ReflectionGlossiness = 0.92; mt.Shine = r.Material.MaxShine * 0.9
        mt.SpecularColor = (255, 255, 255, 255); mt.FresnelReflections = True
    elif kind == 'satin':
        mt.Reflectivity = 0.08; mt.ReflectionGlossiness = 0.6; mt.Shine = r.Material.MaxShine * 0.4
    elif kind == 'metal':
        mt.Reflectivity = 0.5; mt.ReflectionGlossiness = 0.7; mt.Shine = r.Material.MaxShine * 0.7
    elif kind == 'glass':
        mt.Transparency = 0.85; mt.IndexOfRefraction = 1.52; mt.Reflectivity = 0.1; mt.FresnelReflections = True
    elif kind == 'emit':
        mt.EmissionColor = tuple(rgb) + (255,)
    else:
        mt.Reflectivity = 0.0; mt.Shine = 0.0
    if tex:
        t = r.Texture(); t.FileName = tex
        mt.SetBitmapTexture(t)
        bump = {'brick.jpg': 'brick_bump.jpg', 'brick_vault_aged.jpg': 'brick_bump.jpg', 'floor_wood_glossy.jpg': 'floor_wood_bump.jpg'}.get(tex)
        if bump:
            b = r.Texture(); b.FileName = bump; mt.SetBumpTexture(b)
    r_ = m.Materials.Add(mt); midx[name] = len(m.Materials) - 1

for o in data['objs']:
    me = r.Mesh()
    for v in o['V']:
        me.Vertices.Add(float(v[0]), float(v[1]), float(v[2]))
    for f in o['F']:
        if len(f) == 4: me.Faces.AddFace(*[int(i) for i in f])
        else: me.Faces.AddFace(int(f[0]), int(f[1]), int(f[2]))
    for uv in o['UV']:
        me.TextureCoordinates.Add(float(uv[0]), float(uv[1]))
    me.Normals.ComputeNormals()
    a = r.ObjectAttributes(); a.Name = o['name']; a.LayerIndex = lidx[o['layer']]
    a.MaterialSource = r.ObjectMaterialSource.MaterialFromObject; a.MaterialIndex = midx[o['mat']]
    m.Objects.AddMesh(me, a)

ok = m.Write(outpath, 8)
print('written', ok, len(data['objs']))
