import bpy, os
from mathutils import Vector
s=bpy.context.scene
out=os.path.join(os.path.dirname(bpy.data.filepath),'Review','SideLockFit');os.makedirs(out,exist_ok=True)
views=[('Front',170,350,260),('Left',515,740,617),('Back',910,1090,1000),('Right',1260,1485,1382)]
states={o.name:o.hide_render for o in bpy.data.objects};oldcam=s.camera
oldres=(s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)
for o in bpy.data.objects:
 if o.type=='MESH':o.hide_render= not (o.name=='Trainer_Bald.ConnectedMesh' or (o.name.startswith('Attached.Hair.') and not o.hide_get()))
s.render.resolution_x=1600;s.render.resolution_y=1000;s.render.resolution_percentage=100
s.cycles.samples=24
for name,x0,x1,cx in views:
 base=bpy.data.objects['Trainer.HairCheck.'+name]
 right=base.rotation_quaternion@Vector((1,0,0)) if base.rotation_mode=='QUATERNION' else base.rotation_euler.to_quaternion()@Vector((1,0,0))
 points=[]
 for px,py in [(x0,315),(x1,315),(x1,55),(x0,55)]:
  u=(px-cx)/500;z=(984-py)/500
  p=Vector((u,-.65,z)) if name=='Front' else Vector((-u,.65,z)) if name=='Back' else Vector((-.65,u,z)) if name=='Left' else Vector((.65,-u,z))
  points.append(p+right*.56)
 mesh=bpy.data.meshes.new('Temporary.Reference');mesh.from_pydata(points,[],[(0,1,2,3)]);mesh.update()
 uv=mesh.uv_layers.new()
 for i,(px,py) in enumerate([(x0,315),(x1,315),(x1,55),(x0,55)]):uv.data[i].uv=(px/1536,1-py/1024)
 obj=bpy.data.objects.new('Temporary.Reference',mesh);s.collection.objects.link(obj);obj.data.materials.append(bpy.data.objects['CombinedDesign.Image.'+name].data.materials[0])
 cam=base.copy();cam.data=base.data.copy();s.collection.objects.link(cam);cam.location+=right*.28;cam.data.ortho_scale=1.3;s.camera=cam
 s.render.filepath=os.path.join(out,'comparison-'+name.lower()+'.png');bpy.ops.render.render(write_still=True)
 bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(mesh);data=cam.data;bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(data)
for n,v in states.items():
 o=bpy.data.objects.get(n)
 if o:o.hide_render=v
s.camera=oldcam
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=oldres
print(out)
