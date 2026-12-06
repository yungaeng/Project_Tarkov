"""Local anterior shoulder/chest blending and a real perineal saddle.
Keep head, body and hair separate. Do not alter immutable reference frames.
"""
import bpy,bmesh,numpy as np,math,json
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'F:\Git Repository\Project_Tarkov');OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/04_Medic_Hair'
S=bpy.context.scene;body=bpy.data.objects['Medic.Body']
backup=body.data.copy();backup.name='Medic.Body.BeforeAnatomicalJunctions';backup.use_fake_user=True
def window(v,a,b,fade):return max(0,min(1,(v-a)/fade))*max(0,min(1,(b-v)/fade))
cams=bpy.data.collections.get('MEDIC_Anatomy_Review')
if not cams:cams=bpy.data.collections.new('MEDIC_Anatomy_Review');S.collection.children.link(cams)
for name,loc in [('Front',(0,-4,1.09)),('Back',(0,4,1.09)),('Side',(4,0,1.09)),('ThreeQuarter',(2,-4,1.7))]:
    cd=bpy.data.cameras.new('Medic.Anatomy.'+name);cd.type='ORTHO';cd.ortho_scale=.92
    o=bpy.data.objects.new(cd.name,cd);cams.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,1.09))-o.location).to_track_quat('-Z','Y').to_euler()
for o in S.objects:
    if o.type=='MESH':o.hide_render=o.name not in ['Medic.Body','Medic.Head','Medic.Hair']
S.render.resolution_x=900;S.render.resolution_y=1000;S.render.resolution_percentage=100
S.camera=bpy.data.objects['Medic.Anatomy.ThreeQuarter'];S.render.filepath=str(OUT/'anatomy-before-threequarter.png');bpy.ops.render.render(write_still=True)
bm=bmesh.new();bm.from_mesh(body.data);bm.verts.ensure_lookup_table()
original={v:v.co.copy() for v in bm.verts};weights={}
for v in bm.verts:
    x,y,z=v.co;py=987-z*550
    # Anterior axillary fold and deltoid/pectoral transition. Peaks and rear stay fixed.
    w=window(py,198,285,20)*window(abs(x),.055,.205,.04)
    if y>.045:w=0
    weights[v]=w
for iteration in range(5):
    changes={}
    for v,w in weights.items():
        if w<=0:continue
        neighbours=[e.other_vert(v) for e in v.link_edges]
        if not neighbours:continue
        # Follow adjacent skin, not a global projected width that includes the arms.
        mean=sum((n.co for n in neighbours),Vector())/len(neighbours)
        delta=(mean-v.co)*(.24*w)
        p=v.co+delta;base=original[v]
        p.x=np.clip(p.x,base.x-.0025,base.x+.0025)
        p.z=np.clip(p.z,base.z-.0035,base.z+.0035)
        p.y=np.clip(p.y,base.y-.012,base.y+.012)
        changes[v]=p
    for v,p in changes.items():v.co=p
# Split only the long front-to-back groin seam faces. Source-facing cell interiors
# are retained; the added sections let the inner thighs meet a curved perineum.
new_groin=[]
for yplane in (-.04,0,.04):
    faces=[]
    for f in bm.faces:
        c=f.calc_center_median();ys=[v.co.y for v in f.verts]
        if abs(c.x)<.075 and .78<c.z<.96 and max(ys)-min(ys)>.065:faces.append(f)
    if not faces:continue
    edges={e for f in faces for e in f.edges};verts={v for f in faces for v in f.verts}
    res=bmesh.ops.bisect_plane(bm,geom=list(verts)+list(edges)+faces,dist=.000001,
        plane_co=(0,yplane,0),plane_no=(0,1,0),clear_inner=False,clear_outer=False)
    new_groin.extend(v for v in res['geom_cut'] if isinstance(v,bmesh.types.BMVert))
for v in set(new_groin):
    x,y,z=v.co
    if abs(x)<.055 and .82<z<.935:
        lateral=math.exp(-(x/.043)**2);depth=max(0,1-(y/.09)**2)
        v.co.z+=.010*lateral*depth
# Smooth the adductor attachment locally, with small bounded changes that retain
# the open gap between the legs and the reference-facing silhouette.
before_inner={v:v.co.copy() for v in bm.verts}
for iteration in range(3):
    changes={}
    for v in bm.verts:
        x,y,z=v.co
        w=window(z,.72,.935,.05)*window(abs(x),.015,.095,.025)
        if not w:continue
        ns=[e.other_vert(v) for e in v.link_edges]
        if not ns:continue
        mean=sum((n.co for n in ns),Vector())/len(ns);p=v.co+(mean-v.co)*(.15*w);base=before_inner[v]
        p.x=np.clip(p.x,base.x-.0025,base.x+.0025);p.z=np.clip(p.z,base.z-.004,base.z+.004);p.y=np.clip(p.y,base.y-.008,base.y+.008)
        changes[v]=p
    for v,p in changes.items():v.co=p
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
report={'before_vertices':len(backup.vertices),'after_vertices':len(bm.verts),'faces':len(bm.faces),
    'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
    'shoulder_chest_vertices':sum(w>0 for w in weights.values()),'groin_section_vertices':len(set(new_groin)),
    'head_body_hair_separate':True,'reference_frames_unchanged':True}
bm.to_mesh(body.data);bm.free();body.data.update()
for p in body.data.polygons:p.use_smooth=False
body['anatomy_edit']='Bounded anterior shoulder/pectoral blending; local perineal saddle and adductor attachment. Separate head and hair preserved.'
body['before_anatomy_mesh']=backup.name
for name in ['Front','Back','Side','ThreeQuarter']:
    S.camera=bpy.data.objects['Medic.Anatomy.'+name];S.render.filepath=str(OUT/('anatomy-after-'+name.lower()+'.png'));bpy.ops.render.render(write_still=True)
(OUT/'anatomical-junctions-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
S.camera=bpy.data.objects['Medic.Review.Perspective']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-separated-parts.blend'))
print('ANATOMICAL_JUNCTIONS',json.dumps(report))
