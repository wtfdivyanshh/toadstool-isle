import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { quantize, dedup, prune, weld } from '@gltf-transform/functions';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const d = await io.read('island_raw.glb');
for (const m of d.getRoot().listMeshes())
  for (const p of m.listPrimitives()) {
    const n = p.getMaterial()?.getName();
    const c = p.getAttribute('COLOR_0');
    if (!['Foliage', 'Water', 'Falls'].includes(n) && p.getAttribute('TEXCOORD_0'))
      p.setAttribute('TEXCOORD_0', null);
  }
await d.transform(
  weld(),
  prune({ keepAttributes: true, keepLeaves: true }),
  quantize({
    quantizePosition: 16,
    quantizeNormal: 8,
    quantizeColor: 8,
    quantizeTexcoord: 12,
    pattern: /^(?!TEXCOORD).*$/,
  }),
);
const { MeshoptEncoder: E } = await import('meshoptimizer');
await E.ready;
io.registerDependencies({ 'meshopt.encoder': E });
const { reorder } = await import('@gltf-transform/functions');
const { EXTMeshoptCompression: X } = await import('@gltf-transform/extensions');
await d.transform(reorder({ encoder: E }));
d.createExtension(X).setRequired(true).setEncoderOptions({ method: X.EncoderMethod.FILTER });
await io.write('island.glb', d);
// the page reads the model as an array of base64 chunks
import { readFileSync, writeFileSync } from 'node:fs';
const glb = readFileSync('island.glb'),
  parts = [];
for (let i = 0; i < glb.length; i += 300000)
  parts.push(JSON.stringify(glb.subarray(i, i + 300000).toString('base64')));
writeFileSync('../site/assets/island-model.json', '[\n' + parts.join(',\n') + '\n]');
