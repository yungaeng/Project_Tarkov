"""Prepare a reviewable coastal-city contract; never modifies runtime map data.

Coordinates are metres, game +Y up, north -Z. Source-image pixels are traced
explicitly so the proposed scale can change without hand-moving every POI.
Run with Python, then run build_coastal_city_preview.py inside Blender.
"""
import json
import math
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'Assets/ArtSource/Environment/CoastalCity20261211'
ROOM = 'coastal-city-20261211'


def write(name, data):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def coord(pixel):
    return [round((pixel[0] - 37) * 500 / 697 - 250, 3), 0,
            round((pixel[1] - 33) * 720 / 1009 - 360, 3)]


def distance_to_path(p, path):
    answer = float('inf')
    for a, b in zip(path, path[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        t = max(0, min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dz)/(dx*dx+dz*dz)))
        answer = min(answer, math.hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dz))
    return answer


def inside(p, polygon):
    result = False
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0]:
            result = not result
    return result


def footprint(p, w, d, yaw, margin=0):
    a=math.radians(-yaw);c,s=math.cos(a),math.sin(a)
    return [(p[0]+(x*c-z*s)*697/500,p[1]+(x*s+z*c)*1009/720)
            for x,z in [(-w/2-margin,-d/2-margin),(w/2+margin,-d/2-margin),(w/2+margin,d/2+margin),(-w/2-margin,d/2+margin)]]


def overlaps(a,b):
    for poly in [a,b]:
        for p,q in zip(poly,poly[1:]+poly[:1]):
            ax,ay=-(q[1]-p[1]),q[0]-p[0]
            aa=[v[0]*ax+v[1]*ay for v in a];bb=[v[0]*ax+v[1]*ay for v in b]
            if max(aa)<min(bb) or max(bb)<min(aa): return False
    return True


def road_conflict(poly,roads):
    # Polygon/road tests include segment interiors, not only building centres.
    for _,width,path in roads:
        for a,b in zip(path,path[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
            radius=(width/2+(3 if width>10 else 1.5))*697/500
            normal=(-dy/length*radius,dx/length*radius)
            strip=[(a[0]+normal[0],a[1]+normal[1]),(b[0]+normal[0],b[1]+normal[1]),(b[0]-normal[0],b[1]-normal[1]),(a[0]-normal[0],a[1]-normal[1])]
            if overlaps(poly,strip): return True
    return False


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for d in ['images', 'meshes', 'masks', 'plans', 'renders', 'runtime']:
        (OUT / d).mkdir(exist_ok=True)
    original = Path('C:/Users/kys10/AppData/Local/Temp/codex-clipboard-c06dbebc-20f6-4e46-bbe4-461de1f4281a.png')
    if original.exists() and not (OUT / 'images/user-map.png').exists():
        shutil.copyfile(original, OUT / 'images/user-map.png')

    roads = [
        ('north_east', 10, [(398,600),(472,534),(552,461),(645,355),(690,333),(734,333)]),
        ('north', 10, [(398,600),(385,510),(374,420),(364,310),(358,214)]),
        ('north_west', 10, [(398,600),(342,508),(288,417),(236,329),(206,261)]),
        ('plant_west', 10, [(398,600),(306,559),(210,521),(110,498)]),
        ('east', 10, [(398,600),(484,613),(559,604),(638,594)]),
        ('coast', 10, [(398,600),(490,702),(562,786),(625,859),(670,910),(694,963)]),
        ('pier', 8, [(398,600),(395,670),(389,749)]),
        ('ring', 9, [(398,500),(449,513),(489,546),(515,590),(519,633),(498,669),(451,695),(400,702),(348,691),(307,665),(282,626),(275,582),(289,544),(330,514),(374,501),(398,500)]),
        ('west_connector', 7, [(342,749),(361,688),(383,615)]),
        ('east_connector', 7, [(433,502),(447,443),(466,391),(491,346)]),
    ]
    land = [(38,510),(75,477),(99,375),(145,293),(196,244),(253,205),(332,185),(398,181),(470,194),(526,191),(571,196),(596,207),(615,234),(631,273),(638,317),(651,431),(638,468),(650,511),(648,590),(650,679),(665,745),(687,828),(701,918),(710,982),(667,976),(621,952),(569,917),(517,873),(472,837),(420,809),(367,783),(317,760),(267,730),(223,695),(190,650),(155,609),(112,574),(74,539)]
    shoreline = [(37,511),(75,539),(112,574),(155,609),(190,650),(223,695),(267,730),(317,760),(367,783),(420,809),(472,837),(517,873),(569,917),(621,952),(667,976),(734,995)]
    hills = [(437,341,62,44),(188,414,44,33)]
    checks = [(645,355),(358,214),(206,261),(243,490),(638,594),(694,963),(389,749),(471,531)]
    specials = [
        ('plant', 'power_plant', (177,480), 36,25, 'power_plant'),
        ('command', 'command_post', (343,640), 28,18, 'command_post'),
        ('station', 'station', (481,686), 30,15, 'station'),
    ]
    # Latest user direction overrides the radial sketch streets: ONE wide avenue
    # from the main checkpoint to the harbour, with an orthogonal local grid.
    origin=(690,333);harbour=(389,749)
    px_scale,pz_scale=500/697,720/1009
    dx,dz=(harbour[0]-origin[0])*px_scale,(harbour[1]-origin[1])*pz_scale
    span=math.hypot(dx,dz)
    world_vx,world_vz=dx/span,dz/span
    # Orthogonality belongs to game metres, not the slightly anisotropic scan.
    vx,vz=world_vx,world_vz*px_scale/pz_scale
    ux,uz=world_vz,-world_vx*px_scale/pz_scale
    street_angle=math.degrees(math.atan2(uz*pz_scale,ux*px_scale));building_yaw=-street_angle
    def grid_point(u,v):return (origin[0]+u*ux+v*vx,origin[1]+u*uz+v*vz)
    roads=[('avenue_main_to_harbour',20,[origin,harbour])]
    compounds=[footprint(p,w,d,building_yaw,1.5) for _,_,p,w,d,_ in specials]
    def allowed(p):
        return (inside(p,land) and not any(inside(p,q) for q in compounds)
                and not any(((p[0]-hx)/(rx+7))**2+((p[1]-hz)/(rz+7))**2<1 for hx,hz,rx,rz in hills))
    for axis,spacing in [('u',82),('v',74)]:
        for index in range(-11,12):
            if axis=='u' and index==0:continue
            run=[];segments=[]
            for t in range(-1000,1001,2):
                p=grid_point(index*spacing,t) if axis=='u' else grid_point(t,index*spacing)
                if allowed(p):run.append(p)
                elif run:
                    if math.dist(run[0],run[-1])>=38:segments.append([run[0],run[-1]])
                    run=[]
            for j,path in enumerate(segments):roads.append((f'grid_{axis}_{index}_{j}',7,path))
    # Minor posts move to nearby true junctions; original map marks stay recorded.
    nodes=[grid_point(u*82,v*74) for u in range(-11,12) for v in range(-11,12)]
    nodes=[p for p in nodes if allowed(p)]
    checkpoint_sources=list(checks)
    checks=[min(nodes,key=lambda p:math.dist(p,q)) for q in checks]
    # The pier and southeast coast are destinations, not arterial road junctions.
    checks[6]=harbour
    buildings = []
    # Exact marked exploratory lots in the user's drawing.
    homes = [(351,234),(286,263),(386,300),(205,330),(317,330),(240,386),(342,423),(409,447),(477,475),(356,490),(250,511),(402,566),(579,573),(555,360),(282,697),(345,720),(603,817),(542,840),(628,874)]
    shops = [(506,395),(598,515),(613,639),(580,732),(441,751),(211,620),(270,641),(310,609),(198,520),(265,428),(570,463),(513,546),(497,595),(455,636),(373,660),(138,507)]
    marked = [(p, 'house_explore') for p in homes] + [(p, 'shop_lobby') for p in shops]
    # Keep these anchors legible even where the sketch deliberately simplifies scale.
    for i, (p, asset) in enumerate(marked):
        buildings.append(dict(id=f'{asset}_{i:03}', assetId=asset, pixel=list(p), position=coord(p), yaw=building_yaw, type=3 if asset=='house_explore' else 2,footprintScale=.78 if asset=='shop_lobby' else 1))
    # Five interior candidate spawns. The two marked black anchors are retained.
    spawn_pixels = [(361,365),(529,585),(166,560),(275,657),(546,757)]
    spawns = [dict(id=f'S{i+1}',position=coord(p),pixel=list(p),minimumEnemySeparationMeters=45) for i,p in enumerate(spawn_pixels)]
    occupied=[footprint(p,w,d,building_yaw,2) for _,_,p,w,d,_ in specials]
    occupied += [footprint(p,21,12,building_yaw,0) for p in checks]
    exit_pixels=[(358,214),(110,498),(694,963),(389,749)]
    occupied += [footprint(p,12,12,0,0) for p in exit_pixels]
    tent_designs=[]
    forest_polygon=[(37,33),(734,33),(734,995)]+list(reversed(shoreline))
    for tid,aid,target in [('tent_main','military_tent_command',(699,388)),('tent_ring','military_tent_storage',(512,527)),('tent_plant','military_tent_24',(165,452))]:
        candidates=[target]+[(target[0]+r*math.cos(i*math.tau/24),target[1]+r*math.sin(i*math.tau/24)) for r in range(5,101,5) for i in range(24)]
        for p in candidates:
            poly=footprint(p,6.9,13.3,building_yaw,1)
            boundary=forest_polygon if tid=='tent_main' else land
            if not all(inside(q,boundary) for q in poly) or road_conflict(poly,roads):continue
            if any(overlaps(poly,q) for q in occupied):continue
            tent_designs.append(dict(id=tid,assetId=aid,position=coord(p),pixel=list(p),yaw=building_yaw))
            occupied.append(poly);break
        else:raise ValueError('No clear tent compound '+tid)
    # Source marks are a schematic, so fit full-size footprints to actual road reserves.
    # Keep the requested type and record every adjustment instead of hiding it.
    for b in buildings:
        original=tuple(b['pixel']);candidates=[original]
        for radius in range(5,101,5):
            candidates += [(original[0]+radius*math.cos(i*math.tau/24),original[1]+radius*math.sin(i*math.tau/24)) for i in range(24)]
        width,depth=(24.55,16.55) if b['type']==2 else (22.55,18.55)
        width*=b.get('footprintScale',1);depth*=b.get('footprintScale',1)
        for p in candidates:
            poly=footprint(p,width,depth,b['yaw'],1)
            if not all(inside(v,land) for v in poly) or road_conflict(poly,roads):continue
            if any(overlaps(poly,q) for q in occupied):continue
            if any(math.hypot(p[0]-q[0],p[1]-q[1])<32 for q in spawn_pixels):continue
            if any(((p[0]-x)/(rx+17))**2+((p[1]-y)/(ry+17))**2<1 for x,y,rx,ry in hills):continue
            b['sourcePixel']=list(original)
            b['pixel']=[round(v,3) for v in p];b['position']=coord(p)
            b['adjustmentMeters']=round(math.dist(coord(p),coord(original)),2)
            occupied.append(poly)
            break
        else:
            raise ValueError('No non-overlapping lot for '+b['id'])
    # Fill each road-enclosed block from its four street-facing lots first.
    for u in range(-11,12):
        for v in range(-11,12):
            for du,dv in [(24,21),(58,21),(24,53),(58,53)]:
                p=grid_point(u*82+du,v*74+dv)
                poly=footprint(p,22.55,18.55,building_yaw,.65)
                if not all(inside(q,land) for q in poly) or road_conflict(poly,roads):continue
                if any(overlaps(poly,q) for q in occupied):continue
                if any(math.hypot(p[0]-q[0],p[1]-q[1])<29 for q in spawn_pixels):continue
                if any(((p[0]-hx)/(rx+17))**2+((p[1]-hz)/(rz+17))**2<1 for hx,hz,rx,rz in hills):continue
                i=len(buildings)
                buildings.append(dict(id=f'facade_{i:03}',assetId='facade_closed',pixel=[round(q,3) for q in p],sourcePixel=[round(q,3) for q in p],position=coord(p),yaw=building_yaw,type=1,heightScale=[.76,1,1.32,1.6][i%4],blockId=f'block_{u}_{v}',adjustmentMeters=0))
                occupied.append(poly)
    # Dense infill follows the same street grain. Gaps are alleys, not large lawns.
    # Multiple offset passes use residual block space without violating clearance.
    for phase_x,phase_z in [(0,0),(18,15.5),(9,7.75),(27,23.25)]:
        for row in range(-15,16):
            for col in range(-12,13):
                x,z=col*36+phase_x,row*31+phase_z
                p=(398+x*ux+z*vx,600+x*uz+z*vz)
                poly=footprint(p,22.55,18.55,building_yaw,.65)
                if not all(inside(v,land) for v in poly) or road_conflict(poly,roads):continue
                if any(overlaps(poly,q) for q in occupied):continue
                if any(math.hypot(p[0]-q[0],p[1]-q[1])<29 for q in spawn_pixels):continue
                if any(((p[0]-hx)/(rx+17))**2+((p[1]-hz)/(rz+17))**2<1 for hx,hz,rx,rz in hills):continue
                i=len(buildings)
                buildings.append(dict(id=f'facade_{i:03}',assetId='facade_closed',pixel=[round(v,3) for v in p],sourcePixel=[round(v,3) for v in p],position=coord(p),yaw=building_yaw,type=1,heightScale=[.76,1,1.32,1.6][i%4],adjustmentMeters=0))
                occupied.append(poly)
    # Narrow infill closes residual urban lots; no blanket shrinking of traversable homes.
    for ox,oz in [(0,0),(13,11.5),(6.5,5.75)]:
        for row in range(-20,21):
            for col in range(-16,17):
                x,z=col*26+ox,row*23+oz
                p=(398+x*ux+z*vx,600+x*uz+z*vz)
                poly=footprint(p,22.55*.72,18.55*.72,building_yaw,.65)
                if not all(inside(v,land) for v in poly) or road_conflict(poly,roads):continue
                if any(overlaps(poly,q) for q in occupied):continue
                if any(math.hypot(p[0]-q[0],p[1]-q[1])<25 for q in spawn_pixels):continue
                if any(((p[0]-hx)/(rx+13))**2+((p[1]-hz)/(rz+13))**2<1 for hx,hz,rx,rz in hills):continue
                i=len(buildings)
                buildings.append(dict(id=f'facade_{i:03}',assetId='facade_closed',pixel=[round(v,3) for v in p],sourcePixel=[round(v,3) for v in p],position=coord(p),yaw=building_yaw,type=1,footprintScale=.72,heightScale=[.76,1,1.32,1.6][i%4],adjustmentMeters=0))
                occupied.append(poly)
    # 25 minute raid elapsed-seconds schedule; at least two exits remain available.
    exits = [
        dict(id='X1',label='북부 도로',pixel=[358,214],windows=[[0,600],[900,1500]]),
        dict(id='X2',label='발전소 통로',pixel=[110,498],windows=[[300,900]]),
        dict(id='X3',label='남동 해안도로',pixel=[694,963],windows=[[0,300],[600,1200]]),
        dict(id='X4',label='부두',pixel=[389,749],windows=[[900,1500]]),
    ]
    for e in exits:
        e['position'] = coord(e['pixel'])
    # Guards are placed in side cover; runtime must reject anchors close to selected spawn.
    guard_pixels = [(673,326),(676,352),(466,507),(495,524),(146,474),(157,495),(458,673),(488,698),(303,265),(329,308)]
    scavs = [dict(id=f'guard_{i+1:02}',position=coord(p),pixel=list(p),role='checkpoint_guard' if i<8 else 'residential_patrol',patrolRadiusMeters=12,minimumPlayerSeparationMeters=45) for i,p in enumerate(guard_pixels)]
    for guard in scavs:
        p=guard['pixel'];candidates=[p]+[(p[0]+r*math.cos(i*math.tau/16),p[1]+r*math.sin(i*math.tau/16)) for r in range(5,61,5) for i in range(16)]
        for q in candidates:
            if not inside(q,land) or any(inside(q,poly) for poly in occupied):continue
            if any(math.dist(coord(q),s['position'])<45 for s in spawns):continue
            guard['pixel']=[round(v,3) for v in q];guard['position']=coord(q);break
        else: raise ValueError('No safe scav anchor '+guard['id'])
    tents = tent_designs
    # Tent source explicitly reserves 24 sleeping places and two clear arrivals.
    asset_specs = [
        ('facade_closed',[22.55,10.68,18.55],1200,'Exterior-only urban infill, no entry',1),
        ('shop_lobby',[24.55,4.84,16.55],2400,'One accessible ground-floor lobby, no partitioned rooms',2),
        ('house_explore',[22.55,7.64,18.55],5500,'Two accessible floors, four rooms per floor and connected stairs',3),
        ('military_tent_24',[6.8,3.7,13.2],2500,'24 individual cots, 2.4m open end entrances and central aisle',None),
        ('military_tent_command',[6.8,3.7,13.2],2500,'24-person tent shell used as command post: operations table, radios, briefing board and field desks',None),
        ('military_tent_storage',[6.8,3.7,13.2],2500,'24-person tent shell used as store: shelving, supply crates and central cargo aisle',None),
        ('barbed_wire',[4,1.2,1.3],1800,'Repeatable low-poly concertina obstacle with broad collision proxy',None),
        ('jersey_barrier',[3,1.05,.65],200,'Repeatable concrete vehicle barrier and readable cover',None),
    ]
    counts = {a[0]:sum(b['assetId']==a[0] for b in buildings) for a in asset_specs}
    counts.update(**{a:sum(t['assetId']==a for t in tents) for a in ['military_tent_24','military_tent_command','military_tent_storage']},barbed_wire=18,jersey_barrier=18)
    assets = []
    for aid,dims,budget,role,typ in asset_specs:
        assets.append(dict(id=aid,function=role,description=role,**{'class':'reusable'},dimensionsMeters=dims,attachmentFace='floor',semanticFront='negative-z',targetPolycount=budget,intendedInstances=counts[aid],buildingType=typ,production='procedural Blender source; no paid generation',rejectionCriteria=['Exceeds triangle budget','Missing support or visible floating geometry','Entry or central circulation obstructed','Geometry and declared functional type disagree'],image=dict(prompt=f'Full uncropped three-quarter isolated low-poly {aid}; dimensions {dims}; {role}; neutral light, plain background, no people or text.',generator='Blender 5.3 source-mesh orthographic render',source=f'images/{aid}.png',approved=False,approvedBy='')))
    instances = [dict(id=b['id'],assetId=b['assetId'],position=b['position'],rotationDegrees=[0,b['yaw'],0],scale=[b.get('footprintScale',1),b.get('heightScale',1),b.get('footprintScale',1)]) for b in buildings]
    instances += [dict(id=t['id'],assetId=t['assetId'],position=t['position'],rotationDegrees=[0,t['yaw'],0]) for t in tents]
    for i,p in enumerate(checks + [(690,333)]):
        base=coord(p)
        for side in [-1,1]:
            for kind,offset in [('barbed_wire',7),('jersey_barrier',4.3)]:
                a=math.radians(building_yaw)
                instances.append(dict(id=f'{kind}_cp{i}_{side}',assetId=kind,position=[base[0]+side*offset*math.cos(a),0,base[2]-side*offset*math.sin(a)],rotationDegrees=[0,building_yaw,0]))
    city = dict(schema='tarkov.coastal-city.design.v1',status='function-review-pending',units='meters',bounds=[500,720],north='negative-z',sourceImage='images/user-map.png',scaleAssumption='500x720m proposed; sketch has no stated scale',landPixels=land,shorelinePixels=shoreline,hillsPixels=hills,roads=[dict(id=i,widthMeters=w,pixelPath=p,points=[coord(v) for v in p]) for i,w,p in roads],buildings=buildings,specialBuildings=[dict(id=i,kind=k,position=coord(p),pixel=list(p),dimensionsMeters=[w,10 if k=='power_plant' else 4.4,d],assetId=a) for i,k,p,w,d,a in specials],checkpoints=[dict(id=f'CP{i+1}',position=coord(p),pixel=list(p),main=False,clearPassageMeters=5) for i,p in enumerate(checks)]+[dict(id='CP_MAIN',position=coord((690,333)),pixel=[690,333],main=True,clearPassageMeters=5)],spawns=spawns,exits=exits,scavs=scavs,tents=tents,raidDurationSeconds=1500,exitRules=dict(timeBasis='raid_elapsed_seconds',intervals='start-inclusive end-exclusive',closureDuringCountdown='reset extraction progress',countdownSeconds=8,closedIndicator='red light plus HUD next-open time',minimumSimultaneouslyOpen=2),runtimeIntegration=dict(applied=False,required=['Remove 500m hard-coded terrain and chunk bounds; support 500x720 bounds','Share shoreline collider and visible sea geometry','Replace IndustrialZone road and shell builders with the approved city manifest','Support facade/lobby/exploration collision and actual stairs','Replace all seven CampLocations tents AND the military POI tent; enlarge renderer culling bounds and revise vertex limit','Add multi-exit schedules to RaidScene, raid state and HUD; reset on closure','Retarget guards and patrol routes; reject player-near anchors','Retarget loot, vegetation, rescue actors and ending gate route','Update runtime asset manifest, asset copies, build and production-camera verification']))
    city['streetNetwork']=dict(style='orthogonal road-enclosed building blocks',gridAngleDegrees=street_angle,ordinaryRoadWidthMeters=7,arterialCount=1,arterialRoadWidthMeters=20,arterialRoute='CP_MAIN to harbour CP7',notes='Latest user directions replace the original radial spokes and ring road with a grid. The coastline, hills, landmarks and checkpoint identities remain design anchors.')
    city['blocks']=[]
    for u in range(-11,12):
        for v in range(-11,12):
            corners=[grid_point(u*82,v*74),grid_point((u+1)*82,v*74),grid_point((u+1)*82,(v+1)*74),grid_point(u*82,(v+1)*74)]
            if all(allowed(p) for p in corners):city['blocks'].append(dict(id=f'block_{u}_{v}',corners=[coord(p) for p in corners]))
    for road in city['roads']:road['sidewalkWidthMeters']=3 if road['widthMeters']>10 else 1.5
    for i,cp in enumerate(city['checkpoints']):
        cp['yaw']=building_yaw
        if i<8:cp['sourcePixel']=checkpoint_sources[i]
    for b in city['specialBuildings']:b['yaw']=building_yaw
    write('city-design.json',city)
    write('props.json',dict(schema='game-room.prop-manifest.v1',roomId=ROOM,generation=dict(provider='procedural-blender',apiModel=None,pricingSource=None,pricingVerifiedAt=None,creditsPerTexturedTask=0,hardCreditCeiling=0,maxChargedAttemptsPerAsset=2,exception='All requested architecture/low-poly props are authored locally. No Meshy submission or spend is authorized.'),assets=assets))
    write('room-layout.json',dict(schema='game-room.layout.v1',roomId=ROOM,units='meters',surfaces=[dict(id='land',kind='terrain',source='city-design.json#landPixels')],instances=instances,productionCamera=dict(location=[0,1.65,0],target=[0,1.65,-1],verticalFovDegrees=65)))
    write('room-brief.json',dict(schema='game-room.room-brief.v1',roomId=ROOM,family='gameplay-room',purpose='지도 기반 도시 레이드: 스폰, 탐색, 검문소 교전, 시간제 탈출',runtimeSurface='Project_Tarkov C++17/OpenGL 3.3; local source only until review',boundsMeters=[500,50,720],hero=dict(id='CP_MAIN',role='Readable eastern city gate and ending destination',reservedBoundsMeters=[18,8,24]),symmetry=dict(mode='none',order=1,appliesTo=[],exceptions=['Preserve the asymmetric coastline and eight checkpoint locations in the user map.']),circulation=dict(description='10m arterial spokes, 9m ring road, 5m checkpoint lane, 2.4m public entrances; house stair and door exceptions documented',minimumClearanceMeters=1.2),productionCamera=dict(viewport=[1920,1080],location=[0,1.65,0],target=[0,1.65,-1],verticalFovDegrees=65),performanceBudget=dict(maxSceneTriangles=450000,maxVLowBytes=32000000,maxHighTextureBytes=64000000),creditBudget=dict(maximumCredits=0,approvalRequired=True),environment=dict(type='none',identity='',source='',assignmentKey=''),artifacts=dict(floorPlan='plans/lower-room.png',reflectedCeilingPlan='plans/reflected-ceiling.png',planMetadata='plan-metadata.json',wallElevations=['plans/house-elevation.png'],visualTarget='images/asset-contact-sheet.png',openingContactSheet='masks/opening-contact-sheet.png')))
    brief=json.loads((OUT/'room-brief.json').read_text(encoding='utf-8'))
    brief['circulation']['description']='One 20m avenue CP_MAIN→harbour; 7m orthogonal local roads enclose dense blocks; sidewalks 3m/1.5m; 5m checkpoint lane and 2.4m public arrivals.'
    brief['symmetry']['exceptions']=['Coastline, hills and landmarks remain asymmetric; the urban grid is orthogonal to the single avenue. Checkpoints relocate to nearby true junctions with source marks retained.']
    write('room-brief.json',brief)
    coverage=['room-outline','cutouts','openings','exterior-apron','main-sign','ingress-props','floor-markers','barriers','columns','circulation','placed-features']
    write('plan-metadata.json',dict(schema='game-room.plan-metadata.v1',roomId=ROOM,style='monochrome-engineering',projectionSource='actual-meshes',layers=['lower-room','reflected-ceiling'],semanticLabelsOutsideImage=True,aiInspirationIncluded=False,aiInspirationReason='',coverage=coverage,notes='Source-mesh instances in the draft plan; roofs are separate from floor geometry. No functional runtime approval implied.'))
    openings=[]
    for aid,width,height,depth,sill,kind in [('shop_front',4,3,.25,0,'door'),('shop_rear',2.4,3,.25,0,'door'),('house_front',2.4,2.6,.25,0,'door'),('house_rear',2.4,2.6,.25,0,'door'),('house_room',1.2,2.35,.18,0,'door'),('house_window',2,1.4,.25,1.05,'window'),('tent_front',2.4,2.6,.04,0,'door'),('tent_rear',2.4,2.6,.04,0,'door')]:
        openings.append(dict(id=aid,kind=kind,widthMeters=width,heightMeters=height,depthMeters=depth,sillMeters=sill,wall=aid,destination='Public through-lobby' if aid.startswith('shop') else 'Explorable room/hall or tent central aisle',mask=f'masks/{aid}.png',cutter=f'masks/{aid}.json',approved=False))
    write('openings.json',dict(schema='game-room.opening-schedule.v1',roomId=ROOM,primaryArrival=dict(openingId='shop_front',exception='Interior residential room doors are 1.2m for a deliberate tactical chokepoint; public arrivals remain 2.4m or wider.'),openings=openings))
    reviews=json.loads((OUT/'milestone-reviews.json').read_text(encoding='utf-8'))
    reviews['function'].update(evidence=['city-design.json','images/asset-contact-sheet.png','plans/lower-room.png','masks/opening-contact-sheet.png'],strangestElement='Checkpoint booths and named landmark buildings remain review masses; final construction needs Form review.',notes='Awaiting human approval of the single avenue, orthogonal blocks, scale and draft assets. Procedural-only workflow has a deliberate zero-credit exception; stock Meshy validator cannot pass that exception.')
    write('milestone-reviews.json',reviews)
    report=json.loads((OUT/'final-report.json').read_text(encoding='utf-8'))
    report['postmortem']['remainingRisks']=['Function, Form and Runtime reviews pending; runtime unchanged.','Checkpoint booths and named landmark buildings remain review masses. Real runtime movement, combat and frame time are unverified.','Stock validator hard-requires paid Meshy pricing and budget even for procedural geometry; no fabricated pricing or approval.']
    write('final-report.json',report)
    # A ready-to-review proposal, explicitly not placed in Assets/Maps.
    lines=['LAYOUT 2','# DRAFT ONLY. Not loaded by the game; scale, roads and collision need approval.']
    for s in spawns: lines.append('poi spawn '+s['id']+' '+' '.join(map(str,s['position']))+' 0')
    for e in exits: lines.append('poi exit '+e['id']+' '+' '.join(map(str,e['position']))+' 0')
    for b in buildings: lines.append('poi building '+b['id']+' '+' '.join(map(str,b['position']))+f" {b['yaw']} {b['assetId']}")
    for c in city['checkpoints']: lines.append('poi '+('checkpoint_main' if c['main'] else 'checkpoint_minor')+' '+c['id']+' '+' '.join(map(str,c['position']))+' 0')
    for s in scavs: lines.append('poi enemy_spawn '+s['id']+' '+' '.join(map(str,s['position']))+' 0')
    lines.append('region city outskirts -250 -360 250 360')
    (OUT/'runtime/locations.proposed.layout').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(dict(buildings=len(buildings),spawns=len(spawns),exits=len(exits),checkpoints=len(checks)+1,scavs=len(scavs)),ensure_ascii=False))


if __name__=='__main__':
    main()
