"""Retain and display actual drawing-cell planar meshes next to the assembly."""
import bpy, numpy as np, math
from collections import deque
from pathlib import Path
from mathutils import Vector, Quaternion
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Bald'
# Reuse only the cell-hull and graph helpers; do not execute their batch builders.
scope={'math':math,'np':np}
p=ROOT/'Tools/Characters/trace_turnaround_cells.py'
text=p.read_text(encoding='utf-8');exec(text[text.index('def hull('):text.index("files=['01_engineer")],scope)
p=ROOT/'Tools/Characters/assemble_traced_five.py'
text=p.read_text(encoding='utf-8');exec(text[text.index('def graph('):text.index('def intervals(')],scope)
hull=scope['hull'];graph=scope['graph']
im=bpy.data.images.load(str(ROOT/'output/character_turnarounds/02_trainer_bald_v2.png'),check_existing=True)
a=np.array(im.pixels[:],dtype=np.float32).reshape(1024,1536,4)[::-1]
white=a[:,:,:3].mean(axis=2)>.88
records=[]
for vi,(name,x0,x1,cx) in enumerate([('Front',15,500,260),('Left',505,680,590),('Back',725,1210,967),('Right',1310,1490,1390)]):
    m=white[90:990,x0:x1].copy();hh,ww=m.shape;cells=[]
    for yy in range(hh):
        for xx in range(ww):
            if not m[yy,xx]:continue
            m[yy,xx]=False;q=deque([(xx,yy)]);edge=[];count=0
            while q:
                x,y=q.popleft();count+=1;is_edge=False
                for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
                    nx,ny=x+dx,y+dy
                    if nx<0 or nx>=ww or ny<0 or ny>=hh:is_edge=True;continue
                    if m[ny,nx]:m[ny,nx]=False;q.append((nx,ny))
                    elif not white[ny+90,nx+x0]:is_edge=True
                if is_edge:edge.append((x+x0,y+90))
            if count<18 or count>16000:continue
            poly=hull(edge)
            if len(poly)>2:cells.append({'corners':poly})
    pp,ff=graph(cells);vs=[]
    for x,y in pp:
        u=(x-cx)/500;z=(984-y)/500
        vs.append([(u,0,z),(0,u,z),(-u,0,z),(0,-u,z)][vi])
    ob=bpy.data.objects[name+'.FlatTrace'];old=ob.data
    me=bpy.data.meshes.new(name+'.DrawingCellMesh');me.from_pydata(vs,[],ff);me.update()
    me.materials.append(old.materials[0]);ob.data=me
    ob.location.x-=.90
    ob.show_wire=True;ob.show_all_edges=True
    ob['construction']='Planar polygon cells traced directly from the black topology lines of the supplied image.'
    ob['kept_visible']=True
    records.append((name,len(vs),len(ff)))
planes=bpy.data.collections['01_Four_Flat_Silhouettes'];planes.hide_viewport=False;planes.hide_render=False
base=bpy.data.objects['Trainer_Bald.ConnectedMesh'];base.location.x=1.0
for ob in bpy.context.scene.objects:ob.select_set(False)
base.select_set(True);bpy.context.view_layer.objects.active=base
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
        sp.region_3d.view_location=(0,0,.88);sp.region_3d.view_distance=4.6
        sp.region_3d.view_rotation=Quaternion((.927,.186,.075,.318)).normalized()
        sp.region_3d.view_perspective='ORTHO'
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'trainer-bald-03-visible-frames.blend'))
print('VISIBLE_PLANAR_FRAMES',records)
