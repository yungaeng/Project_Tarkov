"""Trace the actual black drawing strokes, without moving the reference image.

Edge-only planar mesh frames retain all source strokes at source pixel positions.
They are construction guides rather than remeshed mannequin surfaces.
"""
import bpy,numpy as np,hashlib,json
from pathlib import Path
OUT=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\02_Trainer_Bald')
im=next(i for i in bpy.data.images if i.name.startswith('02_trainer_bald_v2.original'))
a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1,:,:3].mean(axis=2)
col=bpy.data.collections.get('01_LOCKED_SourcePixel_Planar_Frames')
if col:
 for ob in list(col.objects):bpy.data.objects.remove(ob,do_unlink=True)
else:
 col=bpy.data.collections.new('01_LOCKED_SourcePixel_Planar_Frames');bpy.context.scene.collection.children.link(col)

def dilate(m,r):
 p=np.pad(m,r);return np.logical_or.reduce([p[y:y+m.shape[0],x:x+m.shape[1]] for y in range(r*2+1) for x in range(r*2+1)])
def skeleton(m):
 m=np.pad(m,1)
 for iteration in range(50):
  changed=False
  for step in range(2):
   p=[m[:-2,1:-1],m[:-2,2:],m[1:-1,2:],m[2:,2:],m[2:,1:-1],m[2:,:-2],m[1:-1,:-2],m[:-2,:-2]]
   count=sum(x.astype(np.uint8) for x in p)
   transition=sum((~p[i]&p[(i+1)%8]).astype(np.uint8) for i in range(8))
   if step==0:guard=~(p[0]&p[2]&p[4])&~(p[2]&p[4]&p[6])
   else:guard=~(p[0]&p[2]&p[6])&~(p[0]&p[4]&p[6])
   remove=m[1:-1,1:-1]&(count>=2)&(count<=6)&(transition==1)&guard
   if remove.any():changed=True;m[1:-1,1:-1][remove]=False
  if not changed:break
 return m[1:-1,1:-1]

record={}
for name,x0,x1,cx,loc in [('Front',15,500,260,(0,-.6,0)),('Left',505,680,590,(-.65,0,0)),('Back',725,1210,967,(0,.6,0)),('Right',1310,1490,1390,(.65,0,0))]:
 raw=a[90:992,x0:x1]
 # Background has no bright white neighbours. Exclude it before thinning the ink.
 ink=(raw<.36)&dilate(raw>.90,5)
 m=skeleton(ink);coords=np.argwhere(m);ids={tuple(p):i for i,p in enumerate(coords)}
 vs=[];es=[]
 for y,x in coords:
  u=(x+x0-cx)/500;z=(984-y-90)/500
  vs.append({'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[name])
 for i,(y,x) in enumerate(coords):
  for dy,dx in [(0,1),(1,0),(1,1),(1,-1)]:
   j=ids.get((y+dy,x+dx))
   if j is None:continue
   # Avoid diagonals alongside an already-connected orthogonal corner.
   if dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids):continue
   es.append((i,j))
 me=bpy.data.meshes.new(name+'.ExactSourceInk');me.from_pydata(vs,es,[]);me.update()
 ob=bpy.data.objects.new(name+'.FlatTrace',me);col.objects.link(ob);ob.location=loc
 ob.display_type='WIRE';ob.show_in_front=True;ob.hide_select=True;ob.hide_render=True
 ob.lock_location=(True,True,True);ob.lock_rotation=(True,True,True);ob.lock_scale=(True,True,True)
 ob['source']='Original PNG black strokes, skeletonized in source pixels. No fitting to the character.'
 ob['source_sha256']=hashlib.sha256(bytes(im.packed_file.data)).hexdigest()
 ob['source_pixel_scale']=500;ob['source_pixel_origin']=[cx,984]
 record[name]={'vertices':len(vs),'edges':len(es),'faces':0,'type':'Original drawing ink traced as a flat edge mesh'}
bpy.context.scene['reference_status']='Original PNG packed with fake user and exact UV crops. New flat edge frames trace original ink; previous frames archived.'
(OUT/'OriginalReference'/'new-frame-provenance.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-06-original-reference-reset.blend'))
print('ORIGINAL_STROKE_FRAMES',record)
