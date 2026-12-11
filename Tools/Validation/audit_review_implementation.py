"""Static source/registration/data audit only. Never builds or runs the game."""
from pathlib import Path
import json
import hashlib
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Project_Tarkov/src"
errors = []
counts = {}
def require(condition, message):
    if not condition:
        errors.append(message)

ns = {"m": "http://schemas.microsoft.com/developer/msbuild/2003"}
project = ET.parse(SRC / "Project_Tarkov.vcxproj")
registered = set()
for tag in ("ClCompile", "ClInclude"):
    for node in project.findall(f".//m:{tag}[@Include]", ns):
        path = node.attrib["Include"].replace("\\", "/")
        require((SRC / path).is_file(), f"Missing project file: {path}")
        registered.add(path)
for path in SRC.rglob("*.cpp"):
    require(path.relative_to(SRC).as_posix() in registered, f"Unregistered source: {path.relative_to(SRC)}")
counts["registered_cpp"] = len(list(SRC.rglob("*.cpp")))

# Local include and delimiter audit; this is not a compiler/type check.
def delimiters(source):
    pattern = r'R"([^ ()\\\t\r\n]*)\(.*?\)\1"|//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    stripped = re.sub(pattern, "", source, flags=re.S)
    stack = []
    pairs = {")": "(", "]": "[", "}": "{"}
    for char in stripped:
        if char in "([{":
            stack.append(char)
        elif char in pairs:
            if not stack or stack.pop() != pairs[char]:
                return False
    return not stack

for path in list(SRC.rglob("*.h")) + list(SRC.rglob("*.cpp")):
    source = path.read_text(encoding="utf-8-sig")
    require(delimiters(source), f"Unbalanced source delimiters: {path.relative_to(SRC)}")
    for include in re.findall(r'^\s*#include\s+"([^"]+)"', source, re.M):
        if "/" in include or "\\" in include:
            require((path.parent / include.replace("\\", "/")).is_file(), f"Missing local include: {path.name}: {include}")

scripts = {}
for path in (ROOT / "Assets/Dialogue").glob("*.dlg"):
    source = path.read_text(encoding="utf-8-sig")
    nodes = re.findall(r"^node\s+(\S+)", source, re.M)
    require(len(nodes) == len(set(nodes)), f"Duplicate dialogue node: {path.name}")
    for target in re.findall(r"(?:->\s*|^\s*goto\s+)([^\s]+)", source, re.M):
        if target.startswith("@"):
            require(target in {"@end", "@gift", "@quest", "@invite", "@switch", "@ending"}, f"Unknown followup: {path.name}: {target}")
        elif target.endswith("?"):
            require(any(n.startswith(target[:-1] + "_") for n in nodes), f"Missing dialogue group: {path.name}: {target}")
        else:
            require(target in nodes, f"Missing dialogue target: {path.name}: {target}")
    scripts[path.stem] = set(nodes)
counts["dialogue_nodes"] = sum(len(nodes) for nodes in scripts.values())

people = ["seoyun", "jia", "narin"]
events = []
for line in (ROOT / "Assets/Dialogue/events.layout").read_text(encoding="utf-8").splitlines():
    if not line or line.startswith("#"):
        continue
    row = line.split()
    require(len(row) == 8 and row[0] == "event", f"Invalid event row: {line}")
    if len(row) != 8:
        continue
    _, event_id, person, bit, minimum, maximum, flag, node = row
    person, bit, minimum, maximum = map(int, (person, bit, minimum, maximum))
    require(0 <= person < 3 and 0 <= bit < 32 and -10 <= minimum <= maximum <= 10, f"Invalid event bounds: {event_id}")
    require(node in scripts[people[person]], f"Missing event entry: {event_id}: {node}")
    events.append(event_id)
require(len(events) == len(set(events)), "Duplicate event IDs")
counts["relationship_events"] = len(events)

poi = []
regions = []
for line in (ROOT / "Assets/Maps/IndustrialZone/locations.layout").read_text(encoding="utf-8").splitlines():
    row = line.split()
    if not row or row[0].startswith("#"):
        continue
    if row[0] == "LAYOUT":
        require(row == ["LAYOUT", "2"], "Wrong layout version")
    elif row[0] == "poi":
        require(len(row) in (7, 8), f"Invalid POI: {line}")
        poi.append(row)
    elif row[0] == "region":
        require(len(row) == 7, f"Invalid region: {line}")
        regions.append(row)
    else:
        errors.append(f"Unknown map record: {line}")
require(sum(p[1] == "checkpoint_main" for p in poi) == 1, "Main checkpoint count")
require(len({p[2] for p in poi}) == len(poi), "Duplicate POI IDs")
for kind in ("spawn", "exit", "enemy_spawn"):
    require(any(p[1] == kind for p in poi), f"Missing {kind}")
counts.update(poi=len(poi), regions=len(regions), spawns=sum(p[1] == "spawn" for p in poi))
for line in (ROOT / "Assets/Maps/Hideout/room.layout").read_text(encoding="utf-8").splitlines():
    row = line.split()
    if not row or row[0].startswith("#"):
        continue
    require(len(row) == 7, f"Invalid furniture: {line}")
    require((ROOT / "Assets/Maps/Hideout/Prefabs" / f"{row[0]}.parts").is_file(), f"Missing furniture prefab: {row[0]}")

# Changes must keep replay effects gated and obsolete scene/modal interfaces gone.
session = (SRC / "Game/Dialogue/DialogueSession.cpp").read_text(encoding="utf-8")
require("if(replayMode)return;" in session, "Replay can execute effects")
require("if(replayMode && IsSpecialTarget(target))" in session, "Replay can execute followups")
renderer = (SRC / "Graphics/Renderer.cpp").read_text(encoding="utf-8")
require("glIsEnabled" not in renderer and "glGetBooleanv" not in renderer, "Per-draw GL queries remain")
require("EndFrame" not in renderer, "Alternate presentation path remains")
counts["runtime_portraits"] = len(list((ROOT / "Assets/Dialogue/Portraits").glob("*.png")))
manifest = json.loads((ROOT / "Assets/RuntimeAssets.json").read_text(encoding="utf-8-sig"))
for entry in manifest["files"]:
    path = ROOT / "Assets" / entry["path"]
    require(path.is_file(), f"Missing runtime asset: {entry['path']}")
    if path.is_file():
        require(path.stat().st_size == entry["bytes"] and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"],
                f"Runtime manifest mismatch: {entry['path']}")
counts["runtime_files"] = len(manifest["files"])
scene = (SRC / "Scene/SceneManager.cpp").read_text(encoding="utf-8")
require(scene.index("candidate->Init()") < scene.index("candidate->Render()") < scene.index("candidate->CommitLoad()") < scene.index("currentScene->Shutdown()"),
        "Scene commit order changed")
# Static contracts for the five requested design corrections (not runtime tests).
base=(SRC / "Game/World/GameplayScene.h").read_text(encoding="utf-8")
for forbidden in ("CombatSystem", "LootSystem", "RaidStatus", "TradeSession", "UpdateHideout", "FinishRaid"):
    require(forbidden not in base, f"Scene-specific ownership remains in base: {forbidden}")
require("TakeResult" in session and "effectHandler" not in session, "Dialogue result boundary missing")
checkpoint=(SRC / "Game/Raid/Checkpoint.cpp").read_text(encoding="utf-8")
require("endingPath.Complete()" in checkpoint and "endingPath.Arrive" in checkpoint and "EndingPhase::Blocked" in checkpoint,
        "Ending arrival/block handling missing")
route=[line.split() for line in (ROOT / "Assets/Maps/IndustrialZone/checkpoint.route").read_text(encoding="utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#")]
require(route[0]==["ROUTE","1"] and 2<=len(route)-1<=64,"Invalid ending route")
require(all(len(row)==4 and row[0]=="point" for row in route[1:]),"Invalid route point")
city=[line.split() for line in (ROOT / "Assets/Maps/IndustrialZone/city.layout").read_text(encoding="utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#")]
require(city[0]==["CITY","1"],"Invalid city header")
require(all(len(row)==7 and row[0]=="block" for row in city[1:]),"Invalid city block")
require(len({row[1] for row in city[1:]})==len(city)-1,"Duplicate city block")
counts.update(ending_route_points=len(route)-1,city_groups=len(city)-1)
require({"Maps/IndustrialZone/checkpoint.route","Maps/IndustrialZone/city.layout"}.issubset({entry["path"] for entry in manifest["files"]}),"Route/city missing from runtime packaging")
report = {"scope": "static source, XML registration and asset references; no compile/test/game execution", "counts": counts, "errors": errors}
destination = ROOT / ".build/review-checklist-20261211/static-audit.json"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
raise SystemExit(bool(errors))

