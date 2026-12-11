"""Unwarped pixel guides and a closed, source-cell human shell.

Run in a NEW Blender scene. Does not modify any existing character object.
"""
import bpy, bmesh, numpy as np, ast, math, json, hashlib, shutil
from pathlib import Path
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

ROOT=Path(r'F:/Git Repository/Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ReferenceHuman20261211'
OUT.mkdir(parents=True,exist_ok=True)
SOURCE=Path(r'C:/Users/kys10/AppData/Local/Temp/codex-clipboard-d25b3367-dd03-4b78-8d6b-cfd02b06456e.png')
shutil.copyfile(SOURCE,OUT/'original-turnaround.png')
S=bpy.data.scenes.new('REFERENCE HUMAN | Four View Construction')
bpy.context.window.scene=S
S.unit_settings.system='METRIC'
SCALE=550.;FLOOR=987.
VIEWS=[('Front',15,535,273,(0,-.8,0)),('Left',540,730,624,(-.8,0,0)),
       ('Back',740,1245,995,(0,.8,0)),('Right',1248,1430,1327,(.8,0,0))]

def collection(name):
    c=bpy.data.collections.new(name);S.collection.children.link(c);return c
guides=collection('01 | ORIGINAL planar stroke meshes - immutable')
images=collection('02 | ORIGINAL image planes - toggle for reference')
cellscol=collection('03 | ORIGINAL polygon cell frames')
bodycol=collection('04 | CENTRAL closed human mesh')
studio=collection('05 | FOUR orthographic comparison cameras')

def mesh(name,vs,fs,col,es=()):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,es,fs);me.update()
    ob=bpy.data.objects.new(name,me);col.objects.link(ob);return ob

def mat(name,color):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    n=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    n.inputs['Base Color'].default_value=(*color,1);n.inputs['Roughness'].default_value=.8
    return m
clay=mat('Neutral human clay',(.52,.61,.68))
im=bpy.data.images.load(str(OUT/'original-turnaround.png'),check_existing=True);im.pack()
w,h=im.size
rgba=np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1]
gray=rgba[:,:,:3].mean(2)
# Load pure geometry helpers, without executing old build scripts.
for filename,names in [('build_medic_fourview.py',['dilate','erode','fill_holes','skeleton']),
                       ('trace_turnaround_cells.py',['hull']),
                       ('assemble_traced_five.py',['graph','rdp','complete_graph'])]:
    tree=ast.parse((ROOT/'Tools/Characters'/filename).read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name in names:
            exec(compile(ast.Module(body=[node],type_ignores=[]),filename,'exec'))

def main_component(m):
    todo_mask=m.copy();best=[]
    for y,x in zip(*np.where(m)):
        if not todo_mask[y,x]:continue
        todo=[(y,x)];todo_mask[y,x]=False;group=[]
        while todo:
            yy,xx=todo.pop();group.append((yy,xx))
            for dy,dx in ((0,1),(0,-1),(1,0),(-1,0)):
                ny,nx=yy+dy,xx+dx
                if 0<=ny<m.shape[0] and 0<=nx<m.shape[1] and todo_mask[ny,nx]:
                    todo_mask[ny,nx]=False;todo.append((ny,nx))
        if len(group)>len(best):best=group
    out=np.zeros_like(m)
    if best:
        yy,xx=zip(*best);out[yy,xx]=True
    return out

def co(name,x,y,cx):
    u=(x-cx)/SCALE;z=(FLOOR-y)/SCALE
    return {'Front':(u,0,z),'Left':(0,u,z),'Back':(-u,0,z),'Right':(0,-u,z)}[name]

masks={};graphs={};records={}
for name,x0,x1,cx,loc in VIEWS:
    raw=(rgba[:,:,3]>.5)&(gray>.20)
    local=fill_holes(erode(dilate(raw[:1000,x0:x1],2),2))
    local=main_component(local)
    mask=np.zeros((1024,1536),dtype=bool);mask[:1000,x0:x1]=local;masks[name]=mask
    # One-pixel centreline of the original drawn strokes, at original pixel coordinates.
    ink=skeleton((gray[:1000,x0:x1]<.70)&(rgba[:1000,x0:x1,3]>.5)&dilate(local,2))
    pts=np.argwhere(ink);ids={tuple(p):i for i,p in enumerate(pts)};edges=[]
    for i,(y,x) in enumerate(pts):
        for dy,dx in ((0,1),(1,0),(1,1),(1,-1)):
            j=ids.get((y+dy,x+dx))
            if j is not None and not(dy and dx and ((y,x+dx) in ids or (y+dy,x) in ids)):edges.append((i,j))
    ob=mesh('Human.'+name+'.OriginalStrokeFrame',[co(name,x+x0,y,cx) for y,x in pts],[],guides,edges)
    ob.location=loc;ob.hide_render=True;ob.show_in_front=True;ob.hide_select=True
    ob['source_sha256']=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    ob['pixel_origin']=[cx,FLOOR];ob['pixels_per_metre']=SCALE
    ob['unwarped_reference']=True
    ob.lock_location=(True,)*3;ob.lock_rotation=(True,)*3;ob.lock_scale=(True,)*3
    # Native PNG image plane retains every curved line exactly, without vector approximation.
    pix=[(x0,1000),(x1,1000),(x1,0),(x0,0)]
    ip=mesh('Human.'+name+'.OriginalImage',[co(name,x,y,cx) for x,y in pix],[(0,1,2,3)],images)
    ip.location=loc;ip.hide_render=True;ip.hide_select=True
    uv=ip.data.uv_layers.new(name='Unchanged original pixels')
    for l,(x,y) in zip(ip.data.loops,pix):uv.data[l.index].uv=(x/w,1-y/h)
    m=bpy.data.materials.new(name+' unmodified reference');m.use_nodes=True
    nt=m.node_tree;nt.nodes.clear();tex=nt.nodes.new('ShaderNodeTexImage');tex.image=im
    em=nt.nodes.new('ShaderNodeEmission');out=nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(tex.outputs['Color'],em.inputs[0]);nt.links.new(em.outputs[0],out.inputs[0]);ip.data.materials.append(m)
    # Recover the polygon cells delimited by original ink.
    white=(gray[:1000,x0:x1]>.86)&(rgba[:1000,x0:x1,3]>.5)&local
    todo_mask=white.copy();cells=[]
    for y,x in zip(*np.where(white)):
        if not todo_mask[y,x]:continue
        todo=[(y,x)];todo_mask[y,x]=False;edge=[];count=0
        while todo:
            yy,xx=todo.pop();count+=1;boundary=False
            for dy,dx in ((0,1),(0,-1),(1,0),(-1,0)):
                ny,nx=yy+dy,xx+dx
                if not(0<=ny<1000 and 0<=nx<x1-x0):boundary=True;continue
                if todo_mask[ny,nx]:todo_mask[ny,nx]=False;todo.append((ny,nx))
                elif not white[ny,nx]:boundary=True
            if boundary:edge.append((xx+x0,yy))
        if 12<count<8000:
            p=hull(edge)
            if len(p)>2:cells.append({'corners':p,'area_px':count})
    pp,ff=graph(cells);pp,ff=complete_graph(pp,ff,mask,x0,x1,0)
    graphs[name]=(pp,ff)
    cp=mesh('Human.'+name+'.SourcePolygonCells',[co(name,x,y,cx) for x,y in pp],ff,cellscol)
    cp.location=loc;cp.display_type='WIRE';cp.show_in_front=True;cp.hide_render=True;cp.hide_select=True
    cp['construction']='Original pixel cell corners; border completion only. Reference is not fitted to body.'
    records[name]={'stroke_edges':len(edges),'source_cells':len(cells),'planar_faces':len(ff)}
    print('GUIDE',name,records[name],flush=True)
images.hide_viewport=True;images.hide_render=True
guides.hide_viewport=True;guides.hide_render=True
cellscol.hide_viewport=True;cellscol.hide_render=True

def spans(name,py):
    row=masks[name][max(0,min(1023,int(round(py))))]
    xs=np.flatnonzero(row)
    return [(float(g[0]),float(g[-1])) for g in np.split(xs,np.where(np.diff(xs)>2)[0]+1) if len(g)>2]

def depth(py):
    a=spans('Left',py);b=spans('Right',py)
    if not a or not b:return -20.,20.
    la,lb=max(a,key=lambda p:p[1]-p[0]);ra,rb=max(b,key=lambda p:p[1]-p[0])
    return ((la-624+1327-rb)/2,(lb-624+1327-ra)/2)

pp,ff=graphs['Front'];edgecounts={}
for f in ff:
    for a,b in zip(f,f[1:]+f[:1]):
        k=tuple(sorted((a,b)));edgecounts[k]=edgecounts.get(k,0)+1
boundary={v for e,c in edgecounts.items() if c==1 for v in e}
front=[];back=[]
for i,(px,py) in enumerate(pp):
    groups=spans('Front',py)
    if not groups:groups=spans('Front',py-2) or [(px-3,px+3)]
    lo,hi=min(groups,key=lambda ab:max(ab[0]-px,px-ab[1],0))
    cx=(lo+hi)/2;rx=max((hi-lo)/2,1)
    t=np.clip((px-cx)/rx,-1,1)
    yf,yb=depth(py)
    cy=(yf+yb)/2;ry=(yb-yf)/2
    limb=(py>225 and abs(cx-273)>92 and py<570)
    if limb:
        # Side views overlap the two arms with torso: use independent measured limb sections.
        cy=float(np.interp(py,[225,290,350,400,455,485,530,565],[8,12,17,16,12,5,0,-1]))
        ry=min(rx*.86,float(np.interp(py,[225,350,455,485,565],[33,26,17,14,7])))
    if py>500 and py<575 and abs(cx-273)>165:ry=min(ry,rx*.9)
    if 78<py<140 and abs(px-273)>44:
        cy=2;ry=min(ry,7) # ears remain attached and anatomically thin
    d=ry*math.sqrt(max(0,1-t*t))
    if i in boundary:d=0
    # Keep contour seam smooth: centre follows the same anatomical centre section.
    front.append(((px-273)/SCALE,(cy-d)/SCALE,(FLOOR-py)/SCALE))
    back.append(((px-273)/SCALE,(cy+d)/SCALE,(FLOOR-py)/SCALE))
n=len(pp);fs=[list(f) for f in ff]+[[i+n for i in reversed(f)] for f in ff]
for (a,b),c in edgecounts.items():
    if c==1:fs.append([a,b,b+n,a+n])
body=mesh('REFERENCE_HUMAN.Central_SourceCell_Mesh',front+back,fs,bodycol)
body.data.materials.append(clay)
bm=bmesh.new();bm.from_mesh(body.data)
bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.00001)
bad=[f for f in bm.faces if f.calc_area()<1e-12]
if bad:bmesh.ops.delete(bm,geom=bad,context='FACES_ONLY')
bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.000001)
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
bm.to_mesh(body.data);bm.free()
body.show_wire=True;body.show_all_edges=True
body['reference']='original-turnaround.png (packed, unmodified)'
body['method']='Original front polygon cell graph lifted to independently bounded side depth; closed contour seam.'
body['source_conflict']='Front/rear A pose; side arms lowered. Independent drawn grids are not a consistent single topology.'

def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
for name,loc in [('Front',(0,-5,.88)),('Back',(0,5,.88)),('Left',(-5,0,.88)),('Right',(5,0,.88)),('Perspective',(3,-5,2.4))]:
    cd=bpy.data.cameras.new('Human.Compare.'+name);cd.type='ORTHO';cd.ortho_scale=1.87
    cam=bpy.data.objects.new(cd.name,cd);studio.objects.link(cam);cam.location=loc;aim(cam,(0,0,.88))
S.camera=bpy.data.objects['Human.Compare.Perspective']
S.world=bpy.data.worlds.new('Human neutral studio');S.world.color=(.18,.18,.18)
try:S.render.engine='BLENDER_WORKBENCH'
except TypeError:pass
S.display.shading.light='STUDIO';S.display.shading.color_type='MATERIAL'
S.display.shading.show_shadows=True;S.display.shading.show_cavity=True
S.render.film_transparent=True;S.render.resolution_x=600;S.render.resolution_y=1024
S.render.resolution_percentage=100;S.render.image_settings.file_format='PNG'
S.view_settings.view_transform='Standard'
for o in S.objects:o.select_set(False)
body.select_set(True);bpy.context.view_layer.objects.active=body
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
        sp.region_3d.view_location=(0,0,.88);sp.region_3d.view_distance=3.0
        sp.region_3d.view_rotation=Vector((3,-6,1.3)).to_track_quat('Z','Y');sp.region_3d.view_perspective='ORTHO'
        sp.overlay.show_extras=False
np.savez_compressed(str(OUT/'source_masks.npz'),**masks)
(OUT/'source_graphs.json').write_text(json.dumps({k:{'points':p,'faces':f} for k,(p,f) in graphs.items()}),encoding='utf-8')
bm=bmesh.new();bm.from_mesh(body.data)
audit={'vertices':len(bm.verts),'faces':len(bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),'boundary_edges':sum(e.is_boundary for e in bm.edges),'guides':records}
bm.free();(OUT/'audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'reference-human-fourview.blend'))
print('SAVED',json.dumps(audit),flush=True)
