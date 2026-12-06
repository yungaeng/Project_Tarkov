import bpy, traceback
from pathlib import Path
out=Path(r'F:\Git Repository\Project_Tarkov\Assets\ArtSource\Characters\ProjectedFive\04_Medic_Bald')
try:
    bpy.ops.preferences.addon_enable(module='blender_mcp')
    bpy.ops.blendermcp.start_server()
    (out/'connection-status.txt').write_text('connected',encoding='utf-8')
except Exception:
    (out/'connection-status.txt').write_text(traceback.format_exc(),encoding='utf-8')
