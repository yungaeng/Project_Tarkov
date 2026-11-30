"""Verify acquired CC0 provenance, indexed runtime meshes and copied game assets."""
from pathlib import Path
import hashlib,json,struct,math
ROOT=Path(__file__).resolve().parents[2]
assets=ROOT/'Assets'
copied=ROOT/'Project_Tarkov/x64/Debug/Assets'
def digest(path,algorithm='sha256'):
    h=hashlib.new(algorithm)
    with path.open('rb') as source:
        for chunk in iter(lambda:source.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
report={'models':{},'acquired_files':0,'copied_files':0}
def matches_record(path,expected):
    if digest(path)==expected:
        return True
    # The Windows exporter recorded CRLF manifests; Git stores their LF form.
    if path.suffix=='.txt':
        canonical=path.read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        return hashlib.sha256(canonical).hexdigest()==expected
    return False
for directory in (assets/'Models/Vegetation').iterdir():
    record=json.loads((directory/'conversion.json').read_text(encoding='utf8'))
    for name,expected in record['files'].items():
        path=directory/name
        assert matches_record(path,expected), f'Runtime hash mismatch: {path}'
        target=copied/path.relative_to(assets)
        assert target.is_file() and digest(target)==digest(path), f'Game copy differs: {target}'
        report['copied_files']+=1
    for binary in directory.glob('*.bin'):
        data=binary.read_bytes();nv,ni=struct.unpack_from('<II',data)
        assert nv and ni and ni%3==0 and len(data)==8+nv*32+ni*4
        for vertex in struct.iter_unpack('<8f',data[8:8+nv*32]):
            assert all(math.isfinite(v) for v in vertex)
            assert .9<sum(v*v for v in vertex[3:6])<1.1, f'Invalid normal in {binary}'
        assert max(struct.unpack_from(f'<{ni}I',data,8+nv*32))<nv
    report['models'][directory.name]=[l['triangles'] for l in record['lods']]
for base in [assets/'ArtSource/Vegetation/PolyHaven',assets/'ArtSource/Environment/PolyHaven']:
    for manifest in base.glob('*/acquisition.json'):
        record=json.loads(manifest.read_text(encoding='utf-8-sig'))
        assert record['license']=='CC0-1.0'
        for file in record['files']:
            path=manifest.parent/file['path'] if 'path' in file else assets/'Textures/Environment'/record['asset']/(file['map']+'.jpg')
            assert digest(path)==file['sha256'], f'Acquisition hash mismatch: {path}'
            assert digest(path,'md5')==file['md5']
            report['acquired_files']+=1
            if 'map' in file:
                assert digest(copied/path.relative_to(assets))==file['sha256']
                report['copied_files']+=1
runtime=list((assets/'Shaders').glob('*.vs'))+list((assets/'Shaders').glob('*.fs'))
runtime+=list((assets/'Textures/Environment').glob('**/*.jpg'))
runtime+=[assets/'UI'/name for name in ['loading.png','main_menu.png','start_button.png']]
for path in runtime:
    assert digest(copied/path.relative_to(assets))==digest(path), f'Game copy differs: {path}'
    report['copied_files']+=1
for name in ['VEGETATION_NOTICES.txt','ENVIRONMENT_NOTICES.txt','CC0-1.0.txt']:
    assert digest(copied/'Licenses'/name)==digest(assets/'Licenses'/name)
report['status']='passed'
out=ROOT/'.build/recovery-graphics-20261130/asset-audit.json'
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report,indent=2))
