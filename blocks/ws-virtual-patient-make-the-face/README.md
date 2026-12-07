# Virtual patient · make the face

Downloads the Face Cap head (three.js examples, 52 ARKit blendshapes) and packs it into face.bin.gz for the Virtual patient view

Run once (Maintenance flow) with "keep" on the face output into the assets folder avatar: the Virtual patient view then finds avatar/face.bin.gz. Needs internet on the worker (GitHub, npm). Node comes from pip (nodejs-wheel-binaries); glTF-Transform and meshoptimizer from npm, cached per worker.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-virtual-patient-make-the-face` · version 6 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Outputs

| Port | Type | Description |
|---|---|---|
| `face` Face | Files (gz) | face.bin.gz |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `url` Head model (GLB with ARKit blendshapes) | text | `"https://raw.githubusercontent.com/mrdoob/three.js/r170/examples/models/gltf/facecap.glb"` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
