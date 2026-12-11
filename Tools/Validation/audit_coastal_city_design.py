"""Audit the draft geometry contract independently of runtime approval.

Checks measurable requirements, never promotes Function/Form/Runtime gates.
"""
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
PACKAGE=ROOT/'Assets/ArtSource/Environment/CoastalCity20261211'


def edges(poly): return zip(poly,poly[1:]+poly[:1])


def intersects(a,b):
    for poly in [a,b]:
        for p,q in edges(poly):
            n=(p[1]-q[1],q[0]-p[0])
            a_proj=[x*n[0]+z*n[1] for x,z in a]
            b_proj=[x*n[0]+z*n[1] for x,z in b]
            if max(a_proj)<=min(b_proj) or max(b_proj)<=min(a_proj):return False
    return True


def rect(position,width,depth,yaw):
    angle=math.radians(-yaw);c,s=math.cos(angle),math.sin(angle)
    return [(position[0]+x*c-z*s,position[2]+x*s+z*c)
            for x,z in [(-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2)]]


def main():
    d=json.loads((PACKAGE/'city-design.json').read_text(encoding='utf-8'))
    metrics=json.loads((PACKAGE/'mesh-metrics.json').read_text())
    failures=[]
    arteries=[r for r in d['roads'] if r['widthMeters']>7]
    if len(arteries)!=1 or arteries[0]['widthMeters']!=20:
        failures.append('expected exactly one 20m avenue')
    if arteries:
        avenue=arteries[0]
        main=next(p for p in d['checkpoints'] if p['main'])
        harbour=next(p for p in d['checkpoints'] if p['id']=='CP7')
        if math.dist(avenue['points'][0],main['position'])>.01 or math.dist(avenue['points'][-1],harbour['position'])>.01:
            failures.append('avenue does not connect main checkpoint to harbour')
        a,b=avenue['points'][0],avenue['points'][-1]
        direction=(b[0]-a[0],b[2]-a[2]);length=math.hypot(*direction)
        direction=tuple(v/length for v in direction)
        for road in d['roads']:
            if road is avenue:continue
            a,b=road['points'][0],road['points'][-1]
            dx,dz=b[0]-a[0],b[2]-a[2];length=math.hypot(dx,dz)
            dot=abs((dx*direction[0]+dz*direction[1])/length)
            if min(dot,abs(1-dot))>.0001:failures.append('road is not aligned to orthogonal grid '+road['id'])
    footprints=[]
    for b in d['buildings']:
        scale=b.get('footprintScale',1)
        w,depth=(24.55,16.55) if b['type']==2 else (22.55,18.55)
        footprints.append((b['id'],rect(b['position'],w*scale,depth*scale,b['yaw'])))
    for i,(aid,a) in enumerate(footprints):
        for bid,b in footprints[i+1:]:
            if intersects(a,b):failures.append(f'building overlap: {aid}/{bid}')
    for aid,poly in footprints:
        for road in d['roads']:
            for a,b in zip(road['points'],road['points'][1:]):
                dx,dz=b[0]-a[0],b[2]-a[2];length=math.hypot(dx,dz)
                nx,nz=-dz/length*road['widthMeters']/2,dx/length*road['widthMeters']/2
                strip=[(a[0]+nx,a[2]+nz),(b[0]+nx,b[2]+nz),(b[0]-nx,b[2]-nz),(a[0]-nx,a[2]-nz)]
                if intersects(poly,strip):failures.append(f'building crosses road: {aid}/{road["id"]}')
    # Validate intervals as continuous ranges, including all boundary changes.
    boundaries=sorted({0,d['raidDurationSeconds']}|{t for e in d['exits'] for w in e['windows'] for t in w})
    samples=boundaries[:-1]+[(a+b)/2 for a,b in zip(boundaries,boundaries[1:])]
    availability={str(t):sum(any(a<=t<b for a,b in e['windows']) for e in d['exits']) for t in samples}
    if min(availability.values())<2:failures.append('fewer than two exits open')
    for e in d['exits']:
        for start,end in e['windows']:
            if not 0<=start<end<=d['raidDurationSeconds']:failures.append('invalid exit interval '+e['id'])
    minimum_enemy_distance=min(math.dist(s['position'],p['position']) for s in d['scavs'] for p in d['spawns'])
    if minimum_enemy_distance<45:failures.append('scav inside 45m spawn reserve')
    for s in d['spawns']+d['scavs']+d['exits']:
        # Test an actor-sized 0.8m square, not only a mathematical point.
        actor=rect(s['position'],.8,.8,0)
        for bid,poly in footprints:
            if intersects(actor,poly):failures.append('actor inside building '+s['id']+'/'+bid)
    for aid,m in metrics.items():
        if m['triangles']>m['triangleBudget']:failures.append('triangle budget exceeded '+aid)
    for a in d['buildings']:
        if a['type']==2 and a['assetId']!='shop_lobby':failures.append('shop type mismatch')
        if a['type']==3 and a['assetId']!='house_explore':failures.append('house type mismatch')
    result=dict(status='pass' if not failures else 'fail',scope='static source design; not a runtime or human gate approval',counts=dict(buildings=len(d['buildings']),buildingTypes={str(t):sum(b['type']==t for b in d['buildings']) for t in [1,2,3]},spawns=len(d['spawns']),exits=len(d['exits']),checkpoints=len(d['checkpoints']),scavs=len(d['scavs'])),minimumEnemySpawnSeparationMeters=round(minimum_enemy_distance,3),exitAvailability=availability,meshMetrics=metrics,failures=failures,unverified=['real runtime movement/collision and stairs','combat sight lines and guard behaviour','terrain coast containment','frame time and production camera','Function/Form/Runtime human approvals'])
    (PACKAGE/'design-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 1 if failures else 0


if __name__=='__main__':raise SystemExit(main())
