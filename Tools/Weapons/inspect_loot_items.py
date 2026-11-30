"""Static asset/source inspection only; no compilation or game execution."""
from pathlib import Path
import sys, json, hashlib, re
import xml.etree.ElementTree as ET
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from png_rgba import read
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Assets/ArtSource/Items/FieldSupplies'
report=json.loads((OUT/'provenance.json').read_text(encoding='utf-8'))
stats={}
for name,expected in report['files'].items():
 path=ROOT/'Assets/Models/Items'/name
 assert hashlib.sha256(path.read_bytes()).hexdigest()==expected,name
 if path.suffix!='.obj':continue
 vertices=[];normals=[];uv=[];faces=[]
 for line in path.read_text().splitlines():
  f=line.split()
  if not f:continue
  if f[0]=='v':vertices.append(list(map(float,f[1:4])))
  elif f[0]=='vn':normals.append(list(map(float,f[1:4])))
  elif f[0]=='vt':uv.append(list(map(float,f[1:3])))
  elif f[0]=='f':faces.append([list(map(int,t.split('/'))) for t in f[1:]])
 v=np.array(vertices);n=np.array(normals);assert np.isfinite(v).all() and np.isfinite(n).all()
 assert np.allclose(np.linalg.norm(n,axis=1),1,atol=.002)
 flipped=0
 for face in faces:
  assert len(face)==3
  for a,b,c in face:assert 0<a<=len(v) and 0<b<=len(uv) and 0<c<=len(n)
  points=v[[i[0]-1 for i in face]];normal=np.cross(points[1]-points[0],points[2]-points[0])
  assert np.linalg.norm(normal)>1e-14,(name,face,np.linalg.norm(normal))
  flipped+=int(np.dot(normal,n[[i[2]-1 for i in face]].sum(0))< -np.linalg.norm(normal)*.01)
 assert not flipped,(name,flipped)
 stats[name]={'triangles':len(faces),'finite':True,'indices_valid':True,'normal_winding_consistent':True,'bounds':[v.min(0).tolist(),v.max(0).tolist()]}
atlas=read(ROOT/'Assets/UI/items.png');before=read(ROOT/'Assets/_Archive/Items/BeforeFieldSupplies-2026-11-21/items.png')
assert atlas.shape==before.shape
h,w=atlas.shape[:2];mask=np.zeros((h,w),bool)
for cell,name in ((0,'Bandage'),(1,'WaterBottle'),(2,'AmmoTin')):
 l=cell*w//4;r=(cell+1)*w//4;b=h//4
 mask[:b,l:r]=True;tile=atlas[:b,l:r];ys,xs=np.nonzero(tile[:,:,3]>8)
 assert xs.min()>1 and xs.max()<r-l-2 and ys.min()>1 and ys.max()<b-2
 assert (tile[:,:,3]==0).any()
 source=read(OUT/f'renders/inventory-{name}.png');source[source[:,:,3]==0,:3]=0
 assert np.array_equal(tile,source)
assert np.array_equal(atlas[~mask],before[~mask])
catalog=(ROOT/'Project_Tarkov/src/Core/AssetCatalog.h').read_text(encoding='utf-8')
assert all((ROOT/'Assets'/m[1]).exists() for m in re.finditer(r'=\s*"([^"\n]+)"',catalog))
ET.parse(ROOT/'Project_Tarkov/src/Project_Tarkov.vcxproj')
header=(ROOT/'Project_Tarkov/src/Game/Inventory/Inventory.h').read_text(encoding='utf-8')
ids=re.search(r'enum class ItemType\s*\{([^}]+)',header)[1].split(',')
assert ids[16].strip()=='RemovedFood' and ids[17].strip()=='Hotpants'
assert not any('ItemType::Food' in p.read_text(encoding='utf-8') for p in (ROOT/'Project_Tarkov/src').rglob('*') if p.suffix in ('.h','.cpp'))
result={'verification':'Static asset/source inspection only; no game build/tests/run',
        'meshes':stats,'hashes_match':True,'atlas_only_cells_0_1_2_changed':True,
        'transparent_icons_unclipped':True,'catalog_paths_present':True,'project_xml_parsed':True,
        'retired_id_16_reserved':True,'hotpants_id_17_preserved':True,
        'food_active_references_removed':True,'runtime_approval':'pending'}
(OUT/'review/static-audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='meshes'},indent=2))
