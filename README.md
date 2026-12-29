# Toadstool Isle

A floating fantasy island, modelled in Blender with Python and shown live in the browser with three.js.

[![Toadstool Isle](media/toadstool-isle.jpg)](https://wtfdivyanshh.github.io/toadstool-isle/)

**[Explore it live](https://wtfdivyanshh.github.io/toadstool-isle/)** · **[Watch the 1-minute fly-through](media/toadstool-isle.mp4)**

## What's on the island

A giant mushroom tower with balconies and a spiral stair, a shingled cliff village, a lookout hut, puffy green and autumn trees, a waterfall that spills off the edge, a rope bridge, a stone arch bridge, a dock, a market stall and a few villagers.

- Drag to orbit, scroll or pinch to zoom, arrow keys to turn
- Six fly-to views
- Day, sunset and night

## Run it yourself

No build step. Serve the folder and open the address it shows:

```
git clone https://github.com/wtfdivyanshh/toadstool-isle.git
cd toadstool-isle
npx serve
```

## Change the island

| Path | What it is |
| --- | --- |
| `index.html`, `main.js` | The page and the three.js scene: light, water, wind, clouds, particles |
| `island-model.json` | The compressed model that the page loads |
| `blender/build_island.py` | Builds the whole island: cliff heights, paths, huts, trees, colours |
| `blender/lib.py` | The modelling toolkit behind it |
| `blender/toadstool-isle.blend` | The finished scene, lit, with a camera |

To rebuild after editing the script:

```
cd blender
pip install bpy scipy
npm install
npm run build
```

That writes `island.blend` and a fresh `../island-model.json`.
