# Little Acre · Spring pixel-art set

Original artwork created for this project. Terrain, props, UI and player-farmer frames use 32×32 RGBA pixels without antialiasing. Twelve original NPCs use native 32×48 frames and are included in the runtime atlas and downloadable pack.

- 8 sparse meadow grass variants, sharing one base color to avoid checkerboard seams.
- 64 connected autotiles: 16 cardinal-neighbor masks each for path, dry soil, wet soil and water. Bits: north=1, east=2, south=4, west=8.
- 64 farmer frames: four clothing palettes × four directions × four-frame walk sequence. Frame 0 is also the idle pose. Character feet anchor at the bottom center.
- Cottage: 16 tiles assembled into 128×128. Oak and apple tree: six tiles each assembled into 64×96.
- Props, flowers, mushrooms, fences, reeds, lily, ripples, tools, item icons and three crop art stages. Mature-crop art is included as a resource; automatic crop growth is not implemented.
- Scene images and a contact-sheet preview are in frontend/public/art. That folder also contains a filterable gallery and downloadable asset pack.

## Editing and regeneration

Install Pillow in your art tooling environment, then run from the repository root:

    python webui/art/generate_assets.py

Output: frontend/src/assets/farm-atlas.png, the Phaser atlas JSON, assemblies.json, individual tiles, UI icons, and gallery previews. The atlas uses 1px edge extrusion around each frame to prevent texture bleeding at scaled coordinates. No new runtime dependency is required.

The source defines a warm earth / sage / straw / soft teal palette. Edit drawing functions to change assets; the preview and game share these same images. Game art and UI use nearest-neighbor rendering and integer camera zoom.

## Visual study

- Stardew Valley official media: https://www.stardewvalley.net/media/ — scene readability, warm roofs and vegetation layering.
- Sprout Lands by Cup Nooble: https://cupnooble.itch.io/sprout-lands-asset-pack — restrained pastel palette and readable small props.
- Fields of Mistria official screenshots: https://www.fieldsofmistria.com/ — coordinated world colors and scenery silhouettes.

These were visual references only. No source-game images, sprites, tilesets or extracted resources are included. Current packaged PNGs are drawn by generate_assets.py. NPC drawing modules and character previews are part of the active art source.

## Top-down detail refinement

The existing 32px grid, frame names, assembly sizes and scene placement are preserved. The cottage now has staggered shingle faces, inset window/door details and a stone footing. Trees and bushes share overlapping leaf clusters with cool undersides and warm highlights. Farmer frames retain their straw hats and four clothing palettes, with clearer sleeves, apron pockets and boots. Quieter meadow colors separate these silhouettes from the ground; shoreline bands separate bank, sand and shallow water.

Before/after images and a short visual review are in `reviews/topdown-refinement/`. These review images are separate from the runtime asset pack.

## NPC art redesign

The NPC art source, four-direction previews, and twelve-character gallery are included in the active pack. Run `generate_assets.py` to regenerate terrain, farmers, NPCs, props, atlas data, and the downloadable pack. Each NPC has native 32×48 frames with four directions and four walk poses.

Character sheets and notes are under `frontend/public/art/characters/`; the runtime roster is registered in `npc/behavior.py` and `webui/main.py`.


## Plank perimeter wall

Run `python webui/art/generate_wood_wall.py` from the project root to regenerate `frontend/src/assets/wood-wall.png` and its public preview. This original 224×48 RGBA sheet contains two 32×48 frontal plank panels, one side module and four dedicated corner caps (NW, NE, SW, SE). Corner boards end at the post; cropped side modules meet without overlapping the columns. Center posts join the four corners; source pixels use the existing warm wood palette and no antialiasing. The independent generator preserves the terrain and character atlas.
