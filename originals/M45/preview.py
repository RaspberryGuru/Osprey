import bpy as b, json, mathutils as m
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=False
s.world=b.data.worlds.new('Sky');s.world.color=(.38,.46,.6)
def mat(c):
 a=b.data.materials.new(str(c));a.diffuse_color=(*c,1);return a
white,blue,ink,amber,floor=[mat(c) for c in [(0.83,.87,.93),(.025,.115,.19),(.014,.024,.037),(.99,.21,.018),(.38,.46,.56)]]
b.ops.wm.stl_import(filepath=b.path.abspath('/workspace/Osprey/M45/Both.stl'))
o=b.context.object
mod=o.modifiers.new('Symmetry','MIRROR');mod.use_axis=(False,True,False);mod.use_bisect_axis=(False,True,False);mod.use_bisect_flip_axis=(False,False,False)
for a in [white,blue,ink,amber]:o.data.materials.append(a)
for f in o.data.polygons:
 x,y,z=f.center;y=abs(y);f.use_smooth=True
 if y>.836:f.material_index=1
 elif y>.795:f.material_index=3
 elif x<-.11 and y>.4:f.material_index=3 if -.145<x<-.10 else 2
 elif x<0 and y>.44:f.material_index=1
 elif z<-.19:f.material_index=2
 elif x>.73 and z>.045:f.material_index=3 if .10<z<.117 else 1
 elif x>.27 and x<.75:f.material_index=2 if y>.13 or z>-.025 else 0
 elif z<-.135:f.material_index=1
exec(open("paint").read())
for n,c,g,V,F in json.load(open('../A04/Belly/mesh.json')):
 if 'Cruise_Propeller' in n:
  mesh=b.data.meshes.new(n);mesh.from_pydata([[a*.001 for a in v] for v in V],[],F);obj=b.data.objects.new(n,mesh);s.collection.objects.link(obj);mesh.materials.append(ink)
b.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.273));b.context.object.data.materials.append(floor)
for pos,pow,size in [((-1,-1,2.6),115,2),((1,2,1.8),150,1.5)]:
 b.ops.object.light_add(type='AREA',location=pos);l=b.context.object;l.data.energy=pow;l.data.size=size;l.rotation_euler=(-l.location).to_track_quat('-Z','Y').to_euler()
b.ops.object.camera_add(location=(-2.8,-2.35,1.65));cam=b.context.object;s.camera=cam;cam.data.type='ORTHO'
cam.rotation_euler=(m.Vector((.12,0,0))-cam.location).to_track_quat('-Z','Y').to_euler()
s.render.resolution_x=1600;s.render.resolution_y=1060
b.context.view_layer.update()
pts=[cam.matrix_world.inverted()@v.co for v in o.evaluated_get(b.context.evaluated_depsgraph_get()).data.vertices]
x,y=[(min(a),max(a)) for a in zip(*pts)][:2]
cam.location+=cam.rotation_euler.to_matrix()@m.Vector((sum(x)/2,sum(y)/2,0))
cam.data.ortho_scale=max(x[1]-x[0],(y[1]-y[0])*1.51)*1.14
s.render.filepath='/workspace/Osprey/M45/Osprey.png'
b.ops.render.render(write_still=True)
