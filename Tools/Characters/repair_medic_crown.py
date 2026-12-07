"""Rebuild only the overlapping upper crown; preserve lower bob and all other parts."""
import bpy,bmesh,hashlib,json,math,shutil,struct,sys,traceback,statistics
from collections import Counter
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/MedicRigged'
AUDIT=ROOT/'.build/hideout-camera-crown-20261207'
DEST=ROOT/'Assets/Models/Player/CombatMedic'
sys.path.insert(0,str(Path(__file__).parent))
from audit_six_head_runtime import load_mesh

def digest(records):return hashlib.sha256(b''.join(struct.pack('<8f4I4fI',*v) for v in records)).hexdigest()
def point(v):return Vector((v[0]*.01,-v[2]*.01,v[1]*.01))

def run():
    AUDIT.mkdir(parents=True,exist_ok=True);backup=AUDIT/'before-character.mesh'
    if not backup.exists():shutil.copy2(DEST/'character.mesh',backup)
    joints,vs,ix=load_mesh(backup);assert list(ix)==list(range(len(vs)))
    m=json.loads((OUT/'runtime-manifest.json').read_text(encoding='utf-8'))
    start=sum(o['triangles'] for o in m['objects'] if o['source'] in ('Medic.Body','Medic.Head'))*3
    # Baseline count comes from the untouched source export, not a prior repair.
    oldlength=5930*3
    before=vs[:start]+vs[start+oldlength:]
    hair=bpy.data.objects['CombatMedic.Hair'];oldcoords=[v.co.copy() for v in hair.data.vertices]
    assert len(oldcoords)==2969,'Run only on the preserved medic-underwear-fixed.blend source'
    cut=1.685;center=Vector((0,.015,cut))
    points=[point(v) for v in vs[start:start+oldlength]]
    tree=BVHTree.FromPolygons(points,[tuple(range(i,i+3)) for i in range(0,len(points),3)],all_triangles=True)
    segments=24;rings=6;bottom=[];radii=[]
    for i in range(segments):
        phi=math.tau*i/segments;d=Vector((math.cos(phi),math.sin(phi),0))
        hit,_,_,_=tree.ray_cast(center+d*.5,-d,1.)
        r=(hit-center).length if hit else .105
        radii.append(r)
    # A ray through a folded strand can hit an inner lining. Reject those
    # isolated dips so the repaired crown cannot acquire a new radial notch.
    filtered=[statistics.median(radii[(i+j)%segments] for j in range(-2,3)) for i in range(segments)]
    for i in range(segments):
        phi=math.tau*i/segments;d=Vector((math.cos(phi),math.sin(phi),0))
        r=(filtered[(i-1)%segments]+2*filtered[i]+filtered[(i+1)%segments])*.25*1.01
        bottom.append(center+d*r)
    bm=bmesh.new();bm.from_mesh(hair.data)
    bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=1e-7,plane_co=center,plane_no=Vector((0,0,1)),clear_outer=True,clear_inner=False)
    boundary=[e for e in bm.edges if e.is_boundary]
    if boundary:
        filled=bmesh.ops.holes_fill(bm,edges=boundary,sides=0)
        for f in filled['faces']:
            f.normal_update()
            if f.normal.z<0:f.normal_flip()
    # Fill the upper envelope with one continuous closed low-poly crown. A 2mm
    # overlap at the base buries the seam beneath the untouched lower hair.
    peak=1.769;zc=1.65;theta=math.acos((cut-zc)/(peak-zc));deform=bm.verts.layers.deform.verify()
    head_group=hair.vertex_groups.get('Head') or hair.vertex_groups.new(name='Head')
    cap=[]
    def vertex(p):
        v=bm.verts.new(p);v[deform][head_group.index]=1.;cap.append(v);return v
    top=vertex(Vector((center.x,center.y,peak)))
    grid=[]
    for r in range(1,rings+1):
        angle=theta*r/rings;ratio=math.sin(angle)/math.sin(theta)
        z=zc+(peak-zc)*math.cos(angle)
        if r==rings:z-=.003
        ring=[]
        for p in bottom:ring.append(vertex(Vector((center.x+(p.x-center.x)*ratio,center.y+(p.y-center.y)*ratio,z))))
        grid.append(ring)
    capfaces=[]
    for i in range(segments):capfaces.append(bm.faces.new([top,grid[0][i],grid[0][(i+1)%segments]]))
    for a,b in zip(grid,grid[1:]):
        for i in range(segments):
            k=(i+1)%segments;capfaces.append(bm.faces.new([a[i],b[i],b[k],a[k]]))
    underside=vertex(Vector((center.x,center.y,cut-.003)))
    for i in range(segments):capfaces.append(bm.faces.new([underside,grid[-1][(i+1)%segments],grid[-1][i]]))
    bmesh.ops.recalc_face_normals(bm,faces=capfaces)
    boundary=sum(e.is_boundary for e in bm.edges);nonmanifold=sum(not e.is_manifold for e in bm.edges)
    assert boundary==nonmanifold==0,(boundary,nonmanifold)
    bm.to_mesh(hair.data);bm.free();hair.data.update();hair.data.calc_loop_triangles()
    aftercoords={tuple(round(x,7) for x in v.co) for v in hair.data.vertices}
    protected=[p for p in oldcoords if p.z<cut-1e-6]
    assert all(tuple(round(x,7) for x in p) in aftercoords for p in protected)
    uv=vs[start][6:8];names=[j['name'] for j in joints];newhair=[]
    for tri in hair.data.loop_triangles:
        a,b,c=[hair.data.vertices[i].co for i in tri.vertices];n=(b-a).cross(c-a)
        if n.length<1e-10:continue
        n.normalize()
        for i in tri.vertices:
            v=hair.data.vertices[i];p=v.co
            w=sorted(((names.index(hair.vertex_groups[g.group].name),g.weight) for g in v.groups if g.weight>1e-8 and hair.vertex_groups[g.group].name in names),key=lambda x:-x[1])[:4]
            if not w:w=[(names.index('Head'),1.)]
            total=sum(x for _,x in w);js=[j for j,_ in w]+[0]*(4-len(w));ws=[x/total for _,x in w]+[0.]*(4-len(w))
            newhair.append([p.x*100,p.z*100,-p.y*100,n.x,n.z,-n.y,*uv,*js,*ws,0])
    records=list(vs[:start])+newhair+list(vs[start+oldlength:])
    assert digest(records[:start]+records[start+len(newhair):])==digest(before)
    payload=bytearray(b'TKCHAR08'+struct.pack('<III',len(joints),len(records),len(records)))
    for j in joints:
        raw=j['name'].encode();payload+=struct.pack('<I',len(raw))+raw+struct.pack('<3fi',*j['pos'],j['parent'])
    for v in records:payload+=struct.pack('<8f4I4fI',*v)
    payload+=struct.pack('<'+'I'*len(records),*range(len(records)))
    staged=AUDIT/'character.mesh';staged.write_bytes(payload);load_mesh(staged)
    (DEST/'character.mesh').write_bytes(payload);(OUT/'character.mesh').write_bytes(payload)
    report={'repair':'Upper crown only: remove overlapping/inverted thin shells above 1.685m and close with one fitted envelope','lower_hair_vertices_preserved':len(protected),'hair_vertices_before':len(oldcoords),'hair_vertices_after':len(hair.data.vertices),'hair_triangles_after':len(newhair)//3,'head_body_underwear_equipment_and_joints_preserved':True,'non_hair_runtime_records_sha256':digest(before),'boundary_edges':boundary,'nonmanifold_edges':nonmanifold,'sha256':hashlib.sha256(payload).hexdigest(),'native':'medic-crown-fixed.blend'}
    m['sha256']=report['sha256'];m['triangles']=len(records)//3;m['crown_repair']=report;m['current_native']='medic-crown-fixed.blend'
    m['garment_triangles']={str(tag):count//3 for tag,count in Counter(v[16] for v in records).items()}
    for o in m['objects']:
        if o['source']=='Medic.Hair':o['triangles']=len(newhair)//3
    (OUT/'runtime-manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
    (AUDIT/'crown-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'medic-crown-fixed.blend'));print(json.dumps(report))

if __name__=='__main__':
    AUDIT.mkdir(parents=True,exist_ok=True)
    try:run();(AUDIT/'crown-status.txt').write_text('done',encoding='utf-8')
    except Exception:(AUDIT/'crown-status.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
