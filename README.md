# Toadstool Isle

An interactive floating island that runs in the browser. Modelled procedurally in Blender, rendered in real time with three.js.

[**Live demo**](https://wtfdivyanshh.github.io/toadstool-isle/) &nbsp;·&nbsp; [**Video**](https://wtfdivyanshh.github.io/toadstool-isle/media/toadstool-isle.mp4)

[![Toadstool Isle in daylight](site/media/toadstool-isle.jpg)](https://wtfdivyanshh.github.io/toadstool-isle/)

| | |
| :---: | :---: |
| ![The waterfall and stone bridge](docs/images/waterfall.jpg) | ![The cliff village](docs/images/village.jpg) |
| ![The rope bridge at sunset](docs/images/sunset.jpg) | ![The island at night](docs/images/night.jpg) |

## Features

- About 1.2 million triangles, generated from a single Python script and compressed to an 11 MB download
- Day, sunset and night lighting with smooth transitions
- Animated water, wind, clouds, hot-air balloons, birds, chimney smoke and fireflies
- Six camera viewpoints, plus free orbit and zoom on mouse, touch and keyboard
- Lowers its resolution automatically on slower devices, and respects reduced-motion settings

## Controls

| Action | Mouse | Touch | Keyboard |
| --- | --- | --- | --- |
| Orbit | Drag | Drag | Left and right arrows |
| Zoom | Scroll | Pinch | |
| Pan | Right-drag | Two-finger drag | |

## Getting started

The site is static and has no build step.

```bash
git clone https://github.com/wtfdivyanshh/toadstool-isle.git
cd toadstool-isle
npx serve site
```

## Project structure

```
toadstool-isle/
├── site/                     The website, deployed to GitHub Pages
│   ├── index.html
│   ├── main.js               Scene, lighting, shaders, camera and controls
│   ├── assets/               Compressed island model
│   ├── lib/                  meshoptimizer decoder (third party)
│   └── media/                Video and preview image
├── blender/                  Model source
│   ├── build_island.py       Generates the island
│   ├── modelkit.py           Procedural modelling helpers
│   ├── pack.mjs              Compresses the model for the web
│   └── toadstool-isle.blend  Generated scene, ready to open in Blender
└── docs/images/              README screenshots
```

## Rebuilding the model

Requires Python 3.13 and Node.js.

```bash
cd blender
pip install -r requirements.txt
npm install
npm run build
```

This regenerates `toadstool-isle.blend` and `site/assets/island-model.json`. Terrain heights, paths, buildings, trees and colours are all defined in `build_island.py`.

## Deployment

GitHub Pages serves the `gh-pages` branch, which holds the contents of `site/`. To publish changes from `main`:

```bash
git fetch origin
git push origin $(git commit-tree main:site -p origin/gh-pages -m "Deploy site"):gh-pages
```

## Credits

Built with [Blender](https://www.blender.org), [three.js](https://threejs.org), [glTF Transform](https://gltf-transform.dev) and [meshoptimizer](https://github.com/zeux/meshoptimizer).

## License

Released under the [MIT License](LICENSE). The decoder in `site/lib/` is part of meshoptimizer, © Arseny Kapoulkine, also under the MIT License.
