"""Local volume repairs for the separate hair; no reference/body edits."""
import bpy,bmesh,math,numpy as np
from mathutils import Vector
col=bpy.data.collections['HAIR_03_Editable_Lock_Volumes'];root=bpy.data.objects['Trainer_Hair.Placement']
mat=bpy.data.materials['Hair neutral modelling clay']
def mesh(name,vs,fs):
 me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
 ob=bpy.data.objects.new(name,me);col.objects.link(ob);ob.parent=root;me.materials.append(mat)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
 for f in me.polygons:f.use_smooth=False
 return ob

# A solid tapered ponytail envelope, not a bundle of thin disconnected ribbons.
rows=[(1.895,-.014,.130,.001,.001),(1.86,-.020,.150,.040,.040),
 (1.80,-.015,.170,.065,.063),(1.72,0,.190,.075,.067),
 (1.62,.010,.190,.071,.065),(1.52,0,.185,.055,.045),
 (1.43,.010,.180,.032,.025),(1.357,0,.170,.0005,.0005)]
vs=[];fs=[];N=16
for z,cx,cy,rx,ry in rows:
 for j in range(N):
  a=2*math.pi*j/N;vs.append((cx+rx*math.cos(a),cy+ry*math.sin(a),z))
for i in range(len(rows)-1):
 for j in range(N):fs.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j))
fs.extend([tuple(reversed(range(N))),tuple((len(rows)-1)*N+j for j in range(N))])
mesh('Hair.Ponytail.MainVolume',vs,fs)
old=bpy.data.objects.get('Hair.Ponytail.Centre')
if old:old.hide_render=True;old.hide_set(True);old['superseded_by']='Hair.Ponytail.MainVolume'

# Side scalp silhouettes are taken from the side drawing's main swept-back mass.
caprows=[(125,740,840),(150,670,863),(175,635,882),(200,640,885),
 (225,650,894),(250,648,903),(275,661,909),(300,669,906),
 (325,682,901),(350,697,887),(375,722,867),(400,776,844),(410,801,824)]
def sidex(y,z):
 return .014+.105*math.sqrt(max(.06,1-((y-.025)/.160)**2))*math.sqrt(max(.12,1-((z-1.70)/.195)**2))
for side in [-1,1]:
 vs=[];fs=[];C=7
 for py,front,back in caprows:
  for j in range(C):
   y=((front+(back-front)*j/(C-1))-760)/1250;z=(2400-py)/1250
   vs.append((side*sidex(y,z),y,z))
 for i in range(len(caprows)-1):
  for j in range(C-1):a=i*C+j;fs.append((a,a+1,a+C+1,a+C))
 n=len(vs);vs.extend([(x-side*.008,y,z) for x,y,z in vs])
 fs.extend([tuple(v+n for v in reversed(f)) for f in list(fs)])
 boundary=list(range(C))+[i*C+C-1 for i in range(1,len(caprows))]+list(range(n-2,n-C-1,-1))+[i*C for i in range(len(caprows)-2,0,-1)]
 for a,b in zip(boundary,boundary[1:]+boundary[:1]):fs.append((a,b,b+n,a+n))
 ob=mesh('Hair.Scalp.SideSurface.'+str(side),vs,fs)
 ob['construction']='Source left-view swept scalp profile with curved head-conforming lateral surface.'
for ob in bpy.data.objects:
 if ob.name.startswith('Hair.ScalpFlow.'):
  sign=-1 if '-1.' in ob.name else 1
  for v in ob.data.vertices:v.co.x=sign*(sidex(v.co.y,v.co.z)+.003)
  ob.data.update()

# Each frontal cheek group is bounded by the original image's own alpha outline.
im=next(i for i in bpy.data.images if i.name.startswith('02_trainer_hair_v2.png'))
alpha=np.array(im.pixels[:],dtype=np.float32).reshape(724,2172,4)[::-1,:,3]
groups={'left':[o for o in col.objects if o.type=='MESH' and (o.name.startswith('Hair.Left.') or o.name.startswith('Hair.Fringe.'))],
        'right':[o for o in col.objects if o.type=='MESH' and o.name.startswith('Hair.Right.')]}
def section_x(objects,z):
 xs=[]
 for ob in objects:
  for e in ob.data.edges:
   p,q=[ob.data.vertices[i].co for i in e.vertices]
   if p.z<=z<q.z or q.z<=z<p.z:xs.append(p.x+(q.x-p.x)*(z-p.z)/(q.z-p.z))
 return (min(xs),max(xs)) if len(xs)>1 else None
for side,objects in groups.items():
 yy=np.arange(215,567);source=[];target=[]
 for py in yy:
  z=(2400-py)/1250;source.append(section_x(objects,z))
  x0,x1=(40,300) if side=='left' else (300,510)
  xs=np.where(alpha[max(0,py-2):py+3,x0:x1]>.5)[1]
  target.append(((xs.min()+x0-300)/1250,(xs.max()+x0-300)/1250) if len(xs) else None)
 displacements={}
 for ob in objects:
  for v in ob.data.vertices:
   py=2400-v.co.z*1250;j=int(np.clip(round(py)-215,0,len(yy)-1))
   old=source[j];new=target[j]
   if py<220 or old is None or new is None:continue
   a,b=old;c,d=new
   if b-a<.008:continue
   u=(v.co.x-a)/(b-a);x=c+u*(d-c)
   w=min(1,(py-215)/35)
   displacements[(ob.name,v.index)]=np.clip(x-v.co.x,-.028,.028)*w
 for (name,idx),delta in displacements.items():bpy.data.objects[name].data.vertices[idx].co.x+=float(delta)
 for ob in objects:ob.data.update()

for n in ['Front','Left','Back','Right']:bpy.data.objects['Hair.Original.'+n].hide_render=False if n=='Left' else True
bpy.context.scene.camera=bpy.data.objects['Hair.Ortho.Left']
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print('Solid ponytail and swept scalp repaired; cheek envelope matched to immutable front source.')
