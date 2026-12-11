"""Clip only generated hair volumes to the immutable four-view envelope."""
import bpy,bmesh,numpy as np,json,hashlib
from pathlib import Path
OUT=Path(r'F:/Git Repository/Project_Tarkov/Assets/ArtSource/Characters/SurvivorHair20261211')
S=bpy.context.scene
refs=[o for o in bpy.data.objects if o.type=='MESH' and ('OriginalPixelStrokes' in o.name or 'OriginalPNG' in o.name or o.name.startswith('Survivor.Hair.Frame.'))]
def digest(o):return hashlib.sha256(np.array([v.co[:] for v in o.data.vertices],dtype=np.float64).tobytes()+np.array(o.matrix_world,dtype=np.float64).tobytes()).hexdigest()
refhash={o.name:digest(o) for o in refs}
body=bpy.data.objects['Survivor.Body.Central_FourView_Fit'];bodyhash=digest(body)
old=bpy.data.objects['Survivor.Hair.Separate_SourceLocks']
target_material=old.data.materials[0]
envelope=bpy.data.objects['Survivor.Hair.REJECTED_Approximation_NotMatched']
col=bpy.data.collections.new('08 | Hair four-projection clipping sources - hidden');S.collection.children.link(col)
guide=envelope.copy();guide.data=envelope.data.copy();guide.name='Survivor.Hair.FourView_ClippingEnvelope';col.objects.link(guide);guide.hide_set(False);guide.hide_render=True
source=bpy.data.collections['06 | HAIR source locks before assembly - hidden']
copies=[];records=[]
for original in list(source.objects):
 cp=original.copy();cp.data=original.data.copy();col.objects.link(cp);cp.hide_set(False);cp.hide_render=False
 for o in S.objects:o.select_set(False)
 cp.select_set(True);bpy.context.view_layer.objects.active=cp
 mod=cp.modifiers.new('All four unchanged projection envelopes','BOOLEAN');mod.operation='INTERSECT';mod.object=guide
 solvers=[i.identifier for i in mod.bl_rna.properties['solver'].enum_items]
 mod.solver='MANIFOLD' if 'MANIFOLD' in solvers else 'EXACT'
 bpy.ops.object.modifier_apply(modifier=mod.name)
 bm=bmesh.new();bm.from_mesh(cp.data)
 bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0000001)
 bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(cp.data)
 non=sum(not e.is_manifold for e in bm.edges);bm.free()
 records.append({'part':original.name,'faces_after':len(cp.data.polygons),'nonmanifold_edges':non})
 print('PART_CLIPPED',original.name,len(cp.data.polygons),non,flush=True)
 if len(cp.data.polygons):copies.append(cp)
 else:bpy.data.objects.remove(cp,do_unlink=True)
vs=[];fs=[]
for o in copies:
 n=len(vs);vs.extend(tuple(v.co) for v in o.data.vertices);fs.extend(tuple(n+i for i in p.vertices) for p in o.data.polygons)
me=bpy.data.meshes.new('Four-view clipped source locks');me.from_pydata(vs,[],fs);me.update()
old.data=me;me.materials.append(target_material)
for p in me.polygons:p.use_smooth=False
col.hide_render=True;col.hide_viewport=True
bm=bmesh.new();bm.from_mesh(me)
audit={'vertices':len(bm.verts),'triangles':sum(len(f.verts)-2 for f in bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),
 'original_frames_unchanged':all(digest(o)==refhash[o.name] for o in refs),'body_unchanged':digest(body)==bodyhash,'parts':records,'exact_four_view_polygon_match':False}
bm.free();assert audit['original_frames_unchanged'] and audit['body_unchanged']
(OUT/'four-view-clipped-hair-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
old['construction']='Source polygon locks intersected with all four unchanged projection constraints; body remains a separate mesh.'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'survivor-body-hair-clipped-work.blend'))
print('CLIPPED_HAIR',json.dumps(audit),flush=True)
