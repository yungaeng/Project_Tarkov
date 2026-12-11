"""Replace pointed hill fans with broad crests and matching radial contour rings."""
import bpy
import bmesh
import json
import math
from pathlib import Path

OUT=Path(__file__).resolve().parents[2]/'Assets/ArtSource/Environment/CoastalCity20261211'
RINGS=[0,.12]+[.12+.88*i/24 for i in range(1,25)]
SEGMENTS=96


def level(r):return 1 if r<=.12 else .5*(1+math.cos(math.pi*(r-.12)/.88))


def main():
    d=json.loads((OUT/'city-design.json').read_text(encoding='utf-8'))
    col=bpy.data.collections['DraftCityPlan']
    d['hillHeightsMeters']=[28,24]
    hills=[((p[0]-37)*500/697-250,(p[1]-33)*720/1009-360,p[2]*500/697,p[3]*720/1009,d['hillHeightsMeters'][i],0) for i,p in enumerate(d['hillsPixels'])]
    hills += [(*p,-.08) for p in d['mountainGateHills']]
    objects=[o for o in col.objects if o.name.startswith('hill')]+[o for o in col.objects if o.name.startswith('gate_mountain')]
    for ob,(x,z,rx,rz,height,base) in zip(objects,hills):
        vertices=[(x,-z,height)]
        for r in RINGS[1:]:
            for i in range(SEGMENTS):
                a=math.tau*i/SEGMENTS
                vertices.append((x+rx*r*math.cos(a),-(z+rz*r*math.sin(a)),base+(height-base)*level(r)))
        faces=[]
        for i in range(SEGMENTS):faces.append((0,1+i,1+(i+1)%SEGMENTS))
        for j in range(len(RINGS)-2):
            for i in range(SEGMENTS):
                a=1+j*SEGMENTS+i;b=1+j*SEGMENTS+(i+1)%SEGMENTS;c=1+(j+1)*SEGMENTS+i;e=1+(j+1)*SEGMENTS+(i+1)%SEGMENTS
                faces.extend([(a,c,e),(a,e,b)])
        material=list(ob.data.materials)
        mesh=bpy.data.meshes.new(ob.name+'_rounded');mesh.from_pydata(vertices,[],faces);mesh.update()
        for m in material:mesh.materials.append(m)
        bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
        if sum(p.normal.z for p in mesh.polygons)<0:
            bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.reverse_faces(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
        ob.data=mesh
        for p in mesh.polygons:p.use_smooth=True
    d['hillProfile']=dict(shape='smooth broad crest and cosine slope; smooth vertex normals',radialRings=RINGS,angularSegments=SEGMENTS)
    (OUT/'city-design.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'coastal-city-source.blend'),copy=True)
    print('Rounded four terrain forms; city hills 28m/24m, both above all building variants.')


if __name__=='__main__':main()
