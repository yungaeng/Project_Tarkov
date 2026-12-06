"""Extract the drawn polygon cells, retaining their source-pixel coordinates.

Run in Blender's bundled Python. No primitive body, remesh, or subdivision.
"""
import bpy, numpy as np, json, math
from pathlib import Path
from collections import deque
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Characters/ProjectedFive/Traced'
OUT.mkdir(parents=True,exist_ok=True)

def hull(points):
    pts=sorted(set(points))
    if len(pts)<3:return pts
    def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    low=[]
    for p in pts:
        while len(low)>1 and cross(low[-2],low[-1],p)<=0:low.pop()
        low.append(p)
    up=[]
    for p in reversed(pts):
        while len(up)>1 and cross(up[-2],up[-1],p)<=0:up.pop()
        up.append(p)
    result=low[:-1]+up[:-1]
    # Remove raster stair-step corners, but preserve every substantive drawn corner.
    while len(result)>3:
        errors=[]
        for j,p in enumerate(result):
            a=result[j-1];b=result[(j+1)%len(result)]
            dist=abs(cross(a,b,p))/max(1,math.dist(a,b));errors.append(dist)
        i=min(range(len(errors)),key=errors.__getitem__)
        if errors[i]>1.65:break
        result.pop(i)
    return result

files=['01_engineer.png','02_trainer.png','03_merchant.png','04_medic.png','05_survivor.png']
for filename in files:
    im=bpy.data.images.load(str(ROOT/'output/character_turnarounds'/filename))
    w,h=im.size;a=np.array(im.pixels[:],dtype=np.float32).reshape(h,w,4)[::-1]
    # Black drawn edges delimit white cells. Alpha rejects the transparent RGB halo.
    white=(a[:,:,3]>.70)&(a[:,:,:3].mean(axis=2)>.92)
    top=55 if filename in ['02_trainer.png','03_merchant.png'] else 0
    white[:top]=False;white[995:]=False
    views=[]
    for vi,(x0,x1) in enumerate([(0,500),(500,745),(745,1235),(1235,1536)]):
        m=white[:,x0:x1].copy();hh,ww=m.shape;cells=[]
        for yy in range(top,995):
            for xx in range(ww):
                if not m[yy,xx]:continue
                m[yy,xx]=False;q=deque([(xx,yy)]);points=[];edge=[]
                while q:
                    x,y=q.popleft();points.append((x+x0,y));is_edge=False
                    for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
                        nx=x+dx;ny=y+dy
                        if nx<0 or nx>=ww or ny<0 or ny>=hh:is_edge=True;continue
                        if m[ny,nx]:m[ny,nx]=False;q.append((nx,ny))
                        elif not white[ny,nx+x0]:is_edge=True
                    if is_edge:edge.append((x+x0,y))
                if len(points)<15 or len(points)>16000:continue
                poly=hull(edge)
                if len(poly)<3:continue
                if min(p[0] for p in poly)<=x0+1 or max(p[0] for p in poly)>=x1-2:continue
                cells.append({'corners':poly,'area_px':len(points)})
        views.append({'view':['front','left','rear','right'][vi],'x_bounds':[x0,x1],'cells':cells})
    (OUT/(Path(filename).stem+'-cells.json')).write_text(json.dumps({'source':filename,'size':[w,h],'views':views}),encoding='utf-8')
    print(filename,[(v['view'],len(v['cells'])) for v in views],flush=True)
