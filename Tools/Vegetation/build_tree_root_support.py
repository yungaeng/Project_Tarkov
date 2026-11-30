"""Derive reusable lower-root support profiles from both actual CC0 tree LODs."""
import struct,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[2];base=root/'Assets/Models/Vegetation'
profiles={};hashes={}
for name in ['pine_tree_01','tree_small_02']:
    cells={}
    for path in sorted((base/name).glob('lod*.bin')):
        data=path.read_bytes();nv=struct.unpack_from('<I',data)[0];hashes[str(path.relative_to(root))]=hashlib.sha256(data).hexdigest()
        for v in struct.iter_unpack('<8f',data[8:8+nv*32]):
            if v[1]>.02:continue
            cell=round(v[0]/.005),round(v[2]/.005)
            if cell not in cells or v[1]<cells[cell][1]:cells[cell]=v[:3]
    profiles[name]=list(cells.values())
lines=['#pragma once','#include "RaidTerrain.h"','// Generated from both tree LODs; see build_tree_root_support.py.','namespace TreeRootSupport {']
for name,values in profiles.items():
    key='Pine' if name.startswith('pine') else 'Broadleaf'
    lines.append('inline const std::array<glm::vec3,%d>& %s() {'%(len(values),key))
    lines.append('static const std::array<glm::vec3,%d> points{{'%len(values))
    for v in values:lines.append('{'+','.join(f'{p:.9f}f' for p in v)+'},')
    lines.append('}};return points;}')
lines.extend(['inline float Base(glm::vec3 p,float height,bool pine,float yaw) {',
'float base=RaidTerrain::Height(p.x,p.z);const float angle=glm::radians(yaw),c=std::cos(angle),s=std::sin(angle);',
'auto sample=[&](const auto& points){for(auto v:points)for(float dx:{-.0025f,.0025f})for(float dz:{-.0025f,.0025f}) {',
'float x=(v.x+dx)*height,z=(v.z+dz)*height;',
'float ground=RaidTerrain::Height(p.x+c*x+s*z,p.z-s*x+c*z);',
'if(std::isfinite(ground))base=(std::min)(base,ground-v.y*height);',
'}};',
'if(pine)sample(Pine());else sample(Broadleaf());return base-.045f;',
'}','}'])
(root/'Project_Tarkov/src/Game/World/TreeRootSupport.h').write_text('\n'.join(lines)+'\n',encoding='utf8')
out=root/'Assets/ArtSource/Environment/RaidTerrainReview/root-support.json'
out.write_text(json.dumps({'sourceHashes':hashes,'profileCounts':{k:len(v) for k,v in profiles.items()},'rootBandNormalizedHeight':.02,'cellWidth':.005,'soilInsetMeters':.045,'method':'Minimum support over lower-root footprint from both actual mesh LODs, transformed by height and yaw.'},indent=2),encoding='utf8')
print({k:len(v) for k,v in profiles.items()})
