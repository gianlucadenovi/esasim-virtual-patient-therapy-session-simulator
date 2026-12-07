# ── EsaSim block ──────────────────────────────────────────────────────
# Virtual patient · make the face (ws-virtual-patient-make-the-face) · version 6 · worker block, Python: def run(ctx)
# Downloads the Face Cap head (three.js examples, 52 ARKit blendshapes) and packs it into face.bin.gz for the Virtual patient view
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-06
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   (none)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   face        Files (gz)                Face · face.bin.gz
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   url         text      Head model (GLB with ARKit blendshapes) = "https://raw.githubusercontent.com/mrdoob/three.js/r170/examples/mo…
# Runs on  Any worker. Return a dict to fill the "result" output.
# Packages nodejs-wheel-binaries (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Makes the virtual patient's face (assets/avatar/face.bin.gz) from the Face Cap head of the three.js examples
(model by Bannaflak, https://www.bannaflak.com/face-cap; three.js, MIT): 52 ARKit blendshapes for lip sync and
expressions. The GLB is compressed (meshopt geometry, Basis/KTX2 texture), which the view's three.js cannot read, so it
is decoded here with Node (pip nodejs-wheel-binaries) and glTF-Transform, and packed in a small format the view reads
without loaders: positions, normals, UVs, indices, sparse blendshape deltas and a PNG texture, gzipped."""
import os
import shutil
import urllib.request

PACKAGES = ["@gltf-transform/core@4", "@gltf-transform/extensions@4", "@gltf-transform/functions@4", "meshoptimizer@0.22", "three@0.170.0",
            "@interviewflowai/talking-avatar@0.3.0", "esbuild@0.24"]

VENDOR_ENTRY = r'''// Vendor code for the Virtual patient call view, loaded from the project's assets (avatar/vp-vendor.js):
// three.js r170 GLTFLoader + meshopt decoder (MIT, three.js authors) and the lip-sync model of Talking Avatar
// (MIT, InterviewFlowAI, https://github.com/interviewflowai/talking-avatar). three is the view's own (globalThis.THREE).
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import { parseVisemeModel } from "./ta-src/visemeModel";
import { VisemeDetector } from "./ta-src/visemeDetector";
import { buildSegments, mouthAt, isSpeakingAt } from "./ta-src/coarticulation";
(globalThis as any).VPVendor = { GLTFLoader, MeshoptDecoder, parseVisemeModel, VisemeDetector, buildSegments, mouthAt, isSpeakingAt };
'''

VENDOR_BUILD = r'''import * as esbuild from "esbuild";
import path from "path";
import fs from "fs";
fs.writeFileSync("three-shim.cjs", "module.exports = globalThis.THREE;\n");
const shim = path.resolve("three-shim.cjs");
await esbuild.build({
  entryPoints: ["vp-vendor-entry.ts"], bundle: true, format: "iife", minify: true, target: "es2019", legalComments: "none",
  outfile: "vp-vendor.js", banner: { js: "/* Virtual patient vendor: three.js r170 GLTFLoader + meshopt decoder (MIT) and Talking Avatar lip sync (MIT, InterviewFlowAI). */" },
  plugins: [{ name: "three-global", setup(b) { b.onResolve({ filter: /^three$/ }, () => ({ path: shim })); } }],
});
console.log("vp-vendor.js", fs.statSync("vp-vendor.js").size);
'''

MAKE_FACE_JS = r'''// Face Cap head (three.js examples, by Bannaflak) -> face.bin.gz for the Virtual patient view.
// Facecap GLB (meshopt + KTX2/Basis) -> decoded, then packed.
const fs = require('fs');
const zlib = require('zlib');

function png(w, h, rgba) {
  const crcT = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
  const crc = (b) => { let c = -1; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
  const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 6;
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) { raw[y * (w * 4 + 1)] = 0; Buffer.from(rgba.buffer, rgba.byteOffset + y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1); }
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

async function ktx2ToPng(bytes) {
  const BASIS = require(process.env.BASIS_JS);
  const wasm = fs.readFileSync(process.env.BASIS_WASM);
  const M = await BASIS({ wasmBinary: wasm });
  M.initializeBasis();
  const f = new M.KTX2File(new Uint8Array(bytes));
  if (!f.isValid()) throw new Error('bad ktx2');
  const w = f.getWidth(), h = f.getHeight();
  if (!f.startTranscoding()) throw new Error('startTranscoding failed');
  const RGBA32 = 13; // cTFRGBA32
  const size = f.getImageTranscodedSizeInBytes(0, 0, 0, RGBA32);
  const out = new Uint8Array(size);
  if (!f.transcodeImage(out, 0, 0, 0, RGBA32, 0, -1, -1)) throw new Error('transcode failed');
  f.close(); f.delete();
  return { w, h, png: png(w, h, out) };
}

async function pack(doc, outPath) {
  const root = doc.getRoot();
  const blobs = []; let off = 0;
  const add = (typed) => { const b = Buffer.from(typed.buffer, typed.byteOffset, typed.byteLength); const pad = (4 - (off % 4)) % 4; if (pad) { blobs.push(Buffer.alloc(pad)); off += pad; } const o = off; blobs.push(b); off += b.length; return o; };
  const header = { meshes: [], texture: null, targetNames: null };
  const scene = root.listScenes()[0];
  const meshNodes = [];
  scene.traverse((n) => { if (n.getMesh()) meshNodes.push(n); });
  for (const node of meshNodes) {
    const mesh = node.getMesh(); const prim = mesh.listPrimitives()[0];
    const W = node.getWorldMatrix();
    const P = prim.getAttribute('POSITION'), N = prim.getAttribute('NORMAL'), UV = prim.getAttribute('TEXCOORD_0'), I = prim.getIndices();
    const n = P.getCount();
    const pos = new Float32Array(n * 3), nor = new Int8Array(n * 3), uv = new Uint16Array(n * 2);
    const v = [0, 0, 0];
    const tf = (x, y, z, w) => [W[0] * x + W[4] * y + W[8] * z + W[12] * w, W[1] * x + W[5] * y + W[9] * z + W[13] * w, W[2] * x + W[6] * y + W[10] * z + W[14] * w];
    for (let k = 0; k < n; k++) {
      P.getElement(k, v); const p = tf(v[0], v[1], v[2], 1); pos.set(p, k * 3);
      if (N) { N.getElement(k, v); let q = tf(v[0], v[1], v[2], 0); const l = Math.hypot(q[0], q[1], q[2]) || 1; nor.set(q.map((c) => Math.round(127 * c / l)), k * 3); }
      if (UV) { UV.getElement(k, v); uv[k * 2] = Math.round(Math.max(0, Math.min(1, v[0])) * 65535); uv[k * 2 + 1] = Math.round(Math.max(0, Math.min(1, v[1])) * 65535); }
    }
    const idxArr = I ? I.getArray() : null;
    const idx = n > 65535 ? Uint32Array.from(idxArr) : Uint16Array.from(idxArr);
    const m = { name: prim.listTargets().length ? 'head' : (n === 614 ? 'teeth' : 'eye'), count: n, pos: add(pos), nor: N ? add(nor) : null, uv: UV ? add(uv) : null,
      idx: add(idx), idxCount: idx.length, idx32: idx instanceof Uint32Array, targets: [] };
    const mat = prim.getMaterial();
    if (mat) m.material = { color: mat.getBaseColorFactor(), textured: !!mat.getBaseColorTexture(), metal: mat.getMetallicFactor(), rough: mat.getRoughnessFactor() };
    const targets = prim.listTargets();
    if (targets.length) header.targetNames = (mesh.getExtras() || {}).targetNames || null;
    for (const t of targets) {
      const A = t.getAttribute('POSITION'); const ids = [], d = [];
      let mx = 0;
      for (let k = 0; k < n; k++) { A.getElement(k, v); const q = tf(v[0], v[1], v[2], 0); const a = Math.max(Math.abs(q[0]), Math.abs(q[1]), Math.abs(q[2])); if (a > 1e-6) { ids.push(k); d.push(q); mx = Math.max(mx, a); } }
      const scale = mx / 32767 || 1;
      const dq = new Int16Array(ids.length * 3); d.forEach((q, j) => { dq[j * 3] = Math.round(q[0] / scale); dq[j * 3 + 1] = Math.round(q[1] / scale); dq[j * 3 + 2] = Math.round(q[2] / scale); });
      m.targets.push({ n: ids.length, idx: add(Uint32Array.from(ids)), d: add(dq), scale });
    }
    header.meshes.push(m);
  }
  const tex = root.listTextures()[0];
  if (tex) header.texture = { off: add(new Uint8Array(tex.getImage())), len: tex.getImage().byteLength, mime: tex.getMimeType() };
  const hm = header.meshes.find((m) => m.targets.length) || header.meshes[0];
  const body = Buffer.concat(blobs);
  const hp = new Float32Array(body.buffer.slice(body.byteOffset + hm.pos, body.byteOffset + hm.pos + hm.count * 12));
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
  for (let k = 0; k < hm.count; k++) for (let c = 0; c < 3; c++) { lo[c] = Math.min(lo[c], hp[k * 3 + c]); hi[c] = Math.max(hi[c], hp[k * 3 + c]); }
  header.bounds = { min: lo, max: hi };
  let js = Buffer.from(JSON.stringify(header)); const jpad = (4 - ((8 + js.length) % 4)) % 4; js = Buffer.concat([js, Buffer.alloc(jpad, 32)]);
  const head = Buffer.alloc(8); head.write('FACE', 0); head.writeUInt32LE(js.length, 4);
  const all = Buffer.concat([head, js, body]);
  const gz = zlib.gzipSync(all, { level: 9 });
  fs.writeFileSync(outPath, gz);
  console.log('meshes', header.meshes.map((m) => m.name + ':' + m.count + 'v/' + m.idxCount / 3 + 't/' + m.targets.length + ' targets').join(' | '));
  console.log('raw', all.length, 'gz', gz.length);
}

(async () => {
  const { NodeIO } = await import('@gltf-transform/core');
  const { ALL_EXTENSIONS } = await import('@gltf-transform/extensions');
  const { dequantize, prune } = await import('@gltf-transform/functions');
  const { MeshoptDecoder } = await import('meshoptimizer');
  await MeshoptDecoder.ready;
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });
  const doc = await io.read(process.argv[2]);
  const root = doc.getRoot();
  for (const t of root.listTextures()) {
    if (t.getMimeType() === 'image/ktx2') {
      const { w, h, png: p } = await ktx2ToPng(t.getImage());
      t.setImage(p).setMimeType('image/png');
      console.log('texture', w + 'x' + h, '->', p.length, 'bytes PNG');
    }
  }
  root.listAnimations().forEach((a) => a.dispose());
  await doc.transform(dequantize(), prune());
  for (const name of ['EXT_meshopt_compression', 'KHR_texture_basisu', 'KHR_mesh_quantization']) {
    const e = root.listExtensionsUsed().find((x) => x.extensionName === name); if (e) e.dispose();
  }
  await pack(doc, process.argv[3]);
})().catch((e) => { console.error(e); process.exit(1); });
'''


def data_dir(sub):
    base = os.environ.get("ESASIM_DATA_DIR")
    if not base:
        here = os.path.abspath(os.getcwd())
        jobs = os.path.dirname(os.path.dirname(here))
        base = os.path.dirname(jobs) if os.path.basename(jobs) == "jobs" else here
    if "onedrive" in base.lower():
        base = os.path.join(os.path.expanduser("~"), ".cache", "esasim")
    d = os.path.join(base, "cache", sub)
    os.makedirs(d, exist_ok=True)
    return d


def local_node(ctx):
    """node and npm-cli.js from a copy of the nodejs_wheel package outside OneDrive (Node resolves the real path of
    its scripts and the worker's account may not read OneDrive folders)."""
    import subprocess
    import nodejs_wheel
    src = os.path.dirname(nodejs_wheel.__file__)
    dst = os.path.join(data_dir("nodejs"), "v" + getattr(nodejs_wheel, "__version__", "x"))
    exe = "node.exe" if os.name == "nt" else os.path.join("bin", "node")
    if not os.path.exists(os.path.join(dst, exe)):
        ctx.log("Copying Node to %s (once per worker)" % dst)
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst)
    cli = None
    for root_, dirs, files in os.walk(dst):
        if "npm-cli.js" in files and root_.replace("\\", "/").endswith("npm/bin"):
            cli = os.path.join(root_, "npm-cli.js")
            break
    nodebin = os.path.join(dst, exe)
    if os.name != "nt":
        os.chmod(nodebin, 0o755)

    def with_path(kw):
        env = dict(kw.pop("env", None) or os.environ)
        env["PATH"] = os.path.dirname(nodebin) + os.pathsep + env.get("PATH", "")
        kw["env"] = env
        return kw

    def node(args, **kw):
        return subprocess.run([nodebin] + list(args), **with_path(kw))

    def npm(args, **kw):
        if not cli:
            raise RuntimeError("npm-cli.js not found in %s" % dst)
        return subprocess.run([nodebin, cli] + list(args), **with_path(kw))
    return node, npm


def run(ctx):
    node, npm = local_node(ctx)
    p = ctx.params
    work = data_dir("virtual-patient-face")
    ctx.progress(5, "Node packages")
    if not os.path.isdir(os.path.join(work, "node_modules", "esbuild")):
        if not os.path.exists(os.path.join(work, "package.json")):
            with open(os.path.join(work, "package.json"), "w") as f:
                f.write('{"name": "vp-face", "private": true}')
        r = npm(["install", "--no-audit", "--no-fund", "--loglevel=error", "--cache", os.path.join(work, ".npm-cache")] + PACKAGES,
                cwd=work, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("npm install failed: " + (r.stderr or r.stdout)[-800:])
    basis = os.path.join(work, "node_modules", "three", "examples", "jsm", "libs", "basis")
    shutil.copyfile(os.path.join(basis, "basis_transcoder.js"), os.path.join(work, "basis_transcoder.cjs"))
    script = os.path.join(work, "make_face.cjs")
    with open(script, "w", encoding="utf-8") as f:
        f.write(MAKE_FACE_JS)
    ctx.progress(30, "Downloading the head")
    src = os.path.join(work, "facecap.glb")
    req = urllib.request.Request(str(p.get("url")), headers={"User-Agent": "esasim-block"})
    with urllib.request.urlopen(req, timeout=120) as r, open(src, "wb") as f:
        f.write(r.read())
    ctx.log("Downloaded %d bytes from %s" % (os.path.getsize(src), p.get("url")))
    ctx.progress(50, "Decoding and packing")
    tmp_out = os.path.join(work, "face.bin.gz")
    env = dict(os.environ, BASIS_JS=os.path.join(work, "basis_transcoder.cjs"), BASIS_WASM=os.path.join(basis, "basis_transcoder.wasm"))
    r = node([script, src, tmp_out], cwd=work, env=env, capture_output=True, text=True)
    for line in (r.stdout or "").splitlines():
        ctx.log(line)
    if r.returncode != 0:
        raise RuntimeError("Packing failed: " + (r.stderr or r.stdout)[-1500:])
    out = ctx.output("face", "face.bin.gz")
    shutil.copyfile(tmp_out, out)
    # The Talking Avatar avatars and lip-sync model (MIT: InterviewFlowAI; avatars: Microsoft Rocketbox, MIT)
    ta = os.path.join(work, "node_modules", "@interviewflowai", "talking-avatar", "dist")
    # its lip-sync sources (in its source map) + three.js's GLTFLoader, bundled for the view with esbuild
    import glob
    import json as _json
    src_dir = os.path.join(work, "ta-src")
    os.makedirs(src_dir, exist_ok=True)
    for mp in glob.glob(os.path.join(ta, "TalkingAvatar-*.js.map")):
        with open(mp, "r", encoding="utf-8") as f:
            m = _json.load(f)
        for name, content in zip(m.get("sources") or [], m.get("sourcesContent") or []):
            if content and name.endswith(".ts"):
                with open(os.path.join(src_dir, os.path.basename(name)), "w", encoding="utf-8") as f:
                    f.write(content)
    with open(os.path.join(work, "vp-vendor-entry.ts"), "w", encoding="utf-8") as f:
        f.write(VENDOR_ENTRY)
    with open(os.path.join(work, "vp-vendor-build.mjs"), "w", encoding="utf-8") as f:
        f.write(VENDOR_BUILD)
    r = node(["vp-vendor-build.mjs"], cwd=work, capture_output=True, text=True)
    ctx.log((r.stdout or "").strip())
    if r.returncode != 0:
        raise RuntimeError("Building vp-vendor.js failed: " + (r.stderr or r.stdout)[-1500:])
    shutil.copyfile(os.path.join(work, "vp-vendor.js"), ctx.output("face", "vp-vendor.js"))
    for rel, name in (("avatars/female.glb", "female.glb"), ("avatars/male.glb", "male.glb"), ("viseme-model.bin", "viseme-model.bin"),
                      ("avatars/LICENSE", "AVATARS-LICENSE.txt")):
        shutil.copyfile(os.path.join(ta, *rel.split("/")), ctx.output("face", name))
        ctx.log("%s: %d bytes" % (name, os.path.getsize(os.path.join(ta, *rel.split("/")))))
    ctx.progress(100, "Face ready")
    return {"bytes": os.path.getsize(out)}
