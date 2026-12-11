# Runtime UI style — 2026-12-11

Current inventory atlas `items.png` is **4 columns × 5 rows**, 256 px cells,
1024×1280 RGBA. Cells 0–17 follow `ItemType` IDs; the last two cells are empty.
`InventoryUi::Picture` uses quarter-width and fifth-height UVs for every item,
including Food and Hotpants. Earlier 4×4 photograph documentation below is history.

Icons use runtime OBJ or TKCHAR08 equipment geometry and its palettes, with the
same orthographic lighting and transparent backgrounds. Backpack geometry mirrors
`CharacterVisual::CreateBackpackShell` and its main pockets; Food uses the existing
UI ration silhouette because no dedicated world mesh exists. These two are
reconstructed representations; the character and weapon geometry is unchanged.
Sources and per-cell provenance: `../ArtSource/UI/RuntimeStyle20261211/`.
Rebuild with `Tools/UI/render_runtime_icons.py` in background Blender, then
`Tools/UI/PackRuntimeUi.ps1`. Packing uses explicit pixel units to avoid DPI scaling.

`main_menu.png` and `loading.png` blend simplified game environment forms with the
existing traders' muted PC-98 illustration palette and dithered shading.
The startup button is drawn in code with the same flat olive panel, thin border,
and hover accent as the inventory; `start_button.png` is a legacy unused asset.
The three original trader portrait PNGs are unchanged.

Dialogue portraits live in `../Dialogue/Portraits/`: five adult identities,
six faces each (`neutral`, `smile`, `worry`, `angry`, `sad`, `shy`). They have no
default outfit and use a face/neck/bare-shoulder crop above the chest.
Current dialogue scripts automatically use seoyun (medic), jia (engineer), and
narin (trainer). Survivor and merchant sets are prepared for future dialogue;
they do not replace the trading portraits. `PackRuntimeUi.ps1 -Portraits` crops
the 3×2 source sheets without repainting or removing their alpha. Portrait PNGs
are included in the MSBuild runtime copy list.

Generation used built-in image_gen. Exact prompts and identity reference roles
are saved in `../ArtSource/UI/RuntimeStyle20261211/generation-prompts.json`.
Previous menu/loading/icon assets are backed up in `.build/ui-style-20261211/`.

# Previous inventory item photographs (superseded)

Asset: `items.png`. Initially created 2026-11-03 with the built-in `image_gen` tool. On **2026-12-03**, underwear cells 5, 6 and 15 (zero-based) were replaced with direct renders of the actual runtime garment meshes and equipment palettes: female inner top, corrected female thong, and unchanged male trunks. They are not AI reinterpretations or product-photo references.

Current source: [render manifest](../ArtSource/UI/UnderwearMeshIcons20261203/render-manifest.json), [atlas application](../ArtSource/UI/UnderwearMeshIcons20261203/atlas-manifest.json), and `icons.blend` in the same folder. `Tools/UI/render_underwear_icons.py` extracts actual runtime triangle positions and UVs; `PackMeshUnderwearIcons.ps1` packs the three rendered tiles under Windows PowerShell 5.1. Pixel changes outside these three cells are zero; item order and quarter-cell UVs are preserved. The earlier generic briefs generation under `UnderpantsIcon20261203/` is superseded history, absent from the current runtime atlas. Local audit backups remain under `.build/`, outside runtime copy paths. Debug/Release copies and `Assets/RuntimeAssets.json` were updated; final package verification remains pending.

The atlas is an equal 4×4 grid. Cells follow the numeric ItemType order: bandage, water, ammo, shirt; trousers, sports bra, underpants, vest; helmet, backpack, boots, rifle; rifle magazine, pistol, pistol magazine, unused. UI uses normalized quarter-cell UV coordinates. The background is intentionally opaque charcoal; do not enable alpha-cutout processing.

Original generation prompt (historical):

> Use case: product-mockup. Game inventory texture atlas, square 4 by 4 EXACT equal cell grid, no borders, no text. Each object centered fully inside its own cell with generous 15% margins. Realistic detailed isolated studio product photographs, dark charcoal background uniform. Row 1: rolled medical gauze bandage; clear water bottle blue cap; cluster of brass rifle cartridges; multicam combat long sleeve shirt. Row 2: multicam combat trousers; black sports bra garment; black underwear garment; multicam short tactical plate carrier vest. Row 3: multicam ballistic helmet; olive tactical backpack; pair of black combat boots; modern black AK style rifle horizontal. Row 4: curved black rifle magazine; black semiautomatic pistol horizontal; straight black pistol magazine; empty cell. No people, no symbols or icons. Consistent soft studio lighting, realistic fabric metal plastic textures.

Retired edit prompt (historical; no longer describes the current tile):

> Edit image 1 inventory atlas only at row 2 column 3: replace black underwear with the garment in image 2 reference, black thin string thong with triangular front, product only no person. Keep EXACT 4x4 grid positions and all other 14 item photographs unchanged. Same dark charcoal background and detailed realistic product rendering. No text.

The photographs are inventory representations, not exact renders of the existing game meshes. The character underwear mesh is unchanged by this atlas edit.

## Trader portraits

`trader_weapon.png`, `trader_medical.png`, and `trader_gear.png` are square pixel-art portraits displayed in the hideout stairwell trading panel. All three share the weapon trader's coarse 16-bit PC-98-style dots, limited palette, dithered stipple shading, chunky outlines, and stepped pixel edges. Each trader has a serious, unsmiling expression. The weapon trader is an older male arms dealer; the gear trader is an adult female clothing/kit trader. The medical trader is an adult woman in her early twenties, with a Bronya-inspired cool silver palette, realistic loose shoulder-length hair, and a Korean digital-camouflage field medic uniform with a red-cross armband. Her open jacket frames a low-neck black lace-trimmed top. Each portrait keeps a supply-room background suited to its trader's inventory.

The final portraits were generated and refined with the built-in `image_gen` tool on 2026-11-13. They are runtime assets; source generation files remain outside the repository.
