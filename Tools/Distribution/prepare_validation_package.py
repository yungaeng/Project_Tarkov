"""Audit local release inputs and assemble a private validation ZIP; never build/run.

Uses the explicit runtime manifest, PE import tables and installed copyright
files. Does not approve distribution or copy Windows/Visual C++ system DLLs.
"""
import argparse
import hashlib
import json
import re
import shutil
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT/'Project_Tarkov/x64/Release'
ASSETS = ROOT/'Assets'
VCPKG = ROOT/'vcpkg_installed/x64-windows'
SYSTEM_DLLS = {
    'kernel32.dll', 'user32.dll', 'gdi32.dll', 'gdiplus.dll', 'shell32.dll', 'advapi32.dll',
    'ole32.dll', 'oleaut32.dll', 'comdlg32.dll', 'comctl32.dll', 'imm32.dll',
    'winmm.dll', 'version.dll', 'ntdll.dll', 'ws2_32.dll', 'bcrypt.dll',
    'shlwapi.dll', 'setupapi.dll', 'cfgmgr32.dll', 'dwmapi.dll', 'uxtheme.dll',
    'opengl32.dll', 'glu32.dll', 'xaudio2_9.dll', 'xaudio2_8.dll', 'ucrtbase.dll',
    'secur32.dll', 'rpcrt4.dll', 'crypt32.dll', 'wintrust.dll', 'powrprof.dll',
}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def relative(path):
    return path.relative_to(ROOT).as_posix()

def conversion_match(path, expected):
    if not path.is_file():
        return False
    if digest(path) == expected:
        return True
    # Match the original Windows export evidence without changing runtime bytes.
    # The authoritative runtime manifest and ZIP checks still use exact hashes.
    if path.suffix == '.txt':
        crlf = path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        return hashlib.sha256(crlf).hexdigest() == expected
    return False

def pe_imports(path):
    raw = path.read_bytes()
    pe = struct.unpack_from('<I', raw, 0x3c)[0]
    assert raw[:2] == b'MZ' and raw[pe:pe+4] == b'PE\0\0', path
    machine, sections = struct.unpack_from('<HH', raw, pe+4)
    assert machine == 0x8664, f'Expected x64 PE: {path}'
    optional_size = struct.unpack_from('<H', raw, pe+20)[0]
    optional = pe+24
    assert struct.unpack_from('<H', raw, optional)[0] == 0x20b
    image_base = struct.unpack_from('<Q', raw, optional+24)[0]
    directory = optional+112
    section_table = optional+optional_size
    def rva_offset(rva):
        for i in range(sections):
            virtual_size, address, size, offset = struct.unpack_from('<IIII', raw, section_table+i*40+8)
            if address <= rva < address+max(size, virtual_size):
                return offset+rva-address
        raise ValueError(f'Unmapped RVA {rva:x}: {path}')
    def string(rva):
        offset = rva_offset(rva)
        return raw[offset:raw.index(b'\0', offset)].decode('ascii').lower()
    result = []
    for index, stride in ((1, 20), (13, 32)):
        rva, size = struct.unpack_from('<II', raw, directory+index*8)
        if not rva:
            continue
        offset = rva_offset(rva)
        for pos in range(offset, offset+size, stride):
            values = struct.unpack_from('<'+'I'*(stride//4), raw, pos)
            if not any(values):
                break
            name = values[3] if index == 1 else values[1]
            if index == 13 and not (values[0] & 1):
                name -= image_base
            result.append(string(name))
    return sorted(set(result))

def installed_packages():
    data = (ROOT/'vcpkg_installed/vcpkg/status').read_text(encoding='utf-8')
    packages = {}
    for stanza in re.split(r'\n\s*\n', data):
        values = dict(line.split(': ', 1) for line in stanza.splitlines() if ': ' in line and not line.startswith(' '))
        if values.get('Architecture') == 'x64-windows' and 'Package' in values and 'Feature' not in values:
            packages[values['Package']] = values
    return packages

def main():
    global RELEASE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='.build/distribution-preflight-20261203')
    parser.add_argument('--release-dir', default='Project_Tarkov/x64/Release')
    parser.add_argument('--verification-evidence')
    args = parser.parse_args()
    RELEASE = (ROOT/args.release_dir).resolve()
    assert RELEASE.is_relative_to(ROOT), 'Release binaries must stay inside workspace'
    verification = None
    if args.verification_evidence:
        evidence_path = (ROOT/args.verification_evidence).resolve()
        assert evidence_path.is_relative_to(ROOT), 'Evidence must stay inside workspace'
        verification = json.loads(evidence_path.read_text(encoding='utf-8-sig'))
        assert verification['build_exit_code'] == 0
        assert verification['executable_sha256'] == digest(RELEASE/'Project_Tarkov.exe')
    output = (ROOT/args.output).resolve()
    assert output.is_relative_to(ROOT/'.build'), 'Output must stay inside workspace .build'
    output.mkdir(parents=True, exist_ok=True)
    stage = output/'package'
    assert not stage.exists(), 'Keep previous staged packages; choose a new output directory'
    manifest = json.loads((ASSETS/'RuntimeAssets.json').read_text(encoding='utf-8-sig'))
    issues, runtime = [], []
    for entry in manifest['files']:
        path = (ASSETS/entry['path']).resolve()
        assert path.is_relative_to(ASSETS), entry['path']
        if not path.is_file() or digest(path) != entry['sha256']:
            issues.append('Missing or changed runtime asset: '+entry['path'])
        runtime.append(entry)
    animations = json.loads((ASSETS/'Licenses/AnimationSources.json').read_text(encoding='utf-8-sig'))['records']
    motion_mismatches = [r['file'] for r in animations if not (ASSETS/r['file']).is_file() or digest(ASSETS/r['file']) != r['sha256']]
    issues.extend('Animation source hash mismatch: '+p for p in motion_mismatches)
    release_files = {p.name.lower(): p for p in RELEASE.iterdir() if p.suffix.lower() in ('.exe', '.dll')}
    queue = [release_files['project_tarkov.exe']]
    binaries, graph, system, vc_runtime = {}, {}, set(), set()
    while queue:
        binary = queue.pop()
        if binary.name.lower() in binaries:
            continue
        binaries[binary.name.lower()] = binary
        imports = pe_imports(binary)
        graph[binary.name] = imports
        for name in imports:
            if name in release_files:
                queue.append(release_files[name])
            elif re.match(r'^(msvcp|vcruntime|concrt|vcomp)\d', name):
                if re.search(r'\dd(?:_|\.)', name):
                    issues.append('Debug runtime import: '+name)
                vc_runtime.add(name)
            elif name in SYSTEM_DLLS or name.startswith(('api-ms-win-', 'ext-ms-win-')):
                system.add(name)
            else:
                issues.append(f'Unresolved non-system import: {binary.name} -> {name}')
    dll_records = []
    for name, path in binaries.items():
        if path.suffix.lower() == '.dll':
            reference = VCPKG/'bin'/path.name
            matches = reference.is_file() and digest(reference) == digest(path)
            if not matches:
                issues.append('Release DLL differs from installed release library: '+path.name)
            dll_records.append(dict(file=path.name, sha256=digest(path), installed_release_match=matches))
    notices = (ROOT/'Open_Source_Licenses.txt').read_text(encoding='utf-8-sig')
    normalized = ' '.join(notices.split())
    licenses = []
    for name, package in installed_packages().items():
        copyright_file = VCPKG/'share'/name/'copyright'
        if not copyright_file.is_file():
            issues.append('Installed package copyright file missing: '+name)
            continue
        copyright_text = copyright_file.read_text(encoding='utf-8-sig', errors='replace')
        extras = sorted(p for p in (VCPKG/'share'/name).rglob('*') if p.is_file() and p.name.lower() in ('notice','notice.txt'))
        licenses.append(dict(package=name, version=package.get('Version'),
                             source=relative(copyright_file), sha256=digest(copyright_file),
                             present_in_existing_combined_notices=' '.join(copyright_text.split()) in normalized,
                             notices=[relative(p) for p in extras]))
    assert not issues, '\n'.join(issues)
    # Record evidence gaps separately from binary/file integrity failures.
    evidence_gaps = []
    for name in sorted(p.name for p in (ASSETS/'Textures/Environment').iterdir() if p.is_dir()):
        source = ASSETS/'ArtSource/Environment/PolyHaven'/name
        if not source.is_dir() or not any(source.iterdir()):
            evidence_gaps.append(dict(category='environment-acquisition', asset=name,
                                      expected=relative(source), status='missing-local-acquisition-evidence'))
    vegetation = []
    for conversion in sorted((ASSETS/'Models/Vegetation').glob('*/conversion.json')):
        values = json.loads(conversion.read_text(encoding='utf-8-sig'))
        mismatches = [name for name, sha in values['files'].items()
                      if not conversion_match(conversion.parent/name, sha)]
        assert not mismatches, f'Vegetation conversion mismatch: {conversion}: {mismatches}'
        acquisition = ASSETS/'ArtSource/Vegetation/PolyHaven'/conversion.parent.name/'acquisition.json'
        vegetation.append(dict(asset=conversion.parent.name, verified_derivatives=len(values['files']),
                               original_crlf_evidence_files=[name for name, sha in values['files'].items()
                                                             if digest(conversion.parent/name) != sha],
                               source_blend_exists=(ROOT/values['source'].replace('\\', '/')).is_file(),
                               acquisition_record_exists=acquisition.is_file()))
        if not acquisition.is_file():
            evidence_gaps.append(dict(category='vegetation-acquisition', asset=conversion.parent.name,
                                      expected=relative(acquisition), status='missing-local-acquisition-record'))
    hideout_source = ASSETS/'ArtSource/Hideout/RealismReview/hideout-review.blend'
    if not hideout_source.is_file():
        evidence_gaps.append(dict(category='hideout-native-source', expected=relative(hideout_source),
                                  status='missing-notice-referenced-native-file'))
    evidence_gaps.append(dict(category='trader-portrait-provenance',
                              evidence='Assets/UI/README.md',
                              status='written-generation-record-exists-original-generation-files-outside-repository'))
    stage.mkdir()
    for entry in runtime:
        destination = stage/'Assets'/entry['path']
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ASSETS/entry['path'], destination)
    for path in binaries.values():
        shutil.copy2(path, stage/path.name)
    shutil.copy2(ROOT/'Open_Source_Licenses.txt', stage/'Open_Source_Licenses.txt')
    for entry in licenses:
        destination = stage/'Licenses/Software'/entry['package']
        destination.mkdir(parents=True)
        shutil.copy2(ROOT/entry['source'], destination/'copyright')
        for notice in entry['notices']:
            shutil.copy2(ROOT/notice, destination/Path(notice).name)
    for source, destination in [('docs/distribution/VALIDATION_README.txt', 'README.txt'),
                                ('docs/distribution/PLAYTEST_CHECKLIST.md', 'PLAYTEST_CHECKLIST.md')]:
        shutil.copy2(ROOT/source, stage/destination)
    if verification:
        shutil.copy2(evidence_path, stage/'validation-evidence.json')
    assets_mismatched = [e['path'] for e in runtime if digest(stage/'Assets'/e['path']) != e['sha256']]
    assert not assets_mismatched
    assert not any(p.name.lower() == 'saves' or p.suffix.lower() in ('.blend', '.pdb', '.fbx-backup') for p in stage.rglob('*'))
    inventory = [dict(path=p.relative_to(stage).as_posix(), bytes=p.stat().st_size, sha256=digest(p))
                 for p in sorted(stage.rglob('*')) if p.is_file()]
    package_manifest = dict(date='2026-12-03', kind='private-validation-preflight',
                            ready_for_distribution=False, build_performed=bool(verification),
                            build_performed_by_packager=False, game_executed=False,
                            executable_sha256=digest(RELEASE/'Project_Tarkov.exe'),
                            release_input=relative(RELEASE), verification=verification,
                            assets_manifest_sha256=digest(ASSETS/'RuntimeAssets.json'), files=inventory)
    (stage/'package-manifest.json').write_text(json.dumps(package_manifest, indent=2), encoding='utf-8')
    archive = output/'Project_Tarkov-20261203-preflight.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(stage).as_posix())
    with zipfile.ZipFile(archive) as z:
        for entry in inventory:
            assert hashlib.sha256(z.read(entry['path'])).hexdigest() == entry['sha256'], entry['path']
        assert json.loads(z.read('package-manifest.json')) == package_manifest
    report = dict(date='2026-12-03', runtime_assets=len(runtime), asset_mismatches=assets_mismatched,
                  animation_source_records=len(animations), animation_hash_mismatches=motion_mismatches,
                  pe_imports=graph, release_libraries=dll_records, software_licenses=licenses,
                  vc_runtime_required=sorted(vc_runtime), windows_imports=sorted(system),
                  archive=relative(archive), archive_bytes=archive.stat().st_size, archive_sha256=digest(archive),
                  archived_files=len(inventory)+1, zip_entries_verified=True, source_and_saves_excluded=True,
                  issues=issues, build_performed=bool(verification), build_performed_by_packager=False,
                  game_executed=False, ready_for_distribution=False,
                  release_input=relative(RELEASE), verification=verification,
                  provenance_gaps=evidence_gaps, vegetation_conversion_checks=vegetation,
                  import_audit_scope='Static normal/delay PE imports; dynamic loading and actual startup remain unverified',
                  remaining=['Normal gameplay and input measurement', 'Post-thong shader/animation runtime acceptance',
                             'Independent Windows execution and runtime install', 'Platform/region decision and user release approval',
                             'Provenance evidence gaps listed separately in docs/licenses/README.md'])
    (output/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('runtime_assets','animation_source_records','archive','archive_bytes','archive_sha256','archived_files','vc_runtime_required','issues')}, indent=2))

if __name__ == '__main__':
    main()
