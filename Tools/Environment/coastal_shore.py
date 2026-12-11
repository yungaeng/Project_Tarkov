"""Monotone shoreline interpolation and exact triangle clipping (world X/Y/Z)."""
import bisect
import math


def smooth_shoreline(design):
    controls=design.setdefault('shorelineControlPixels',design['shorelinePixels'])
    slopes=[(b[1]-a[1])/(b[0]-a[0]) for a,b in zip(controls,controls[1:])]
    tangents=[slopes[0]]+[(2*a*b/(a+b) if a*b>0 else 0) for a,b in zip(slopes,slopes[1:])]+[slopes[-1]]
    result=[]
    for i,(a,b) in enumerate(zip(controls,controls[1:])):
        width=b[0]-a[0];count=math.ceil(width*500/697/2)
        for k in range(count):
            t=k/count
            y=(2*t**3-3*t*t+1)*a[1]+(t**3-2*t*t+t)*width*tangents[i]+(-2*t**3+3*t*t)*b[1]+(t**3-t*t)*width*tangents[i+1]
            result.append([a[0]+width*t,y])
    result.append(controls[-1]);design['shorelinePixels']=result
    return [((x-37)*500/697-250,(z-33)*720/1009-360) for x,z in result]


def shore_z(x,shore):
    if x<shore[0][0]:
        d=shore[0][0]-x;slope=(shore[1][1]-shore[0][1])/(shore[1][0]-shore[0][0])
        return shore[0][1]-slope*60*(1-math.exp(-d/60))
    if x>shore[-1][0]:
        d=x-shore[-1][0];slope=(shore[-1][1]-shore[-2][1])/(shore[-1][0]-shore[-2][0])
        return shore[-1][1]+slope*60*(1-math.exp(-d/60))
    i=min(len(shore)-2,max(0,bisect.bisect_right(shore,(x,float('inf')))-1))
    a,b=shore[i:i+2];return a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0])


def clip_triangle(triangle,shore):
    xmin=min(p[0] for p in triangle);xmax=max(p[0] for p in triangle)
    if max(p[2] for p in triangle)<=shore_z(xmin,shore)+1e-8:return [triangle]
    if min(p[2] for p in triangle)>shore_z(xmax,shore)+1e-8:return []
    def clip(poly,value,coast=False):
        result=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            va,vb=value(a),value(b);ina,inb=va<=1e-8,vb<=1e-8
            if ina:result.append(a)
            if ina!=inb:
                t=va/(va-vb);p=tuple(a[j]+(b[j]-a[j])*t for j in range(3))
                if coast:p=(p[0],0.,p[2])
                result.append(p)
        return result
    lo=max(0,bisect.bisect_right(shore,(xmin,float('inf')))-1)
    hi=min(len(shore)-1,bisect.bisect_left(shore,(xmax,-float('inf')))+1)
    result=[]
    for a,b in zip(shore[lo:hi],shore[lo+1:hi+1]):
        poly=clip(list(triangle),lambda p:a[0]-p[0]);poly=clip(poly,lambda p:p[0]-b[0])
        slope=(b[1]-a[1])/(b[0]-a[0])
        poly=clip(poly,lambda p:p[2]-a[1]-slope*(p[0]-a[0]),True) if poly else []
        for i in range(1,len(poly)-1):result.append((poly[0],poly[i],poly[i+1]))
    return result


def indexed(triangles):
    vertices=[];faces=[];lookup={}
    for tri in triangles:
        face=[]
        for p in tri:
            key=tuple(round(v,7) for v in p)
            if key not in lookup:lookup[key]=len(vertices);vertices.append(key)
            face.append(lookup[key])
        if len(set(face))==3:faces.append(tuple(face))
    return vertices,faces
