"""Retain all four full-body references and check exact projection compatibility."""
import bpy,numpy as np,json,hashlib,ast
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:/Git Repository/Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/SurvivorHair20261211'
SOURCE=ROOT/'docs/img/새 폴더/05_survivor.png'
im=bpy.data.images.load(str(SOURCE),check_existing=True);im.pack()
a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]
for file,names in [('build_survivor_hair_fourview.py',['main_component']),('build_medic_fourview.py',['skeleton','dilate'])]:
 tree=ast.parse((ROOT/'Tools/Characters'/file).read_text(encoding='utf-8'))
 for node in tree.body:
  if isinstance(node,ast.FunctionDef) and node.name in names:exec(compile(ast.Module(body=[node],type_ignores=[]),'reference_helpers','exec'))
S=bpy.data.scenes.new('SURVIVOR | Full-body original four-view check')
bpy.context.window.scene=S
def collection(name):
 c=bpy.data.collections.new(name);S.collection.children.link(c);return c
frames=collection('01 | ORIGINAL full-body pixel stroke frames')
images=collection('02 | ORIGINAL full-body PNG planes - unchanged')
center=collection('03 | Existing body study - NOT exact matched')
review=collection('04 | Registered orthographic cameras')
sourcebody=bpy.data.objects['Survivor.Body.Reference_UNCHANGED']
body=sourcebody.copy();body.name='Survivor.FullBody.Study_NOT_MATCHED';center.objects.link(body)
body.hide_set(False);body.hide_render=False;body['exact_four_view_polygon_match']=False
sha=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
views=[('Front',0,535,273,(0,-.8,0)),('Left',540,730,624,(.8,0,0)),('Back',740,1245,995,(0,.8,0)),('Right',1248,1430,1327,(-.8,0,0))]
masks={};bounds={}
def coord(name,x,y,cx):
 u=(x-cx)/550;z=(987-y)/550
 return {'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[name]
for name,x0,x1,cx,loc in views:
 raw=a[:,x0:x1];m=main_component(raw[:,:,3]>.5);masks[name]=m
 yy,xx=np.where(m);bounds[name]={'top':int(yy.min()),'floor':int(yy.max()),'crop':[x0,0,x1,1024]}
 ink=skeleton((raw[:,:,:3].mean(2)<.94)&(raw[:,:,3]>.5)&dilate(m,1))
 pts=np.argwhere(ink);ids={tuple(p):i for i,p in enumerate(pts)};es=[]
 for i,(y,x) in enumerate(pts):
  for dy,dx in [(0,1),(1,0),(1,1),(1,-1)]:
   j=ids.get((y+dy,x+dx))
   if j is not None and not(dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids)):es.append((i,j))
 me=bpy.data.meshes.new('Survivor.FullBody.'+name+'.OriginalPixelStrokes');me.from_pydata([coord(name,x+x0,y,cx) for y,x in pts],es,[]);me.update()
 ob=bpy.data.objects.new(me.name,me);frames.objects.link(ob);ob.location=loc;ob.hide_select=True;ob.hide_render=True
 ob['source_sha256']=sha;ob['source_pixel_coordinates_retained']=True;ob['pixels_per_metre']=550
 ob.lock_location=(True,)*3;ob.lock_rotation=(True,)*3;ob.lock_scale=(True,)*3
 pix=[(x0,1024),(x1,1024),(x1,0),(x0,0)]
 me=bpy.data.meshes.new('Survivor.FullBody.'+name+'.OriginalPNG');me.from_pydata([coord(name,x,y,cx) for x,y in pix],[],[(0,1,2,3)]);me.update()
 ob=bpy.data.objects.new(me.name,me);images.objects.link(ob);ob.location=loc;ob.hide_render=True;ob.hide_select=True
 uv=me.uv_layers.new(name='Unchanged original pixels')
 for l,(x,y) in zip(me.loops,pix):uv.data[l.index].uv=(x/1536,1-y/1024)
 mat=bpy.data.materials.new('Survivor.FullBody.Original '+name);mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
 tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im;em=nt.nodes.new('ShaderNodeEmission');out=nt.nodes.new('ShaderNodeOutputMaterial')
 nt.links.new(tex.outputs['Color'],em.inputs[0]);nt.links.new(em.outputs[0],out.inputs[0]);me.materials.append(mat)
 cd=bpy.data.cameras.new('Survivor.FullBody.Compare.'+name);cd.type='ORTHO';cd.ortho_scale=1024/550
 cam=bpy.data.objects.new(cd.name,cd);review.objects.link(cam)
 u=((x0+x1)/2-cx)/550;z=(987-512)/550
 target=Vector({'Front':(u,0,z),'Back':(-u,0,z),'Left':(0,u,z),'Right':(0,-u,z)}[name])
 delta=Vector({'Front':(0,-5,0),'Back':(0,5,0),'Left':(5,0,0),'Right':(-5,0,0)}[name])
 cam.location=target+delta;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
images.hide_viewport=True;images.hide_render=True
# Compare at equal heights above the original feet, avoiding an arbitrary 1px
# vertical panel offset. Opaque whole-body opposing silhouettes must agree.
rows=[]
for height in [785,760,685,635,585,535,510,485,460,435,385,335,285,235,185,85,35]:
 measured={}
 for name in ['Front','Back']:
  py=bounds[name]['floor']-height;xs=np.flatnonzero(masks[name][py])
  measured[name]={'source_y':int(py),'width_px':int(np.ptp(xs))+1 if len(xs) else 0}
 rows.append({'height_above_feet_px':height,'front':measured['Front'],'back':measured['Back'],'difference_px':measured['Front']['width_px']-measured['Back']['width_px']})
report={'source':str(SOURCE),'sha256':sha,'original_frames_unwarped':True,'body_modified':False,
 'exact_four_view_polygon_match':False,'necessary_silhouette_condition_passed':False,
 'registration':'Same uniform scale, independent horizontal origins, floors aligned by translation only.',
 'bounds':bounds,'rows_above_feet':rows,'reason':'Whole-body front/rear orthographic silhouette widths disagree at equal heights. Interior polygon correspondence cannot fix the exterior silhouette contradiction.'}
(OUT/'fullbody-exact-match-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
np.savez_compressed(OUT/'fullbody-source-masks.npz',**masks)
# Pixel comparison: blue front, orange mirrored rear, grey agreement.
fm=np.zeros((1024,650),dtype=bool);bm=np.zeros_like(fm)
for target,name,x0,cx,sign in [(fm,'Front',0,273,1),(bm,'Back',740,995,-1)]:
 yy,xx=np.where(masks[name]);yy=yy+(987-bounds[name]['floor']);xx=325+sign*(xx+x0-cx)
 ok=(yy>=0)&(yy<1024)&(xx>=0)&(xx<650);target[yy[ok],xx[ok]]=True
overlay=np.full((1024,650,4),.04,dtype=np.float32);overlay[:,:,3]=1
overlay[fm,:3]=(.08,.70,.92);overlay[bm,:3]=(.95,.25,.12);overlay[fm&bm,:3]=(.72,.74,.76)
preview=bpy.data.images.new('Full body CHECK ONLY | Front blue Rear orange',width=650,height=1024,alpha=True)
preview.pixels.foreach_set(overlay[::-1].ravel());preview.filepath_raw=str(OUT/'fullbody-front-rear-conflict.png');preview.file_format='PNG';preview.save()
S.world=bpy.data.worlds.new('Full-body review neutral');S.world.color=(.12,.12,.12)
try:S.render.engine='BLENDER_WORKBENCH'
except TypeError:pass
S.display.shading.color_type='MATERIAL';S.camera=bpy.data.objects['Survivor.FullBody.Compare.Front']
S['exact_four_view_polygon_match']=False;S['reference_conflict']='See fullbody-exact-match-check.json: opposing source silhouette widths differ even after foot-floor alignment.'
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.region_3d.view_location=(0,0,.88);sp.region_3d.view_distance=3.25
  sp.region_3d.view_rotation=Vector((3,-6,2)).to_track_quat('Z','Y');sp.region_3d.view_perspective='ORTHO';sp.overlay.show_extras=False
  sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'survivor-fullbody-reference-check.blend'))
print('FULL_BODY_EXACT_CHECK',json.dumps(report),flush=True)
