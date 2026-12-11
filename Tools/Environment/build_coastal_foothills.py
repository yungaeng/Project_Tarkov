"""Raise the green forest from the city edge; export a shared triangulated soil grid."""
import json
import math
import struct
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from coastal_shore import smooth_shoreline, clip_triangle, indexed

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Environment/CoastalCity20261211'


def evaluator(d):
    def world(p):return ((p[0]-37)*500/697-250,(p[1]-33)*720/1009-360)
    city=[world(p) for p in d['landPixels']];shore=[world(p) for p in d['shorelinePixels']]
    gate=next(p for p in d['checkpoints'] if p['main']);a=math.radians(gate['yaw']);c,s=math.cos(a),math.sin(a)
    def local(p,x,z):
        angle=math.radians(p['yaw']);dx,dz=x-p['position'][0],z-p['position'][2]
        return (dx*math.cos(angle)-dz*math.sin(angle),dx*math.sin(angle)+dz*math.cos(angle))
    def route(p):
        x,y,z=p;return (gate['position'][0]+x*c+z*s,gate['position'][2]-x*s+z*c)
    outside=[route(p) for p in d.get('endingRouteLocal',[])];harbour=next(p for p in d['checkpoints'] if p['id']=='CP7')
    avenue=[(gate['position'][0],gate['position'][2]),(harbour['position'][0],harbour['position'][2])]
    tents=d['tents']+d.get('checkpointIslands',[])
    roads=[([(p[0],p[2]) for p in r['points']],r['widthMeters']/2+r.get('sidewalkWidthMeters',1.5)+4) for r in d['roads']]
    def smooth(lo,hi,x):
        t=max(0,min(1,(x-lo)/(hi-lo)));return t*t*(3-2*t)
    def distance(x,z,points,closed=False):
        result=float('inf')
        for a,b in zip(points,points[1:]+([points[0]] if closed else [])):
            dx,dz=b[0]-a[0],b[1]-a[1];den=dx*dx+dz*dz
            t=max(0,min(1,((x-a[0])*dx+(z-a[1])*dz)/den)) if den else 0
            result=min(result,math.hypot(x-a[0]-t*dx,z-a[1]-t*dz))
        return result
    def inside(x,z):
        yes=False
        for a,b in zip(city,city[1:]+city[:1]):
            if (a[1]>z)!=(b[1]>z) and x<(b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0]:yes=not yes
        return yes
    def is_land(x,z):
        if x<=shore[0][0]:return z<=shore[0][1]
        if x>=shore[-1][0]:return z<=shore[-1][1]
        for a,b in zip(shore,shore[1:]):
            if a[0]<=x<=b[0]:return z<=a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0])
        return True
    natural=d.get('naturalNeighborhoodHills',[])
    plots=[]
    for b in d['buildings']+d['specialBuildings']:
        w,depth=(b['dimensionsMeters'][0],b['dimensionsMeters'][2]) if 'dimensionsMeters' in b else (24.55,16.55) if b.get('type')==2 else (22.55,18.55)
        scale=b.get('footprintScale',1);plots.append((b,w*scale/2,depth*scale/2))
    def height(x,z):
        if not is_land(x,z):return 0 if distance(x,z,shore)<4 else -.15
        in_city=inside(x,z);dist=0 if in_city else distance(x,z,city,True)
        value=16*smooth(0,75,dist)+2.5*smooth(0,22,dist)*math.sin(x*.032)*math.cos(z*.027)
        value*=smooth(10,35,distance(x,z,shore))
        hill=0
        for h in natural:
            u=(x-h['x'])/h['rx'];v=(z-h['z'])/h['rz']
            r2=(u+.10*v*v)**2+(v+.08*math.sin(u*2))**2
            if r2<1:hill=max(hill,h['height']*(1-r2)**2*(.96+.08*math.cos(x*.04+z*.05)))
        if hill>0:
            for b,hx,hz in plots:
                if abs(x-b['position'][0])>hx+hz+6 or abs(z-b['position'][2])>hx+hz+6:continue
                u,v=local(b,x,z);hill*=smooth(1,5,max(abs(u)-hx,abs(v)-hz))
        value=max(value,hill)
        for cx,cz,rx,rz,peak in d.get('mountainGateHills',[]):
            r=math.hypot((x-cx)/rx,(z-cz)/rz)
            if r<1:
                t=max(0,(r-.12)/.88);value=max(value,peak*(1 if r<.12 else .5*(1+math.cos(math.pi*t))))
        value*=smooth(14,25,distance(x,z,avenue))
        # Reserve every street and sidewalk, including interpolation vertices
        # outside its edge. Hills must never grow over the existing grid.
        for points,half_width in roads:
            value*=smooth(half_width,half_width+8,distance(x,z,points))
        if len(outside)>1:value*=smooth(8,17,distance(x,z,outside))
        for tent in tents:
            u,v=local(tent,x,z);clearance=max(abs(u)-3.6,abs(v)-6.8)
            value*=smooth(2,8,clearance)
        for spawn in d['spawns']:
            value*=smooth(8,18,math.hypot(x-spawn['position'][0],z-spawn['position'][2]))
        return max(0,value)
    return height,inside,is_land


def main():
    import bpy,bmesh
    d=json.loads((OUT/'city-design.json').read_text(encoding='utf-8'))
    shore=smooth_shoreline(d)
    if 'naturalNeighborhoodHills' not in d:
        d['naturalNeighborhoodHills']=[dict(x=(p[0]-37)*500/697-250,z=(p[1]-33)*720/1009-360,rx=p[2]*500/697*1.3,rz=p[3]*720/1009*1.3,height=h) for p,h in zip(d['hillsPixels'],[22,20])]
    height,inside,is_land=evaluator(d)
    nx,nz=201,289;step=2.5
    values=[height(-250+x*step,-360+z*step) for z in range(nz) for x in range(nx)]
    target=ROOT/'Assets/Models/CoastalCity/foothills.bin'
    target.write_bytes(b'TKSOIL02'+struct.pack('<II3f',nx,nz,-250,-360,step)+struct.pack(f'<{len(values)}f',*values))
    col=bpy.data.collections['DraftCityPlan']
    for name in ['land','sea','mountain_forest','forest_foothill_surface','coastal_seawall']:
        old=col.objects.get(name)
        if old:bpy.data.objects.remove(old,do_unlink=True)
    for old in list(col.objects):
        if old.name.startswith('hill') or old.name.startswith('gate_mountain'):bpy.data.objects.remove(old,do_unlink=True)
    grid=[(-250+x*step,values[z*nx+x],-360+z*step) for z in range(nz) for x in range(nx)]
    triangles=[]
    for z in range(nz-1):
        for x in range(nx-1):
            a=z*nx+x;b=a+1;c=a+nx;f=c+1
            for tri in [(a,c,b),(b,c,f)]:triangles.extend(clip_triangle(tuple(grid[i] for i in tri),shore))
    points,faces=indexed(triangles)
    verts=[(x,-z,y) for x,y,z in points]
    mesh=bpy.data.meshes.new('forest_foothill_surface');mesh.from_pydata(verts,[],faces);mesh.update()
    for key in ['planland','planhill','plansea','mountain_forest_soil','mountain_rock']:mesh.materials.append(bpy.data.materials[key])
    for face in mesh.polygons:
        x=sum(verts[i][0] for i in face.vertices)/3;z=-sum(verts[i][1] for i in face.vertices)/3
        y=sum(verts[i][2] for i in face.vertices)/3
        is_gate=any(((x-hx)/rx)**2+((z-hz)/rz)**2<1 for hx,hz,rx,rz,peak in d['mountainGateHills'])
        face.material_index=2 if not is_land(x,z) else (4 if y>35 or face.normal.z<.8 else 3) if is_gate else 1 if y>.04 or not inside(x,z) else 0
        face.use_smooth=True
    ob=bpy.data.objects.new('forest_foothill_surface',mesh);col.objects.link(ob);ob['role']='terrain';ob['stage']='local-runtime-integrated'
    water=bpy.data.meshes.new('sea_preview');water.from_pydata([(-250,360,-.17),(250,360,-.17),(250,-360,-.17),(-250,-360,-.17)],[],[(0,1,2,3)]);water.materials.append(bpy.data.materials['plansea'])
    ob=bpy.data.objects.new('sea',water);col.objects.link(ob);ob['role']='preview-water'
    # One continuous seawall, with shared vertices at every curve sample.
    gate=next(p for p in d['checkpoints'] if p['id']=='CP7');angle=math.radians(gate['yaw'])
    wall_vertices=[];wall_faces=[]
    for i,(x,z) in enumerate(shore):
        a=shore[max(0,i-1)];b=shore[min(len(shore)-1,i+1)];dx,dz=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dz)
        ox,oz=-dz/length*.14,dx/length*.14
        wall_vertices.extend([(x+side*ox,-(z+side*oz),y) for y in [-.4,.9] for side in [-1,1]])
    for i,(a,b) in enumerate(zip(shore,shore[1:])):
        x,z=(a[0]+b[0])/2,(a[1]+b[1])/2;dx,dz=x-gate['position'][0],z-gate['position'][2]
        u,v=dx*math.cos(angle)-dz*math.sin(angle),dx*math.sin(angle)+dz*math.cos(angle)
        if abs(u)<16 and 18<v<60:continue
        a=i*4;b=a+4
        wall_faces.extend([(a,b,b+2,a+2),(a+1,a+3,b+3,b+1),(a+2,b+2,b+3,a+3),(a,a+1,b+1,b)])
    wall=bpy.data.meshes.new('coastal_seawall');wall.from_pydata(wall_vertices,[],wall_faces);wall.materials.append(bpy.data.materials['concrete']);wall.update()
    bm=bmesh.new();bm.from_mesh(wall);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(wall);bm.free()
    ob=bpy.data.objects.new('coastal_seawall',wall);col.objects.link(ob);ob['role']='terrain'
    for road in col.objects:
        if road.type=='MESH' and road.get('role')=='road':
            top=max(v.co.z for v in road.data.vertices)
            # Sidewalk ribbons also cover the carriageway underneath it.
            # Equal heights cause asphalt/concrete depth fighting.
            level=.012 if road.name.endswith('_sidewalk') else .035 if road.name.endswith('_median') else .025
            for v in road.data.vertices:v.co.z+=level-top
    d['forestFoothills']=dict(enabled=True,startsAt='green city/forest boundary',riseMeters=16,riseDistanceMeters=75,gridStepMeters=step,sharedHeightAsset='Models/CoastalCity/foothills.bin',profile='natural asymmetric neighborhood hills with broad crests and softened residential shoulders',flatCorridors=['avenue','gate ending route','tent aprons','player spawn reserves','waterfront','building footprints'])
    (OUT/'city-design.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'coastal-city-source.blend'),copy=True)
    print('Foothills:',nx,nz,'nodes, maximum soil elevation',round(max(values),2))


if __name__=='__main__':main()
