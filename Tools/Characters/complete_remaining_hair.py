"""Reuse the head-surface clearance repair with new constrained lock volumes.

Parameterized for engineer and merchant source sheets. Survivor's newly rebuilt
hair and its head remain unchanged in the final body construction.
"""
import bpy,bmesh,numpy as np,json,math,ast,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
ROOT=Path(r'F:/Git Repository/Project_Tarkov');NAME=CHARACTER
BASE=OUT=ROOT/'Assets/ArtSource/Characters/RemainingCharactersFinal20261211'/NAME
C=json.loads((OUT/'construction-audit.json').read_text(encoding='utf-8'))['retarget_config']
text=(ROOT/'Tools/Characters/rebuild_survivor_hair_clean.py').read_text(encoding='utf-8')
text=text[text.index("audit=json.loads"):]
text=text.replace("BASE/'survivor-fourview-work.blend'","BASE/(NAME.lower()+'-fourview-work.blend')")
text=text.replace("OUT/'survivor-fourview-work.blend'","OUT/(NAME.lower()+'-fourview-work.blend')")
text=text.replace("'docs/img/새 폴더/05_survivor_hair_v2.png'","('docs/img/새 폴더/'+C['hair'])")
start=text.index('VIEWS=');end=text.index('\nmat=',start)
text=text[:start]+"""VIEWS=C['hviews'];SCALE=C['hscale'];ANCHOR=C['anchor']
hc=np.array([v.co[:] for v in head.data.vertices]);top=hc[:,2].max();cy=(hc[:,1].min()+hc[:,1].max())/2
rx=max(abs(hc[:,0]).max()+.006,.105);ry=(hc[:,1].max()-hc[:,1].min())/2+.008;zc=top-.105;rz=top+.009-zc
headtree=BVHTree.FromPolygons([v.co[:] for v in head.data.vertices],[f.vertices[:] for f in head.data.polygons])
bodytree=BVHTree.FromPolygons([v.co[:] for v in body.data.vertices],[f.vertices[:] for f in body.data.polygons])
headbase=min(v.co.z for v in head.data.vertices)
"""+text[end:]
start=text.index('def map_point(');end=text.index('# The inner hair cover',start)
text=text[:start]+"""def map_point(n,px,py,cx):
 u=(px-cx)/SCALE;z=(ANCHOR-py)/SCALE;zz=(z-zc)/rz
 if n in ('Front','Back'):
  x=u if n=='Front' else -u;s=-1 if n=='Front' else 1;y=cy+s*ry*math.sqrt(max(.025,1-(x/rx)**2-zz**2))
  hit=headtree.ray_cast(Vector((x,s*2,z)),Vector((0,-s,0)),4)[0]
  if hit is not None:y=min(y,hit.y-.004) if s<0 else max(y,hit.y+.004)
  if z<headbase:
   y=cy+s*(ry+.008)
   hit=bodytree.ray_cast(Vector((x,s*2,z)),Vector((0,-s,0)),4)[0]
   if hit is not None:y=min(y,hit.y-.008) if s<0 else max(y,hit.y+.008)
 else:
  y=u if n=='Left' else -u;s=1 if n=='Left' else -1
  x=s*rx*math.sqrt(max(.025,1-((y-cy)/ry)**2-zz**2))
  if z<headbase:x=s*(rx*.9)
  hit=headtree.ray_cast(Vector((s*2,y,z)),Vector((-s,0,0)),4)[0]
  if hit is not None:x=max(x,hit.x+.004) if s>0 else min(x,hit.x-.004)
  # Side locks retain their exact profile while the transverse position is
  # wrapped to the independent original front/back hair envelope.
  vn='Front' if y<cy else 'Back';_,v0,v1,vc=next(v for v in VIEWS if v[0]==vn)
  row=int(np.clip(round(ANCHOR-z*SCALE),0,h-1));alpha=P[row,v0:v1,3]>.5;xx=np.flatnonzero(alpha)+v0
  actual=vc+(x if vn=='Front' else -x)*SCALE;side=xx[(xx-vc)*s*(1 if vn=='Front' else -1)>0]
  if len(side) and not alpha[int(np.clip(round(actual)-v0,0,v1-v0-1))]:
   nearest=side[np.argmin(abs(side-actual))];x=(nearest-vc)/SCALE*(1 if vn=='Front' else -1)
 return Vector((x,y,z))

"""+text[end:]
text=text.replace("if p.z<top-.235:return False","if p.z<top-.32:return False")
text=text.replace("if abs(normal.x)>abs(normal.y):n='Left' if normal.x>0 else 'Right'", "if p.y<cy-.012 and normal.y<-.15:n='Front'\n elif abs(normal.x)>abs(normal.y):n='Left' if normal.x>0 else 'Right'")
text=text.replace("if 70<len(pix)<30000:","if 140<len(pix)<40000:")
text=text.replace("rdp(loop[:mid+1],3.)","rdp(loop[:mid+1],4.0 if NAME=='Engineer' else 3.0)").replace("rdp(loop[mid:]+[loop[0]],3.)","rdp(loop[mid:]+[loop[0]],4.0 if NAME=='Engineer' else 3.0)")
start=text.index('  outer=[map_point(');end=text.index("\n print('FRESH_VOLUME_LOCKS'",start)
text=text[:start]+"""  # The contour is a CDT constraint, retaining concave waves and sharp tips.
  if NAME=='Engineer' and n!='Front' and max(y for x,y in loop)<145:continue
  if n in ('Left','Right'):
   center=map_point(n,float(np.mean(xx)+x0),float(np.mean(yy)),cx)
   # Keep front-facing curtains / fringe governed by the front drawing.
   # A second side sheet there obscures the original continuous waves.
   if center.y<cy-.015:
    if center.z<headbase:continue
    if abs(center.x)/max(rx,.01)**2<abs(center.y-cy)/max(ry,.01)**2*1.2:continue
  pts=[list(p) for p in loop];edges=[(i,(i+1)%len(pts)) for i in range(len(pts))]
  step=80 if NAME=='Engineer' else 48
  for yy in range(min(y for x,y in loop)+step//2,max(y for x,y in loop),step):
   row=np.flatnonzero(mask[int(yy)])
   if len(row):
    gs=[g for g in np.split(row,np.where(np.diff(row)>1)[0]+1) if len(g)>8]
    if gs:
     g=max(gs,key=len);p=[float((g[0]+g[-1])/2),float(yy)]
     if min(math.dist(p,q) for q in pts)>4:pts.append(p)
  try:res=delaunay_2d_cdt([Vector(p) for p in pts],edges,[],0,.03)
  except Exception:continue
  pp=np.array([p[:] for p in res[0]]);ff=[];safe=dilate(mask,1)
  for f in res[2]:
   ar=pp[list(f)];x,y=ar.mean(0);ix,iy=int(x),int(y)
   if not(0<=ix<mask.shape[1] and 0<=iy<h and mask[iy,ix]):continue
   valid=True
   for a,b in zip(ar,np.roll(ar,-1,axis=0)):
    for t in [.25,.5,.75]:
     xx,yy=(a*(1-t)+b*t).astype(int)
     if not(0<=xx<mask.shape[1] and 0<=yy<h and safe[yy,xx]):valid=False;break
   if valid:ff.append(tuple(f))
  if not ff:continue
  used=sorted({i for f in ff for i in f});mp={i:j for j,i in enumerate(used)};pp=pp[used];ff=[tuple(mp[i] for i in f) for f in ff]
  # Split disjoint fans before adding the inner wall.
  pp=pp.tolist()
  for vi in range(len(pp)):
   incident=[fi for fi,f in enumerate(ff) if vi in f];pending=set(incident);fans=[]
   while pending:
    todo=[pending.pop()];fan=[]
    while todo:
     fi=todo.pop();fan.append(fi);neighbors=set(ff[fi])-{vi}
     for fj in list(pending):
      if neighbors&(set(ff[fj])-{vi}):pending.remove(fj);todo.append(fj)
    fans.append(fan)
   for fan in fans[1:]:
    j=len(pp);pp.append(pp[vi])
    for fi in fan:ff[fi]=tuple(j if v==vi else v for v in ff[fi])
  normal={'Front':Vector((0,-1,0)),'Back':Vector((0,1,0)),'Left':Vector((1,0,0)),'Right':Vector((-1,0,0))}[n]
  outer=[]
  for x,y in pp:
   p=map_point(n,x+x0,y,cx)
   distance=min(math.dist((x,y),q) for q in loop)
   p+=normal*(.006*min(1,distance/15))
   outer.append(p)
  nn=len(outer);vs=outer+[p-normal*.003 for p in outer];fs=ff+[tuple(i+nn for i in reversed(f)) for f in ff];ec={}
  for f in ff:
   for a,b in zip(f,f[1:]+f[:1]):ec[tuple(sorted((a,b)))]=ec.get(tuple(sorted((a,b))),0)+1
  for (a,b),count in ec.items():
   if count==1:fs.append((a,b,b+nn,a+nn))
  add(vs,fs);built+=1;lockrecords.append({'view':n,'source_region':region,'boundary_points':len(loop),'source_surface_triangles':len(ff)})
"""+text[end:]
text=text.replace('SURVIVOR',NAME.upper()).replace('Survivor',NAME)
exec(compile(text,'parameterized_closed_hair','exec'),globals())
