import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const $ = (id) => document.getElementById(id);
const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const B = (x, y, z) => V3(x, z, -y); // Blender coordinates -> three.js
const C = (h) => new THREE.Color(h);
let seed = 7;
const rand = () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let x = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
  return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
}; // same clouds and petals every visit

// ---------------------------------------------------------------- renderer
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas: $('c'), powerPreference: 'high-performance' });
} catch (e) {
  $('msg').textContent = 'This browser has 3D graphics (WebGL) turned off, so the island can’t be shown.';
  throw e;
}
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;
let dpr = Math.min(devicePixelRatio, 2);
const scene = new THREE.Scene();
scene.fog = new THREE.Fog('#bfe4f5', 58, 200);
const camera = new THREE.PerspectiveCamera(36, 1, 0.3, 600);
const ctl = new OrbitControls(camera, $('c'));
Object.assign(ctl, {
  enableDamping: true,
  dampingFactor: 0.06,
  minDistance: 6,
  maxDistance: 130,
  maxPolarAngle: Math.PI * 0.66,
  minPolarAngle: 0.15,
  autoRotate: !still,
  autoRotateSpeed: 0.45,
  zoomToCursor: true,
});
ctl.listenToKeyEvents($('c'));
ctl.keyPanSpeed = 20;

const composer = new EffectComposer(
  renderer,
  new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }),
);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.25, 0.6, 0.9);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------------------------------------------------------------- time of day
const T = {
  Day: {
    sun: [-0.62, 0.78, 0.52],
    sunC: '#ffe9c4',
    sunI: 3.5,
    hemS: '#a9dcff',
    hemG: '#b7a58c',
    hemI: 1.35,
    top: '#1f86d8',
    mid: '#7fcdf2',
    hor: '#d9f1f7',
    fog: '#bfe3f2',
    cl: '#ffffff',
    cd: '#a9c8ea',
    glow: 0.9,
    exp: 1.0,
    bloom: 0.16,
    night: 0,
  },
  Sunset: {
    sun: [-0.86, 0.36, 0.42],
    sunC: '#ffb377',
    sunI: 3.5,
    hemS: '#c9a3e8',
    hemG: '#c98a6a',
    hemI: 1.15,
    top: '#4a4fae',
    mid: '#e58aa6',
    hor: '#ffd09a',
    fog: '#f3b69c',
    cl: '#ffe0bd',
    cd: '#b583b8',
    glow: 2.6,
    exp: 1.0,
    bloom: 0.32,
    night: 0.25,
  },
  Night: {
    sun: [0.5, 0.72, 0.5],
    sunC: '#8fb2ff',
    sunI: 1.25,
    hemS: '#4a63b8',
    hemG: '#3c2f66',
    hemI: 0.85,
    top: '#0a1036',
    mid: '#232d72',
    hor: '#5a5aa8',
    fog: '#343a80',
    cl: '#7f8fd6',
    cd: '#2d3277',
    glow: 3.4,
    exp: 1.12,
    bloom: 0.38,
    night: 1,
  },
};
const cur = {};
for (const [k, v] of Object.entries(T.Day))
  cur[k] = Array.isArray(v) ? V3(...v) : typeof v === 'string' ? C(v) : v;
const U = {
  t: { value: 0 },
  sun: { value: V3(0, 1, 0) },
  sunC: { value: C('#fff') },
  night: { value: 0 },
  cl: { value: cur.cl },
  cd: { value: cur.cd },
  top: { value: cur.top },
  mid: { value: cur.mid },
  hor: { value: cur.hor },
  fogC: { value: scene.fog.color },
  glow: { value: 1 },
  lit: { value: 1 },
};

const sun = new THREE.DirectionalLight('#fff', 3);
sun.castShadow = true;
sun.shadow.mapSize.setScalar(renderer.capabilities.maxTextureSize >= 8192 && innerWidth > 800 ? 4096 : 2048);
Object.assign(sun.shadow.camera, { left: -27, right: 27, top: 25, bottom: -21, near: 5, far: 130 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.05;
sun.shadow.radius = 2.5;
const hemi = new THREE.HemisphereLight('#fff', '#fff', 1);
scene.add(sun, sun.target, hemi);
sun.target.position.set(0, 3, 0);
const lamps = [
  [-4, -4.3, 2.2],
  [-1.5, 2.2, 6.3],
  [2.2, -5.7, 1.8],
  [10.6, -9.5, 2],
  [-7.4, -2, 4],
  [13.2, 0.2, 5.4],
  [-1.5, 2.6, 11.5],
].map((p) => {
  const l = new THREE.PointLight('#ffae55', 0, 9, 1.6);
  l.position.copy(B(...p));
  scene.add(l);
  return l;
});

// ---------------------------------------------------------------- shared GLSL
const NOISE = `
float h31(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
vec2 h22(vec2 p){vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));a+=dot(a,a.yzx+33.33);return fract((a.xx+a.yz)*a.zy);}
float cell(vec2 p,float t){vec2 i=floor(p),f=fract(p);float a=9.,b=9.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 g=vec2(x,y),o=.5+.42*sin(t+6.283*h22(i+g));float d=length(g+o-f);if(d<a){b=a;a=d;}else if(d<b)b=d;}return b-a;}`;

// ---------------------------------------------------------------- sky
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(400, 32, 24),
  new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms: U,
    vertexShader:
      'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);gl_Position.z=gl_Position.w*.99999;}',
    fragmentShader: `uniform vec3 top,mid,hor,sun,sunC,fogC;uniform float night,t;varying vec3 d;${NOISE}
  void main(){vec3 n=normalize(d);float y=n.y;vec3 c=mix(hor,mid,smoothstep(-.02,.22,y));c=mix(c,top,smoothstep(.15,.85,y));c=mix(c,fogC,smoothstep(.06,-.12,y));
  float s=max(dot(n,normalize(sun)),0.);c+=sunC*(pow(s,900.)*mix(3.,1.6,night)+pow(s,14.)*.22*(1.-night*.7));
  vec3 q=n*150.;vec3 i=floor(q);float r=h31(i);float st=smoothstep(.42,.0,length(fract(q)-.5))*step(.988,r)*(.6+.4*sin(t*2.+r*900.));c+=st*night*smoothstep(.02,.3,y)*1.6;
  gl_FragColor=vec4(c,1.);}`,
  }),
);
sky.frustumCulled = false;
sky.renderOrder = -10;
scene.add(sky);

// ---------------------------------------------------------------- material patches
const SWAY = `vec4 wp_=vec4(transformed,1.);
#ifdef USE_INSTANCING
wp_=instanceMatrix*wp_;
#endif
wp_=modelMatrix*wp_;
#ifdef SWAY
{float s_=uv.x,f_=uv.y*6.283;wp_.xyz+=s_*vec3(sin(t*1.5+wp_.x*.6+wp_.y*.4+f_*.35)*.055+sin(t*3.7+wp_.z*2.+f_)*.022,sin(t*1.1+wp_.x+f_)*.02,cos(t*1.25+wp_.z*.5+f_*.35)*.045);}
#endif
wPos=wp_.xyz;vec4 mvPosition=viewMatrix*wp_;gl_Position=projectionMatrix*mvPosition;`;
function patch(m, o) {
  m.vertexColors = true;
  if (o.sway) m.defines = { ...m.defines, SWAY: 1 };
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { t: U.t, sunW: U.sun, sunCol: U.sunC, lit: U.lit });
    s.vertexShader =
      'uniform float t;varying vec3 wPos;\n' + s.vertexShader.replace('#include <project_vertex>', SWAY);
    s.fragmentShader =
      'uniform float t,lit;uniform vec3 sunW,sunCol;varying vec3 wPos;float hgt;\n' +
      NOISE +
      '\n' +
      s.fragmentShader
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>
        {vec3 p=wPos*${o.f};float fw=length(fwidth(p));float k=1.-smoothstep(.5,1.6,fw);
        float a=vn(p*vec3(1.,.45,1.)),b=vn(p*2.7+9.),c=vn(wPos*.55);hgt=(a*.65+b*.35)*k;
        diffuseColor.rgb*=1.+${o.a}*((a-.5)*1.1+(b-.5)*.8)*k+.22*(c-.5);}`,
        )
        .replace(
          '#include <normal_fragment_maps>',
          `{vec3 dx=dFdx(-vViewPosition),dy=dFdy(-vViewPosition);vec3 r1=cross(dy,normal),r2=cross(normal,dx);float det=dot(dx,r1)*faceDirection;
        vec3 g=sign(det)*(dFdx(hgt)*r1+dFdy(hgt)*r2)*${o.b};normal=normalize(abs(det)*normal-g);}`,
        )
        .replace(
          '#include <opaque_fragment>',
          `{vec3 vd=normalize(vViewPosition);vec3 sv=normalize((viewMatrix*vec4(sunW,0.)).xyz);
        float rim=pow(1.-max(dot(normal,vd),0.),3.);outgoingLight+=diffuseColor.rgb*sunCol*rim*${o.rim}*lit;
        ${o.sway ? 'outgoingLight+=diffuseColor.rgb*sunCol*pow(max(dot(-vd,sv),0.),2.)*.35*lit;outgoingLight+=diffuseColor.rgb*sunCol*smoothstep(-.7,.6,dot(normal,sv))*.10*lit;' : ''}}
        #include <opaque_fragment>`,
        );
  };
  m.customProgramCacheKey = () => JSON.stringify(o);
  return m;
}
const std = (p) => new THREE.MeshStandardMaterial({ metalness: 0, envMapIntensity: 0.35, ...p });
const M = {
  Matte: patch(std({ roughness: 0.88 }), { f: '3.6', a: '.30', b: '.055', rim: '.25' }),
  Gloss: patch(std({ roughness: 0.42, envMapIntensity: 0.7 }), { f: '2.2', a: '.10', b: '.008', rim: '.35' }),
  Foliage: patch(std({ roughness: 0.8, side: THREE.DoubleSide }), {
    f: '9.',
    a: '.55',
    b: '.075',
    rim: '.3',
    sway: 1,
  }),
  Glow: new THREE.MeshBasicMaterial({ vertexColors: true }),
};
const wrapFog = `uniform vec3 fogC;float fogA(float d){return smoothstep(58.,200.,d);}`;
const cloudMat = new THREE.ShaderMaterial({
  uniforms: U,
  vertexShader: `varying vec3 n,w;varying float dd;void main(){vec4 p=vec4(position,1.);vec3 nn=normal;
  #ifdef USE_INSTANCING
  p=instanceMatrix*p;nn=mat3(instanceMatrix)*nn;
  #endif
  p=modelMatrix*p;w=p.xyz;n=normalize(mat3(modelMatrix)*nn);p=viewMatrix*p;dd=-p.z;gl_Position=projectionMatrix*p;}`,
  fragmentShader: `uniform vec3 cl,cd,sun,sunC;uniform float night;varying vec3 n,w;varying float dd;${wrapFog}
  void main(){vec3 N=normalize(n),v=normalize(cameraPosition-w);float l=smoothstep(-.55,.85,dot(N,normalize(sun)))*.7+smoothstep(-.8,.7,N.y)*.3;
  vec3 c=mix(cd,cl,l);float r=pow(1.-abs(dot(N,v)),2.5);c+=sunC*r*.18*(1.-night*.6);gl_FragColor=vec4(mix(c,fogC,fogA(dd)*.85),1.);}`,
});
const splash1 = { value: V3() };
const waterMat = new THREE.ShaderMaterial({
  uniforms: { ...U, sp: splash1 },
  transparent: true,
  vertexShader:
    'varying vec2 u;varying vec3 w;void main(){u=uv;vec4 p=modelMatrix*vec4(position,1.);w=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}',
  fragmentShader: `uniform float t,night,lit;uniform vec3 sp,sun,sunC,mid,top;varying vec2 u;varying vec3 w;${NOISE}
  void main(){float s=(u.x-.25)*4.;vec2 p=w.xz;float flow=smoothstep(6.,9.5,p.y);vec2 q=p+vec2(sin(t*.3)*.2,-t*(.12+flow*.9));
  float n=vn(vec3(q*.9,t*.25));vec3 c=mix(vec3(.18,.80,.80),vec3(.015,.40,.62),smoothstep(.0,1.9,s+n*.5));
  float ca=smoothstep(.09,.0,cell(q*.95+n*.5,t*.7))*.55+smoothstep(.05,.0,cell(q*2.1+4.,t))*.22;c+=vec3(.55,.95,1.)*ca*.55;
  float e=s+(n-.5)*.35+sin(t*1.3+n*5.)*.05;float fo=smoothstep(.20,.10,e)+smoothstep(.07,.0,abs(e-.40-.05*sin(t)))*.5;
  float d=distance(p,sp.xz)+(vn(vec3(p*3.,t*1.5))-.5)*.7;fo+=smoothstep(1.35,.5,d)+smoothstep(.12,.0,abs(fract(d*.7-t*.45)-.5))*smoothstep(3.6,1.,d)*.7;
  c=mix(c,vec3(.93,1.,1.),clamp(fo,0.,.92));
  vec3 v=normalize(cameraPosition-w);vec3 N=normalize(vec3(vn(vec3(q*3.,t*.6))-.5,3.2,vn(vec3(q*3.+7.,t*.6))-.5));float f=pow(1.-max(dot(N,v),0.),4.);c=mix(c,mix(mid,top,.3),f*.6);
  vec3 h=normalize(v+normalize(sun));c*=mix(vec3(1.),vec3(.20,.30,.62),night);c+=sunC*pow(max(dot(N,h),0.),260.)*1.6;
  gl_FragColor=vec4(c,.94);}`,
});
const fallMat = new THREE.ShaderMaterial({
  uniforms: { ...U, sp: splash1 },
  transparent: true,
  side: THREE.DoubleSide,
  depthWrite: false,
  vertexShader:
    'varying vec2 u;varying vec3 w;void main(){u=uv;vec4 p=modelMatrix*vec4(position,1.);w=p.xyz;gl_Position=projectionMatrix*viewMatrix*p;}',
  fragmentShader: `uniform float t,night;varying vec2 u;varying vec3 w;${NOISE}
  void main(){float d=u.y*10.;float x=u.x;float a=vn(vec3(x*13.,d*.55-t*3.2,1.)),b=vn(vec3(x*30.,d*1.1-t*4.6,5.)),g=vn(vec3(x*5.,d*.8-t*2.4,9.));
  float s=a*.5+b*.3+g*.3;vec3 c=mix(vec3(.05,.52,.76),vec3(.30,.86,.93),smoothstep(.3,.6,s));c=mix(c,vec3(.95,1.,1.),smoothstep(.56,.76,s)*.9);
  float e=min(x,1.-x);float ed=smoothstep(.0,.10,e-(g-.5)*.12);c=mix(vec3(.95,1.,1.),c,smoothstep(.02,.2,e+(b-.5)*.1));
  c*=mix(vec3(1.),vec3(.24,.34,.68),night);float low=smoothstep(-17.5,-4.,w.y+(s-.5)*5.);
  gl_FragColor=vec4(c,ed*.94*low);}`,
});

// ---------------------------------------------------------------- particles (all motion on the GPU)
const pt = { uniforms: { ...U, px: { value: 1 } }, transparent: true, depthWrite: false };
function points(n, fn, vs, fs, blend) {
  const p = new Float32Array(n * 3),
    s = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) {
    const q = fn(i);
    p.set([q.x, q.y, q.z], i * 3);
    s.set([rand(), rand(), rand(), (i % 7) / 7], i * 4);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  g.setAttribute('s', new THREE.BufferAttribute(s, 4));
  const m = new THREE.ShaderMaterial({
    ...pt,
    blending: blend || THREE.NormalBlending,
    vertexShader: `uniform float t,px,night;attribute vec4 s;varying vec4 v;varying float a;void main(){vec3 p=position;v=s;float z=1.;a=1.;${vs}vec4 m=viewMatrix*vec4(p,1.);gl_Position=projectionMatrix*m;gl_PointSize=z*px/-m.z;}`,
    fragmentShader: `uniform float night,t;uniform vec3 cl,cd;varying vec4 v;varying float a;void main(){vec2 q=gl_PointCoord-.5;${fs}}`,
  });
  const o = new THREE.Points(g, m);
  o.frustumCulled = false;
  scene.add(o);
  return o;
}
const soft = 'float d=smoothstep(.5,.0,length(q));';
const rnd = (a, b) => a + rand() * (b - a);

// ---------------------------------------------------------------- load the Blender model
const SIZE = 11245266; // island.glb, as an array of base64 chunks
async function decoder() {
  try {
    const { MeshoptDecoder: d } = await import('./lib/meshopt-decoder.js');
    await d.ready;
    if (d.supported) return d;
  } catch (e) {}
  return (await import('./lib/meshopt-decoder-fallback.js')).MeshoptDecoder;
}
async function bytes(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error('HTTP ' + r.status);
  if (!r.body) return r.arrayBuffer();
  const rd = r.body.getReader(),
    parts = [];
  let n = 0;
  for (;;) {
    const { done, value } = await rd.read();
    if (done) break;
    parts.push(value);
    n += value.length;
    $('fill').style.width = Math.min(100, (n / SIZE) * 100) + '%';
    $('msg').textContent =
      `Raising the island… ${(n / 1048576).toFixed(1)} of ${(SIZE / 1048576).toFixed(1)} MB`;
  }
  return new Blob(parts).arrayBuffer();
}
function unpack(buf) {
  const parts = JSON.parse(new TextDecoder().decode(buf)).map((c) =>
    Uint8Array.from(atob(c), (x) => x.charCodeAt(0)),
  );
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let o = 0;
  for (const p of parts) {
    out.set(p, o);
    o += p.length;
  }
  return out.buffer;
}
const floats = [],
  balloons = [];
let clouds = [],
  birds;
function bake(node) {
  // plain float geometry, for instancing
  const m = node.isMesh ? node : node.getObjectByProperty('isMesh', true),
    g = m.geometry,
    mat = new THREE.Matrix4().compose(V3(0, 0, 0), m.quaternion, m.scale);
  const P = g.attributes.position,
    N = g.attributes.normal,
    p = new Float32Array(P.count * 3),
    n = new Float32Array(P.count * 3),
    v = V3(),
    nm = new THREE.Matrix3().getNormalMatrix(mat);
  const box = new THREE.Box3();
  for (let i = 0; i < P.count; i++) {
    v.fromBufferAttribute(P, i).applyMatrix4(mat);
    box.expandByPoint(v);
    v.toArray(p, i * 3);
    v.fromBufferAttribute(N, i)
      .applyMatrix3(nm)
      .normalize()
      .toArray(n, i * 3);
  }
  const o = new THREE.BufferGeometry();
  o.setAttribute('position', new THREE.BufferAttribute(p, 3));
  o.setAttribute('normal', new THREE.BufferAttribute(n, 3));
  o.setIndex(g.index);
  const c = box.getCenter(V3());
  o.translate(-c.x, -box.min.y, -c.z);
  return o;
}
async function build() {
  const [buf, dec] = await Promise.all([bytes('./assets/island-model.json').then(unpack), decoder()]);
  $('msg').textContent = 'Planting the trees…';
  const gl = await new GLTFLoader().setMeshoptDecoder(dec).parseAsync(buf, './');
  const root = gl.scene,
    top = {};
  root.updateMatrixWorld(true);
  for (const o of [...root.children]) top[o.name] = o;
  root.traverse((o) => {
    if (!o.isMesh) return;
    const n = o.material.name;
    o.material =
      M[n] || (n === 'Water' ? waterMat : n === 'Falls' ? fallMat : n === 'Cloud' ? cloudMat : M.Matte);
    if (M[n] && n !== 'Glow') o.castShadow = o.receiveShadow = true;
    if (n === 'Falls') o.renderOrder = 2;
    if (n === 'Water') o.renderOrder = 1;
  });
  top.Spires.traverse((o) => {
    o.castShadow = o.receiveShadow = false;
  });
  const smoke = [],
    spl = [];
  for (const k in top) {
    if (k.startsWith('Smoke')) smoke.push(top[k].position.clone());
    if (k.startsWith('Splash')) spl.push(top[k].position.clone());
  }
  const main = spl.reduce((a, b) => (a.y < b.y ? a : b));
  splash1.value.copy(main);
  // floating islets and the boat bob gently
  for (const k of ['Islet_A', 'Islet_B', 'Islet_C', 'Islet_D', 'Boat']) {
    const o = top[k],
      g = new THREE.Group();
    const p = new THREE.Box3().setFromObject(o).getCenter(V3());
    root.remove(o);
    g.position.copy(p);
    o.position.sub(p);
    g.add(o);
    scene.add(g);
    if (k !== 'Boat') o.traverse((m) => (m.castShadow = false));
    floats.push({
      g,
      y: p.y,
      a: k === 'Boat' ? 0.035 : 0.35,
      s: k === 'Boat' ? 1.3 : 0.35 + rand() * 0.2,
      r: k === 'Boat' ? 0.045 : 0.03,
      f: rand() * 6,
    });
  }
  // balloons
  const protos = ['A', 'B', 'C'].map((k) => {
    const o = top['Balloon_' + k];
    root.remove(o);
    const g = new THREE.Group(),
      b = new THREE.Box3().setFromObject(o),
      c = b.getCenter(V3());
    o.position.sub(V3(c.x, b.min.y, c.z));
    g.add(o);
    o.traverse((m) => (m.castShadow = m.receiveShadow = false));
    return g;
  });
  [
    [25, 13, 2.5, 1.35, 0],
    [23, 16, 4.2, 1, 1],
    [30, 18, 1.2, 1.5, 2],
    [36, 24, 3.5, 1.2, 0],
    [40, 12, 5.4, 1.1, 2],
    [48, 27, 1.9, 1.6, 1],
    [44, 20, 0.3, 1.3, 0],
    [56, 15, 3.0, 1.5, 2],
    [62, 32, 4.6, 1.8, 1],
    [70, 22, 2.2, 1.6, 0],
  ].forEach(([r, y, a, s, k]) => {
    const b = protos[k].clone();
    b.scale.setScalar(s);
    scene.add(b);
    balloons.push({ b, r, y, a, f: rand() * 6 });
  });
  // clouds: a few near, and a sea of them below
  const cg = ['A', 'B', 'C'].map((k) => {
    const g = bake(top['Cloud_' + k]);
    root.remove(top['Cloud_' + k]);
    return g;
  });
  const list = [[], [], []];
  for (let i = 0; i < 150; i++) {
    const a = i * 2.39996,
      r = 14 + Math.sqrt(i / 150) * 135;
    list[i % 3].push({
      r,
      a,
      y: -27 - rnd(0, 7) - (r < 62 ? 11 : 0),
      s: r < 62 ? rnd(1.8, 3) : rnd(2.4, 4.8),
      v: 0.004,
      ry: rnd(0, 6),
    });
  }
  for (let i = 0; i < 30; i++)
    list[i % 3].push({
      r: rnd(40, 120),
      a: i * 2.39996 + rnd(0, 0.5),
      y: rnd(4, 42),
      s: rnd(0.9, 2.8),
      v: 0.008,
      ry: rnd(0, 6),
    });
  [
    [28, 1.1, 9, 0.8],
    [32, 2.75, 3, 0.9],
    [31, 0.45, 14, 0.7],
    [32, 2.2, 17, 0.8],
  ].forEach(([r, a, y, s], i) => list[i % 3].push({ r, a, y, s, v: 0.0008, ry: -a }));
  clouds = cg.map((g, i) => {
    const m = new THREE.InstancedMesh(g, cloudMat, list[i].length);
    m.frustumCulled = false;
    m.userData.l = list[i];
    scene.add(m);
    return m;
  });
  scene.add(root);
  // birds
  const bn = 9,
    bp = [],
    bs = [];
  for (let i = 0; i < bn; i++)
    for (const [x, y, z, w] of [
      [0, 0, -0.18, 0],
      [0, 0, 0.22, 0],
      [0.75, 0, 0.12, 1],
      [0, 0, -0.18, 0],
      [-0.75, 0, 0.12, 1],
      [0, 0, 0.22, 0],
    ]) {
      bp.push(x, y, z);
      bs.push(i, w);
    }
  const bg = new THREE.BufferGeometry();
  bg.setAttribute('position', new THREE.Float32BufferAttribute(bp, 3));
  bg.setAttribute('b', new THREE.Float32BufferAttribute(bs, 2));
  birds = new THREE.Mesh(
    bg,
    new THREE.ShaderMaterial({
      uniforms: U,
      side: THREE.DoubleSide,
      vertexShader: `uniform float t;attribute vec2 b;void main(){vec3 p=position;float i=b.x;p.y+=b.y*sin(t*(7.+i*.4)+i*2.)*.38;float a=t*.11+(i<5.?0.:2.6)-i*.045-mod(i,2.)*.05;float r=26.+mod(i*3.7,5.);float c=cos(-a),s=sin(-a);p.xz=mat2(c,s,-s,c)*(p.xz+vec2(r,0.));p.y+=15.+mod(i*2.3,4.)+sin(t*.4+i)*.6;gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}`,
      fragmentShader:
        'uniform float night;void main(){gl_FragColor=vec4(mix(vec3(.97,.96,1.),vec3(.35,.38,.7),night),1.);}',
    }),
  );
  birds.frustumCulled = false;
  scene.add(birds);
  // particles
  points(
    smoke.length * 16,
    (i) => smoke[(i / 16) | 0],
    'float k=fract(t*(.09+.02*s.z)+s.x);p+=vec3(k*1.3+sin(k*6.+s.y*6.)*.25,k*3.2,sin(k*4.+s.y*9.)*.3);z=.3+k*1.3;a=smoothstep(0.,.12,k)*(1.-k)*.3;',
    soft + 'gl_FragColor=vec4(mix(cl,cd,.25),d*a);',
  );
  points(
    150,
    (i) => (i < 100 ? main : spl[0].y > main.y ? spl[0] : spl[1]),
    'float k=fract(t*(.45+.3*s.z)+s.x);float an=s.y*6.283,r=(.35+s.z*.9)*(.3+k);p+=vec3(cos(an)*r,k*2.1*(1.-k)*(.7+s.w)+.05,sin(an)*r+.15);z=.32+k*1.1;a=(1.-k)*.5;',
    soft + 'gl_FragColor=vec4(mix(vec3(.95,1.,1.),vec3(.3,.4,.75),night),d*a);',
  );
  points(
    90,
    () => B(10.6 + rnd(-1.6, 1.6), rnd(-14.5, -13), rnd(-19, -11)),
    'float k=fract(t*.12+s.x);p.y+=-k*5.;p.x+=sin(t*.3+s.y*6.)*.8;z=2.+s.z*3.;a=sin(k*3.14)*.35;',
    soft + 'gl_FragColor=vec4(cl,d*a);',
  );
  const PET = 'vec3 c=v.w<.4?vec3(1.,.5,.12):v.w<.7?vec3(1.,.68,.84):vec3(1.,.8,.28);';
  points(
    170,
    () => V3(rnd(-24, 24), rnd(0, 20), rnd(-18, 18)),
    'p.y=mod(p.y-t*(.35+.3*s.x),22.)-2.;p.x=mod(p.x+t*(.5+.4*s.y)+24.,48.)-24.+sin(t*.9+s.z*6.)*.8;p.z+=sin(t*.6+s.x*9.)*1.2;z=.16+.1*s.z;a=smoothstep(-2.,0.,p.y)*smoothstep(24.,20.,abs(p.x))*smoothstep(5.,8.,distance(p,cameraPosition));',
    `float an=t*(1.+v.x)+v.y*9.;q=mat2(cos(an),-sin(an),sin(an),cos(an))*q;q.y*=1.8+sin(t*2.+v.z*9.);if(length(q)>.46||a<.3)discard;${PET}gl_FragColor=vec4(c*mix(vec3(1.),vec3(.4,.4,.8),night),1.);`,
  );
  points(
    150,
    () => {
      const a = rnd(0, 6.283),
        r = Math.sqrt(rand());
      return V3(Math.cos(a) * r * 17, rnd(0.5, 5), Math.sin(a) * r * 11);
    },
    'p+=vec3(sin(t*.4+s.x*20.)*1.1,sin(t*.7+s.y*20.)*.5,cos(t*.35+s.z*20.)*1.1);z=.32;a=night*(.35+.65*sin(t*1.8+s.x*40.));',
    soft + 'if(a<.02)discard;gl_FragColor=vec4(vec3(1.,.88,.35)*2.2,d*d*a);',
    THREE.AdditiveBlending,
  );
}

// ---------------------------------------------------------------- lighting state
const pm = new THREE.PMREMGenerator(renderer),
  envScene = new THREE.Scene();
let envRT;
function applyTime(full) {
  const d = cur.sun.clone().normalize();
  sun.position.copy(d).multiplyScalar(62).add(sun.target.position);
  sun.color.copy(cur.sunC);
  sun.intensity = cur.sunI;
  hemi.color.copy(cur.hemS);
  hemi.groundColor.copy(cur.hemG);
  hemi.intensity = cur.hemI;
  scene.fog.color.copy(cur.fog);
  U.sun.value.copy(d);
  U.sunC.value.copy(cur.sunC);
  U.night.value = cur.night;
  U.lit.value = Math.min(1.4, cur.sunI / 3.2);
  M.Glow.color.setScalar(cur.glow);
  renderer.toneMappingExposure = cur.exp;
  bloom.strength = cur.bloom;
  lamps.forEach(
    (l, i) => (l.intensity = (i === 1 ? 13 : i === 6 ? 8 : 14) * Math.max(0, cur.night * 1.05 - 0.02)),
  );
  renderer.shadowMap.needsUpdate = true;
  if (full) {
    envScene.add(sky);
    const o = envRT;
    envRT = pm.fromScene(envScene, 0, 0.1, 500);
    scene.add(sky);
    scene.environment = envRT.texture;
    o?.dispose();
  }
}
let tw = null;
function setTime(n) {
  [...$('times').children].forEach((b) => b.setAttribute('aria-pressed', b.textContent === n));
  const from = {};
  for (const k in cur) from[k] = cur[k].clone ? cur[k].clone() : cur[k];
  tw = { from, to: T[n], k: 0 };
  if (still) stepTime(9);
}
function stepTime(dt) {
  if (!tw) return;
  tw.k = Math.min(1, tw.k + dt / 1.8);
  const e = tw.k * tw.k * (3 - 2 * tw.k),
    { from, to } = tw;
  for (const k in cur) {
    if (cur[k].isColor) cur[k].copy(from[k]).lerp(C(to[k]), e);
    else if (cur[k].isVector3) cur[k].copy(from[k]).lerp(V3(...to[k]), e);
    else cur[k] = from[k] + (to[k] - from[k]) * e;
  }
  const end = tw.k === 1;
  if (end) tw = null;
  applyTime(end);
}
// ---------------------------------------------------------------- camera
const VIEWS = {
  'Whole island': [
    [-10, -51, 16],
    [0, 0, 1.8],
  ],
  'Mushroom tower': [
    [-9.5, -13, 10.5],
    [-1.5, 5, 9.6],
  ],
  Village: [
    [-3.2, -18, 5.2],
    [-3.4, 0, 2.7],
  ],
  Waterfall: [
    [8.2, -19, 4.6],
    [10.2, 0, 2.6],
  ],
  'Rope bridge': [
    [2.4, -9.5, 9.6],
    [7, 6.5, 6],
  ],
  'Great tree': [
    [-23, -13, 9],
    [-12.5, 3.5, 7.8],
  ],
};
let fly = null;
const portrait = () => Math.max(1, Math.min(2.4, 1.25 / camera.aspect));
function go(n, now) {
  const [p, q] = VIEWS[n],
    to = B(...q),
    pos = B(...p)
      .sub(to)
      .multiplyScalar(n === 'Whole island' ? portrait() : Math.min(1.5, portrait()))
      .add(to);
  [...$('views').children].forEach((b) => b.setAttribute('aria-pressed', b.textContent === n));
  if (now || still) {
    camera.position.copy(pos);
    ctl.target.copy(to);
    fly = null;
  } else fly = { p0: camera.position.clone(), q0: ctl.target.clone(), pos, to, k: 0 };
}
const unpress = () => {
  fly = null;
  ctl.autoRotate = false;
  [...$('views').children].forEach((b) => b.setAttribute('aria-pressed', false));
};
ctl.addEventListener('start', unpress);
$('c').addEventListener('wheel', unpress, { passive: true });
$('c').addEventListener(
  'keydown',
  (e) => {
    const k = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!k) return;
    e.stopImmediatePropagation();
    e.preventDefault();
    unpress();
    camera.position
      .sub(ctl.target)
      .applyAxisAngle(V3(0, 1, 0), k * 0.12)
      .add(ctl.target);
  },
  true,
);
for (const [id, names, fn] of [
  [
    'views',
    Object.keys(VIEWS),
    (n) => {
      ctl.autoRotate = !still;
      go(n);
    },
  ],
  ['times', Object.keys(T), setTime],
])
  for (const n of names) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = n;
    b.setAttribute('aria-pressed', false);
    b.onclick = () => fn(n);
    $(id).append(b);
  }

function size() {
  const w = innerWidth,
    h = innerHeight;
  if (!w || !h) return;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setPixelRatio(dpr);
  renderer.setSize(w, h, false);
  composer.setPixelRatio(dpr);
  composer.setSize(w, h);
  bloom.setSize((w * dpr) / 2, (h * dpr) / 2);
  pt.uniforms.px.value = (h * dpr) / (2 * Math.tan((camera.fov * Math.PI) / 360));
}
addEventListener('resize', size);

// ---------------------------------------------------------------- loop
const O = new THREE.Object3D(),
  clock = new THREE.Clock();
let time = 20,
  acc = 0,
  fr = 0;
const ray = V3(),
  off = V3();
function clearView(p, s) {
  // 0..1: clouds shrink away when they would hide the island from the camera
  ray.copy(ctl.target).sub(camera.position);
  const L = ray.length();
  ray.divideScalar(L);
  off.copy(p).sub(camera.position);
  const k = off.dot(ray);
  if (k > L * 0.8) return 1;
  const d = off.addScaledVector(ray, -Math.max(0, k)).length(),
    need = 5 * s + 4 + Math.max(0, k) * 0.42;
  return THREE.MathUtils.smoothstep(d, need, need + 9);
}
function animate(dt) {
  if (!still) time += dt;
  U.t.value = time;
  stepTime(dt);
  for (const f of floats) {
    f.g.position.y = f.y + Math.sin(time * f.s + f.f) * f.a;
    f.g.rotation.z = Math.sin(time * f.s * 0.8 + f.f) * f.r;
    f.g.rotation.x = Math.cos(time * f.s * 0.7 + f.f) * f.r * 0.7;
  }
  for (const b of balloons) {
    const a = b.a + time * 0.006;
    b.b.position.set(Math.cos(a) * b.r, b.y + Math.sin(time * 0.35 + b.f) * 0.7, -Math.sin(a) * b.r);
    b.b.rotation.set(
      Math.sin(time * 0.5 + b.f) * 0.03,
      time * 0.05 + b.f,
      Math.cos(time * 0.45 + b.f) * 0.03,
    );
  }
  for (const m of clouds) {
    m.userData.l.forEach((c, i) => {
      const a = c.a + time * c.v;
      O.position.set(Math.cos(a) * c.r, c.y, -Math.sin(a) * c.r);
      O.rotation.set(0, c.ry + time * c.v, 0);
      O.scale.setScalar(Math.max(0.0001, c.s * (c.y < -20 ? 1 : clearView(O.position, c.s))));
      O.updateMatrix();
      m.setMatrixAt(i, O.matrix);
    });
    m.instanceMatrix.needsUpdate = true;
  }
  if (fly) {
    fly.k = Math.min(1, fly.k + dt / 2);
    const e = 1 - Math.pow(1 - fly.k, 3);
    camera.position.lerpVectors(fly.p0, fly.pos, e);
    camera.position.y += Math.sin(Math.PI * e) * 2;
    ctl.target.lerpVectors(fly.q0, fly.to, e);
    if (fly.k === 1) fly = null;
  }
  ctl.update(Math.min(dt, 0.05));
  ctl.target.clampLength(0, 30);
  scene.fog.near = Math.max(58, camera.position.length() + 8);
  scene.fog.far = scene.fog.near + 142;
}
function loop() {
  const raw = clock.getDelta(),
    dt = Math.min(raw, 0.1);
  animate(dt);
  composer.render();
  if (raw < 0.3) {
    acc += raw;
    if (++fr === 50) {
      if (acc / fr > 1 / 36 && dpr > 0.8) {
        dpr = Math.max(0.8, dpr * 0.8);
        size();
      }
      acc = fr = 0;
    }
  } // keep it smooth on slower devices
}
size();
go('Whole island', true);
build()
  .then(async () => {
    for (const k in cur) if (!cur[k].isColor && !cur[k].isVector3) cur[k] = T.Day[k];
    setTime('Day');
    tw = null;
    applyTime(true);
    animate(0);
    composer.render();
    clock.getDelta();
    renderer.setAnimationLoop(loop);
    $('load').classList.add('done');
    window.__isle = {
      renderer,
      camera,
      ctl,
      go,
      setTime,
      scene,
      once: () => {
        animate(0);
        composer.render();
      },
    };
  })
  .catch((e) => {
    console.error(e);
    $('msg').textContent = 'The island model didn’t load. Reload the page to try again.';
  });
