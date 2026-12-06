"""Build source-guided polygonal hair beside the existing trainer.

Retain four source-pixel planar edge frames and exact original UV images. The
hair is made of a scalp surface and individually closed tapered lock volumes.
The character mesh is read for scale only and is never edited.
"""
import bpy,bmesh,numpy as np,math,json,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Hair'
OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'docs/img/새 폴더/02_trainer_hair_v2.png'
im=bpy.data.images.load(str(SOURCE),check_existing=True);im.use_fake_user=True;im.pack()
W,H=im.size[:];P=np.array(im.pixels[:],dtype=np.float32).reshape(H,W,4)[::-1]
SHA=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
S=bpy.context.scene
body=bpy.data.objects.get('Trainer_Bald.ConnectedMesh')
body_hash=hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest() if body else None

def coll(name):
 c=bpy.data.collections.new(name);S.collection.children.link(c);return c
guides=coll('HAIR_01_Locked_Four_Planar_Frames')
refimages=coll('HAIR_02_Original_Images')
haircol=coll('HAIR_03_Editable_Lock_Volumes')
review=coll('HAIR_04_Orthographic_Cameras')
X=1.05;SCALE=1250.;ANCHOR=2400.
root=bpy.data.objects.new('Trainer_Hair.Placement',None);haircol.objects.link(root)
root.location=(X,0,0);root.empty_display_type='PLAIN_AXES';root.empty_display_size=.06
root['placement']='Separate hair beside trainer, actual intended attachment scale. Geometry head region around z=1.70m.'
root['source_sha256']=SHA;root['source_pixels_per_metre']=SCALE
root['scale_basis']='Front face opening about 200 source pixels -> 0.16m trainer head width; same scale for all hair views.'

def material(name,c):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*c,1)
 bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
 bs.inputs['Base Color'].default_value=(*c,1);bs.inputs['Roughness'].default_value=.75
 return m
clay=material('Hair neutral modelling clay',(.25,.29,.35))
tie_mat=material('Hair tie neutral modelling clay',(.36,.39,.43))
objects=[]
def mesh(name,vs,fs,mat=clay):
 me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
 ob=bpy.data.objects.new(name,me);haircol.objects.link(ob);ob.parent=root;me.materials.append(mat)
 bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
 for f in me.polygons:f.use_smooth=False
 objects.append(ob);return ob

# Trace original ink without moving either the drawing or the resulting frame.
text=(ROOT/'Tools/Characters/trace_original_trainer_frames.py').read_text(encoding='utf-8')
scope={'np':np};exec(text[text.index('def dilate('):text.index('record={}')],scope)
record={}
VIEWS=[('Front',40,510,300,(X,-.38,0)),('Left',530,1110,760,(X-.32,0,0)),('Back',1140,1570,1358,(X,.40,0)),('Right',1600,2172,1940,(X+.32,0,0))]
for name,x0,x1,cx,loc in VIEWS:
 raw=P[15:715,x0:x1];white=(raw[:,:,3]>.5)&(raw[:,:,:3].mean(axis=2)>.80)
 ink=(raw[:,:,3]>.12)&(raw[:,:,:3].mean(axis=2)<.45)&scope['dilate'](white,4)
 sk=scope['skeleton'](ink);coords=np.argwhere(sk);lookup={tuple(p):i for i,p in enumerate(coords)}
 vs=[];es=[]
 for y,x in coords:
  u=(x+x0-cx)/SCALE;z=(ANCHOR-y-15)/SCALE
  vs.append({'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[name])
 for i,(y,x) in enumerate(coords):
  for dy,dx in [(0,1),(1,0),(1,1),(1,-1)]:
   j=lookup.get((y+dy,x+dx))
   if j is not None and not(dy and dx and ((y,x+dx) in lookup or (y+dy,x) in lookup)):es.append((i,j))
 me=bpy.data.meshes.new('Hair.'+name+'.SourceInk');me.from_pydata(vs,es,[]);me.update()
 ob=bpy.data.objects.new('Hair.Frame.'+name,me);guides.objects.link(ob);ob.location=loc
 ob.display_type='WIRE';ob.show_in_front=True;ob.hide_select=True;ob.hide_render=True
 ob.lock_location=(True,True,True);ob.lock_rotation=(True,True,True);ob.lock_scale=(True,True,True)
 ob['source_sha256']=SHA;ob['crop']=[x0,15,x1,715];ob['source_origin']=[cx,ANCHOR];ob['source_pixels_per_metre']=SCALE
 record[name]={'vertices':len(vs),'edges':len(es),'location':loc}
 # Exact UV image crop, hidden by default but retained for orthographic overlay.
 pix=[(x0,715),(x1,715),(x1,15),(x0,15)];vs=[]
 for x,y in pix:
  u=(x-cx)/SCALE;z=(ANCHOR-y)/SCALE
  vs.append({'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[name])
 me=bpy.data.meshes.new('Hair.'+name+'.OriginalUV');me.from_pydata(vs,[],[(0,1,2,3)]);me.update()
 uv=me.uv_layers.new()
 for loop,(px,py) in zip(me.loops,pix):uv.data[loop.index].uv=(px/W,1-py/H)
 ob=bpy.data.objects.new('Hair.Original.'+name,me);refimages.objects.link(ob);ob.location=loc;ob.hide_render=True;ob.hide_set(True);ob.hide_select=True
 mat=bpy.data.materials.new('Hair.'+name+'.Original PNG');mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
 tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im
 em=nt.nodes.new('ShaderNodeEmission');nt.links.new(tex.outputs['Color'],em.inputs['Color'])
 tr=nt.nodes.new('ShaderNodeBsdfTransparent');mix=nt.nodes.new('ShaderNodeMixShader')
 alpha=nt.nodes.new('ShaderNodeMath');alpha.operation='MULTIPLY';alpha.inputs[1].default_value=.48;nt.links.new(tex.outputs['Alpha'],alpha.inputs[0])
 nt.links.new(alpha.outputs[0],mix.inputs[0]);nt.links.new(tr.outputs[0],mix.inputs[1]);nt.links.new(em.outputs[0],mix.inputs[2])
 out=nt.nodes.new('ShaderNodeOutputMaterial');nt.links.new(mix.outputs[0],out.inputs['Surface']);me.materials.append(mat)

# Skull envelope: open face and neck, no surface across the face opening.
vs=[(0,.025,1.82)];fs=[];N=24;R=7
for k in range(1,R+1):
 t=k/R;f=math.sin(t*math.pi/2)
 for j in range(N):
  a=2*math.pi*j/N;c=math.cos(a)
  rim=1.595+.150*max(c,0)**2
  vs.append((.098*math.sin(a)*f,.012-.116*c*f,1.82-(1.82-rim)*(1-math.cos(t*math.pi/2))))
for j in range(N):fs.append((0,1+j,1+(j+1)%N))
for k in range(R-1):
 for j in range(N):
  a=1+k*N+j;b=1+k*N+(j+1)%N;fs.append((a,b,b+N,a+N))
cap=mesh('Hair.Scalp_OpenFace',vs,fs);cap['open_boundary']='Intentional scalp opening under locks, no face fill.'

def lock(name,centres,widths,depths,plane='front'):
 centres=[Vector(p) for p in centres];vs=[];fs=[];cross=[(1,0),(.65,-.65),(0,-1),(-.65,-.65),(-1,0),(-.65,.5),(0,.65),(.65,.5)]
 previous_axis=None;previous_normal=None
 for i,c in enumerate(centres):
  tangent=centres[min(i+1,len(centres)-1)]-centres[max(i-1,0)]
  if plane=='tail':
   axis=Vector((1,0,0));normal=tangent.cross(axis).normalized()
  else:
   normal=Vector((0,1,0)) if plane=='front' else Vector((1,0,0))
   axis=tangent.cross(normal).normalized()
  if previous_axis is not None and axis.dot(previous_axis)<0:axis=-axis
  if previous_normal is not None and normal.dot(previous_normal)<0:normal=-normal
  previous_axis=axis.copy();previous_normal=normal.copy()
  w=max(widths[i],.0004);d=max(depths[i],.0003)
  for u,v in cross:vs.append(tuple(c+axis*(u*w)+normal*(v*d)))
 for i in range(len(centres)-1):
  for j in range(8):fs.append((i*8+j,i*8+(j+1)%8,(i+1)*8+(j+1)%8,(i+1)*8+j))
 fs.extend([tuple(reversed(range(8))),tuple((len(centres)-1)*8+j for j in range(8))])
 ob=mesh(name,vs,fs);ob['construction']='Tapered closed lock volume, source-guided centreline and width; flat shaded.';return ob

def frontlock(name,points,halfwidths,ys,thick=.012):
 centres=[((x-300)/SCALE,y,(ANCHOR-py)/SCALE) for (x,py),y in zip(points,ys)]
 d=[thick*(.8 if i==0 else 1) for i in range(len(points))];d[-1]=.0005
 ob=lock(name,centres,[w/SCALE for w in halfwidths],d)
 ob['front_source_pixel_centres']=json.dumps(points);return ob

# Distinct asymmetric front sweep and hanging cheek locks, traced in source pixels.
frontlock('Hair.Fringe.Swept_Left',[(330,207),(282,161),(217,172),(160,207),(119,244),(94,264)],[7,30,32,29,19,0],[-.112,-.105,-.112,-.119,-.114,-.103])
frontlock('Hair.Fringe.Left_Outer',[(326,213),(258,191),(187,224),(137,289),(108,359),(99,413)],[9,27,30,26,17,0],[-.12,-.125,-.133,-.125,-.102,-.072])
frontlock('Hair.Left.Middle',[(292,217),(230,239),(188,301),(154,379),(145,444),(132,493)],[10,25,27,22,16,0],[-.122,-.142,-.137,-.107,-.061,-.028])
frontlock('Hair.Left.Inner_Long',[(303,219),(254,237),(214,278),(190,350),(180,432),(177,506),(183,566)],[8,20,23,20,18,13,0],[-.12,-.147,-.147,-.122,-.07,-.019,.018])
frontlock('Hair.Left.Split_Tip',[(233,252),(192,302),(169,366),(157,432),(157,491),(167,543)],[11,16,17,17,13,0],[-.114,-.122,-.11,-.067,-.015,.02])
frontlock('Hair.Right.Outer',[(330,211),(386,227),(430,276),(453,336),(461,395),(440,443)],[9,27,28,24,17,0],[-.117,-.129,-.122,-.099,-.06,-.017])
frontlock('Hair.Right.Middle',[(335,214),(384,251),(417,313),(422,387),(407,465),(389,543)],[9,25,25,24,17,0],[-.124,-.142,-.132,-.089,-.036,.016])
frontlock('Hair.Right.Inner_Long',[(337,219),(371,250),(393,310),(394,383),(381,458),(366,557)],[7,20,21,19,15,0],[-.127,-.15,-.145,-.112,-.054,.014])

# Pulled-back bands follow the skull surface and converge at the ponytail tie.
for side in [-1,1]:
 for band in range(4):
  z=1.70+band*.025
  centres=[(side*.075,-.079,z+.035),(side*.101,-.032,z+.042),(side*.096,.035,z+.038),(side*.067,.093,1.77+band*.008),(side*.018,.139,1.797)]
  lock('Hair.ScalpFlow.'+str(side)+'.'+str(band),centres,[.018,.020,.020,.016,.007],[.004]*5,plane='side')

# High ponytail. Its silhouette is distinct from the swept scalp and cheek locks.
tail_paths=[
 ('Centre',[(0,.145,1.795),(-.015,.201,1.905),(-.014,.258,1.83),(.0,.281,1.68),(.008,.280,1.51),(.0,.247,1.357)],[.027,.048,.058,.053,.043,0]),
 ('Left',[(0,.15,1.795),(-.042,.209,1.888),(-.069,.252,1.79),(-.073,.285,1.64),(-.065,.294,1.48),(-.067,.270,1.409)],[.024,.034,.038,.033,.025,0]),
 ('Right',[(.012,.15,1.80),(.035,.205,1.88),(.061,.256,1.79),(.073,.282,1.64),(.069,.279,1.49),(.078,.247,1.426)],[.026,.037,.037,.034,.024,0]),
 ('Left_Outer',[(0,.159,1.803),(-.046,.229,1.862),(-.081,.279,1.73),(-.102,.293,1.58),(-.092,.257,1.49)],[.020,.027,.029,.025,0]),
 ('Right_Outer',[(.012,.16,1.80),(.052,.231,1.856),(.088,.282,1.74),(.105,.294,1.61),(.104,.256,1.523)],[.02,.027,.028,.024,0]),
 ('Rear_Overlay',[(0,.16,1.80),(.019,.23,1.86),(.032,.31,1.72),(.014,.322,1.57),(.024,.288,1.386)],[.024,.031,.032,.028,0])]
for name,path,widths in tail_paths:
 path=[(x*.82,y,z) for x,y,z in path]
 lock('Hair.Ponytail.'+name,path,[w*.9 for w in widths],[.017,.025,.026,.024,.018,.0005][:len(path)],plane='tail')

# Low-poly tie ring in the X/Z plane, around the ponytail root direction.
vs=[];fs=[];N=20;K=6
for i in range(N):
 a=2*math.pi*i/N
 for j in range(K):
  b=2*math.pi*j/K;r=.040+.007*math.cos(b)
  vs.append((r*math.cos(a),.146+.007*math.sin(b),1.797+r*math.sin(a)))
for i in range(N):
 for j in range(K):fs.append((i*K+j,i*K+(j+1)%K,((i+1)%N)*K+(j+1)%K,((i+1)%N)*K+j))
mesh('Hair.Ponytail.Tie',vs,fs,tie_mat)

for name,eye in [('Front',(X,-3,1.65)),('Back',(X,3,1.65)),('Left',(X-3,0,1.65)),('Right',(X+3,0,1.65))]:
 cd=bpy.data.cameras.new('Hair.Ortho.'+name);cam=bpy.data.objects.new('Hair.Ortho.'+name,cd);review.objects.link(cam)
 cd.type='ORTHO';cd.ortho_scale=.66;cam.location=eye;cam.rotation_euler=(Vector((X,0,1.65))-cam.location).to_track_quat('-Z','Y').to_euler()

root['reference_views']='Four immutable source-pixel frames plus original UV crops retained around separate hair.'
audit={'source':str(SOURCE),'source_sha256':SHA,'source_size':[W,H],'pixel_scale':SCALE,'placement':[X,0,0],
       'body_geometry_unchanged':body_hash==hashlib.sha256(np.array([v.co[:] for v in body.data.vertices],dtype=np.float64).tobytes()).hexdigest(),
       'frames':record,'hair_objects':[o.name for o in objects],
       'faces':sum(len(o.data.polygons) for o in objects),'vertices':sum(len(o.data.vertices) for o in objects),
       'open_boundaries':'Scalp lower edge is intentionally open; locks and tie are closed volumes.',
       'status':'Source-guided initial construction; orthographic silhouette review pending.'}
(OUT/'hair-construction-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
for ob in S.objects:ob.select_set(False)
for ob in objects:ob.select_set(True)
bpy.context.view_layer.objects.active=cap
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL';sp.overlay.show_extras=False
  sp.region_3d.view_location=(.48,0,1.18);sp.region_3d.view_rotation=Vector((2,-6,1.5)).to_track_quat('Z','Y')
  sp.region_3d.view_distance=3.1;sp.region_3d.view_perspective='ORTHO'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-hair-beside.blend'))
print('HAIR_CREATED',json.dumps(audit))
