"""Extract source-coordinate planar surfaces before any depth reconstruction.

The alpha outline is a hard CDT constraint. White polygon-cell corners and edges
retain the drawing's internal topology. No primitive or guessed lock centreline.
"""
import bpy,numpy as np,math,json
from pathlib import Path
from collections import deque
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
ROOT=Path(r'F:\Git Repository\Project_Tarkov')
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/02_Trainer_Hair/DesignTrace'
OUT.mkdir(parents=True,exist_ok=True)
im=next(i for i in bpy.data.images if i.name=='02_trainer_hair_v2.png')
P=np.array(im.pixels[:],dtype=np.float32).reshape(724,2172,4)[::-1]
text=(ROOT/'Tools/Characters/trace_turnaround_cells.py').read_text(encoding='utf-8')
scope={'math':math};exec(text[text.index('def hull('):text.index("files=['01_engineer")],scope)
hull=scope['hull']

def rdp(p,eps=1.1):
 if len(p)<3:return p
 ar=np.array(p,dtype=float);a=ar[0];v=ar[-1]-a;den=max(float(np.linalg.norm(v)),1)
 ds=np.abs((ar[:,0]-a[0])*v[1]-(ar[:,1]-a[1])*v[0])/den
 i=int(np.argmax(ds))
 return rdp(p[:i+1],eps)[:-1]+rdp(p[i:],eps) if ds[i]>eps else [p[0],p[-1]]

def boundary_loops(mask):
 padded=np.pad(mask,1);edges={}
 for dy,dx in [(-1,0),(0,1),(1,0),(0,-1)]:
  neighbor=padded[1+dy:1+dy+mask.shape[0],1+dx:1+dx+mask.shape[1]]
  yy,xx=np.where(mask&~neighbor)
  for y,x in zip(yy.tolist(),xx.tolist()):
   if dy==-1:a,b=(x,y),(x+1,y)
   elif dx==1:a,b=(x+1,y),(x+1,y+1)
   elif dy==1:a,b=(x+1,y+1),(x,y+1)
   else:a,b=(x,y+1),(x,y)
   edges.setdefault(a,[]).append(b)
 loops=[]
 while edges:
  start=next(iter(edges));p=start;loop=[]
  for _ in range(50000):
   if p not in edges:break
   loop.append(p);q=edges[p].pop()
   if not edges[p]:del edges[p]
   p=q
   if p==start:break
  if len(loop)>18:
   mid=len(loop)//2;simple=rdp(loop[:mid+1])[:-1]+rdp(loop[mid:]+[loop[0]])[:-1]
   if len(simple)>=3:loops.append(simple)
 return loops

VIEWS=[('Front',40,510,300),('Left',530,1110,760),('Back',1140,1570,1358),('Right',1600,2172,1940)]
report={}
for name,x0,x1,cx in VIEWS:
 raw=P[15:715,x0:x1];alpha=raw[:,:,3]>.5
 white=alpha&(raw[:,:,:3].mean(axis=2)>.80)
 work=white.copy();hh,ww=work.shape;cells=[]
 for yy in range(hh):
  for xx in range(ww):
   if not work[yy,xx]:continue
   q=deque([(xx,yy)]);work[yy,xx]=False;edge=[];count=0
   while q:
    x,y=q.popleft();count+=1;onedge=False
    for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
     nx,ny=x+dx,y+dy
     if nx<0 or nx>=ww or ny<0 or ny>=hh:onedge=True;continue
     if work[ny,nx]:work[ny,nx]=False;q.append((nx,ny))
     elif not white[ny,nx]:onedge=True
    if onedge:edge.append((x,y))
   if 18<count<25000:
    poly=hull(edge)
    if len(poly)>2:cells.append(poly)
 pp=[];ff=[];buckets={}
 def index(p,merge=True):
  x,y=p;bx,by=int(x//4),int(y//4)
  if merge:
   best=None;dist=3.0
   for dx in [-1,0,1]:
    for dy in [-1,0,1]:
     for k in buckets.get((bx+dx,by+dy),[]):
      d=math.dist(pp[k],p)
      if d<dist:best=k;dist=d
   if best is not None:return best
  k=len(pp);pp.append([float(x),float(y)]);buckets.setdefault((bx,by),[]).append(k);return k
 for poly in cells:
  f=list(dict.fromkeys(index(p) for p in poly))
  if len(f)>2:ff.append(f)
 constraints=[];loops=boundary_loops(alpha)
 for loop in loops:
  ids=[index(p,False) for p in loop]
  constraints.extend((a,b) for a,b in zip(ids,ids[1:]+ids[:1]))
 result=delaunay_2d_cdt([Vector(p) for p in pp],constraints,ff,0,.65,False)
 op=np.array([v[:] for v in result[0]])
 faces=[]
 for f in result[2]:
  ar=op[list(f)];c=ar.mean(axis=0);x,y=np.floor(c).astype(int)
  if 0<=x<ww and 0<=y<hh and alpha[y,x]:faces.append(list(f))
 # Drop unused points; the remaining boundary is the original alpha constraint.
 used=sorted(set(v for f in faces for v in f));remap={v:i for i,v in enumerate(used)}
 points=[[float(op[v,0]+x0),float(op[v,1]+15)] for v in used]
 faces=[[remap[i] for i in f] for f in faces]
 data={'view':name,'source_crop':[x0,15,x1,715],'origin':[cx,2400],
       'pixel_scale':1250,'vertices_source_pixels':points,'faces':faces,
       'original_white_cells':len(cells),'outline_loops':len(loops),
       'outline_simplification_px':1.1,'cdt_epsilon_px':.65}
 (OUT/(name.lower()+'-surface.json')).write_text(json.dumps(data),encoding='utf-8')
 report[name]={'points':len(points),'triangles':len(faces),'drawn_cells':len(cells),'outline_loops':len(loops)}
 print('SOURCE_SURFACE',name,report[name],flush=True)
(OUT/'trace-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
