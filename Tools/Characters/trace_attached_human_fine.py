from pathlib import Path
p=Path(r'F:/Git Repository/Project_Tarkov/Tools/Characters/build_attached_human_fourview.py')
code=p.read_text(encoding='utf-8').replace("OUT=ROOT/'Assets/ArtSource/Characters/ReferenceHuman20261211'","OUT=ROOT/'Assets/ArtSource/Characters/ReferenceHuman20261211/TraceStudy'")
code=code.replace('(gray[:1000,x0:x1]>.86)','(gray[:1000,x0:x1]>.96)')
exec(compile(code,str(p),'exec'))
print('ARM_SPANS',[(y,spans('Front',y)) for y in [210,226,249,260,280,300,314,347,369,393,417,441,459,475]],flush=True)
