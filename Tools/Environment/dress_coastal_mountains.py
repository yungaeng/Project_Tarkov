"""Connected northern/eastern mountain terrain; retain the open sea horizon.

Mountain scenery stays outside the playable boundary and stitches to the fine
height grid. Urban hills retain their smooth green appearance.
"""
import bpy
import bmesh
import json
import math
import runpy
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from coastal_shore import shore_z,clip_triangle,indexed

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Environment/CoastalCity20261211'


def main():
    cb=runpy.run_path(str(ROOT/'Tools/Environment/build_coastal_city_preview.py'),run_name='mountain_dressing')
    col=bpy.data.collections['DraftCityPlan']
    colors=[('mountain_forest_soil',(.28,.32,.22)),('mountain_rock_dark',(.285,.30,.27)),('mountain_rock',(.31,.32,.29)),('mountain_rock_light',(.34,.35,.32))]
    mats=[]
    for name,color in colors:
        material=bpy.data.materials.get(name) or cb['mat'](name,color)
        material.diffuse_color=(*color,1)
        next(n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value=(*color,1)
        mats.append(material)
    def dress(ob):
        ob.data.materials.clear()
        for m in mats:ob.data.materials.append(m)
        for face in ob.data.polygons:
            height=sum(ob.data.vertices[i].co.z for i in face.vertices)/len(face.vertices)
            # Forested shoulders, weathered rock faces, restrained strata.
            rock=face.normal.z<.80 or height>43
            cx=sum(ob.data.vertices[i].co.x for i in face.vertices)/len(face.vertices)
            cz=sum(ob.data.vertices[i].co.y for i in face.vertices)/len(face.vertices)
            weather=math.sin(cx*.047+cz*.029)+.5*math.cos(cx*.101-cz*.071+height*.18)
            face.material_index=(1 if weather<-.35 else 2 if weather<.6 else 3) if rock else 0
            face.use_smooth=True
        ob['stage']='local-runtime-integrated'
    for ob in col.objects:
        if ob.name.startswith('gate_mountain'):dress(ob)
    old=col.objects.get('connected_land_mountain_range')
    if old:bpy.data.objects.remove(old,do_unlink=True)
    step=25
    definition=json.loads((OUT/'city-design.json').read_text(encoding='utf-8'))
    soil=runpy.run_path(str(ROOT/'Tools/Environment/build_coastal_foothills.py'),run_name='foothill_evaluator')['evaluator'](definition)[0] if definition.get('forestFoothills',{}).get('enabled') else None
    shore=[((x-37)*500/697-250,(z-33)*720/1009-360) for x,z in definition['shorelinePixels']]
    shore=[(x,shore_z(x,shore)) for x in range(-1800,-250,5)]+shore+[(x,shore_z(x,shore)) for x in range(255,1801,5)]
    xs=sorted(set(range(-1800,1801,25))|{-250,250});zs=sorted(set(range(-2100,901,25))|{-360,360})
    nx,nz=len(xs)-1,len(zs)-1
    vertices=[]
    def smooth(a,b,x):
        t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)
    def terrain(x,z):
        dn=max(0,min(1,(-z-360)/650))
        north=math.sin(math.pi*dn)**1.3*(110+24*math.sin(x*.014)+14*math.sin(x*.035+.8)) if z<-360 else 0
        de=max(0,min(1,(x-250)/650))
        fade=max(0,min(1,(180-z)/100));fade=fade*fade*(3-2*fade)
        east=math.sin(math.pi*de)**1.3*(105+22*math.sin(z*.015)+12*math.sin(z*.039+1.2))*fade if x>250 else 0
        dw=max(0,min(1,(-x-250)/650))
        westFade=max(0,min(1,(-20-z)/120));westFade=westFade*westFade*(3-2*westFade)
        west=math.sin(math.pi*dw)**1.3*(95+20*math.sin(z*.017+.7)+11*math.sin(z*.041))*westFade if x<-250 else 0
        h=max(north,east,west)
        base=soil(x,z) if soil else 0
        coast=max(0,shore_z(x,shore)-z)
        extended=(max(16,base)+h*(1+.055*math.sin(x*.071+z*.043)*math.sin(z*.061)))*smooth(0,100,coast)
        distance=max(abs(x)-250,-360-z,z-360,0)
        blend=smooth(0,60,distance);value=base*(1-blend)+extended*blend
        edge=max(abs(x)/1800,max(0,-z)/2100)
        return -.25+(value+.25)*(1-smooth(.80,1,edge))
    for z in zs:
        for x in xs:vertices.append((x,terrain(x,z),z))
    triangles=[]
    for iz in range(nz):
        for ix in range(nx):
            x=(xs[ix]+xs[ix+1])/2;z=(zs[iz]+zs[iz+1])/2
            # Never cover the playable city or the southern/western sea.
            if -250<x<250 and -360<z<360:continue
            a=iz*(nx+1)+ix;b=a+1;c=a+nx+1;d=c+1
            outline=[vertices[i] for i in [a,c,d,b]];boundary=[];stitched=False
            for p,q in zip(outline,outline[1:]+outline[:1]):
                on_x=abs(p[0])==250 and p[0]==q[0] and -360<=p[2]<=360 and -360<=q[2]<=360
                on_z=abs(p[2])==360 and p[2]==q[2] and -250<=p[0]<=250 and -250<=q[0]<=250
                count=max(1,round(math.hypot(q[0]-p[0],q[2]-p[2])/2.5)) if on_x or on_z else 1
                stitched=stitched or count>1
                for k in range(count):
                    t=k/count;px=p[0]+(q[0]-p[0])*t;pz=p[2]+(q[2]-p[2])*t
                    boundary.append((px,terrain(px,pz),pz) if count>1 else p)
            if stitched:
                center=(x,terrain(x,z),z)
                for p,q in zip(boundary,boundary[1:]+boundary[:1]):triangles.extend(clip_triangle((center,p,q),shore))
            else:
                for tri in [(a,c,b),(b,c,d)]:triangles.extend(clip_triangle(tuple(vertices[i] for i in tri),shore))
    for a,b in zip(shore,shore[1:]):
        if -250<(a[0]+b[0])/2<250:continue
        triangles.extend([((a[0],0,a[1]),(b[0],0,b[1]),(b[0],-.6,b[1])),((a[0],0,a[1]),(b[0],-.6,b[1]),(a[0],-.6,a[1]))])
    vertices,faces=indexed(triangles)
    ob=cb['mesh']('connected_land_mountain_range',vertices,faces,None,col,'terrain')
    bm=bmesh.new();bm.from_mesh(ob.data)
    if sum(f.normal.z for f in bm.faces)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bm.to_mesh(ob.data);bm.free();ob.data.update();dress(ob)
    data=json.loads((OUT/'city-design.json').read_text(encoding='utf-8'))
    data['landscapeMountains']=dict(kind='connected terrain ridges',directions=['north','east','northwest'],reference='images/user-map.png green outer mountain region',playableCollisionChanged=False,seaHorizonPreserved=True,maximumHeightMeters=round(max(v[1] for v in vertices),2),triangles=len(faces),gateSurface='two checkpoint mountain masses removed' if not data.get('mountainGateHills') else 'forested rock shoulders',urbanHills='smooth green, unchanged')
    (OUT/'city-design.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'coastal-city-source.blend'),copy=True)
    print(json.dumps(data['landscapeMountains'],ensure_ascii=False))


if __name__=='__main__':main()
